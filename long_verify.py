"""Compositional audit of the packed periodic model, from pinned AST to all ports."""
import ast,hashlib,json,os,sys,tempfile,itertools
from array import array
from pathlib import Path
from bisect import bisect_right
from dyck import load
from long_proof import prove_width
from long_scale import step
from synthesis.abc_optimize import ABC_DEFAULT,aag_to_aig,run as abc_run
from aig import Graph

class Replay:
    """An AND rule must cite an actual earlier node, or consume the next proof line."""
    def __init__(self,n,pairs):
        self.n=n
        self.pairs=pairs
        self.index=0
        self.lookup={}

    def and_(self,x,y):
        if x>y:x,y=y,x
        if x==0 or x==y^1:return 0
        if x==1 or x==y:return y
        if len(self.lookup)>120000:self.lookup.clear()
        if (x,y) not in self.lookup:
            k=self.index
            assert self.pairs[k]==y and self.pairs[k+1]==x
            self.index=k+2
            self.lookup[x,y]=2*self.n+self.index
        return self.lookup[x,y]

    def or_(self,x,y):return self.and_(x^1,y^1)^1
    def mux(self,s,a,b):return self.or_(self.and_(s,a),self.and_(1^s,b))
    def xor(self,a,b):return self.mux(a,b^1,b)


def add(g,row,t,x):
    if x:row[t]=g.or_(row.get(t,0),x)


def position_head(g,n,pred,qs,vs):
    # Independent lists of absolute indices, including index zero.
    matches={q:[j for j in range(n) if pred(q,j%16)] for q in set().union(*qs)}
    result=[]
    for i,query in enumerate(qs):
        row={}
        for q,selector in query.items():
            choices=matches[q]
            count=bisect_right(choices,i)
            candidates=choices[max(count-2,0):count]
            j=min(candidates,key=lambda j:count if i==j else i-j,default=0)
            for key,x in vs[j].items():add(g,row,key,g.and_(selector,x))
        result.append(row)
    return result


def union(g,row,keys):
    value=0
    for key in keys:value=g.or_(value,row.get(key,0))
    return value


def choose(g,cond,x,y):
    result={}
    for k in sorted(set(x)|set(y)):
        v=g.mux(cond,x.get(k,0),y.get(k,0))
        if v:result[k]=v
    return result


def key_head(g,n,pred,ks,qs,vs):
    # Group indistinguishable queries by their complete truth vector.
    domain=sorted(set().union(*ks))
    queries=sorted(set().union(*qs))
    by_row={}
    for q in queries:
        by_row.setdefault(tuple(bool(pred(q,k)) for k in domain),[]).append(q)
    rows=[{} for _ in range(n)]
    for bits,types in by_row.items():
        match=[k for k,b in zip(domain,bits) if b]
        state=([0]*(n-1).bit_length(),)*2
        prev=vs[0]
        for i in range(n):
            h=union(g,ks[i],match)
            enabled=union(g,qs[i],types)
            take=0
            if match:
                c,d,take=step(g,*state,h)  # All state transition bits proved separately.
                state=c,d
            if enabled:
                for k,v in choose(g,take,vs[i],prev).items():
                    add(g,rows[i],k,g.and_(enabled,v))
            prev=choose(g,h,vs[i],prev)
    return rows


def check_front(g,n,source,scope):
    columns={'tokens':[{'<s>':1}]+[{'(':2*i+1,')':2*i} for i in range(1,n)],
             'positions':[{i%16:1} for i in range(n)],'ones':[{'_':1}]*n}
    selectors={}
    for a in source.body:
        if not isinstance(a,ast.Assign):continue
        name=getattr(a.targets[0],'id','')
        v=a.value
        if name.endswith('_pattern'):
            assert v.func.id=='select_closest'
            selectors[name]=[x.id for x in v.args]
        if not name.endswith('_outputs'):continue
        if isinstance(v,ast.Call):
            assert v.func.id=='aggregate'
            keys,q,p=selectors[v.args[0].id]
            args=scope[p],columns[q],columns[v.args[1].id]
            if keys=='positions':
                columns[name]=position_head(g,n,*args)
            else:
                columns[name]=key_head(g,n,scope[p],columns[keys],*args[1:])
        else:
            inp=v.generators[0].iter
            names=[inp.id] if isinstance(inp,ast.Name) else [x.id for x in inp.args]
            assert len(v.generators)==1 and not v.generators[0].ifs
            target=v.generators[0].target
            assert ast.unparse(target).strip('()')==', '.join(ast.unparse(x) for x in v.elt.args)
            func=scope[v.elt.func.id]
            result=[]
            for i in range(n):
                row={}
                for comb in itertools.product(*(columns[c][i].items() for c in names)):
                    factor=1
                    for _,bit in comb:factor=g.and_(factor,bit)
                    add(g,row,func(*(k for k,_ in comb)),factor)
                result.append(row)
            columns[name]=result
    assert len(columns)==39 and len(selectors)==24 and g.index==len(g.pairs)
    return columns


def get(f,n):
    a=array('I')
    a.fromfile(f,n)
    return a


def read(path,n,digest):
    with path.open('rb') as f:
        assert hashlib.file_digest(f,'sha256').hexdigest()==digest
        f.seek(0)
        m,gates=get(f,2)
        assert m==n-1
        front=get(f,2*gates)
        f.seek(8*m,1)  # test vectors are not part of the graph
        lib=[]
        for _ in range(get(f,1)[0]):
            size,cost=get(f,2)
            data=get(f,2*cost)
            lib.append((size,data,tuple(get(f,2))))
        calls=[]
        for _ in range(m):
            j=get(f,1)[0]
            calls.append((j,tuple(get(f,lib[j][0]))))
        assert not f.read(1)
    return front,lib,calls


def unpack(cell):
    size,data,out=cell
    return size,list(zip(data[::2],data[1::2])),list(out)


def equiv(left,right):
    if left==right:return
    assert left[0]==right[0]
    with tempfile.TemporaryDirectory() as tmp:
        paths=[]
        for i,cell in enumerate((left,right)):
            n,gates,y=unpack(cell)
            g=Graph(n,False)
            g.nodes=gates
            p=Path(tmp)/str(i)
            g.write(p,y)
            paths.append(p.with_suffix('.aig'))
            aag_to_aig(p,paths[-1])
        rc,log=abc_run(ABC_DEFAULT,'cec '+ ' '.join(map(str,paths)))
        assert not rc and 'Networks are equivalent' in log,log


def check(row,seen):
    from long_cell_check import verify
    n=row['tokens']
    source,scope,weights,_=load()
    root=Path(os.environ.get('SQUISH_SCALE_DIR','_private/spatial/scale'))
    def circuit(label):return read(root/f'{n}-{label}.net',n,row[label]['sha256'])
    front,lib,calls=circuit('sparse')
    alt,opt,other=circuit('best')
    assert front==alt and calls==other and len(lib)==len(opt)
    del alt
    assert prove_width((n-1).bit_length())['solver_result']=='unsat'
    cols=check_front(Replay(n-1,front),n,source,scope)
    for i,(j,ids) in enumerate(calls,1):
        # Recover the binding of every actual category bit at each port.
        pos={x:2*t for t,x in enumerate(ids,1)}
        assert len(pos)==len(ids) and 0 not in pos
        pos[0]=0
        sig=tuple((name,tuple((str(k),pos[lit//2]^(lit&1)) for k,lit in sorted(seq[i].items())))
                  for name,seq in cols.items())
        if sig not in seen:
            verify(sig,weights,*unpack(lib[j]))
            equiv(lib[j],opt[j])
            seen[sig]=lib[j],opt[j]
        assert seen[sig]==(lib[j],opt[j])
    for cells,label in ((lib,'sparse'),(opt,'best')):
        assert row[label]['ands']==len(front)//2+sum(len(cells[j][1])//2 for j,_ in calls)
    return dict(n=n,front=len(front)//2,ports=len(calls),cells=len(lib),
                proved_best=row['best']['sha256'],proved_sparse=row['sparse']['sha256'])


if __name__=='__main__':
    assert __debug__ and sys.byteorder=='little'
    seen={}
    records=[]
    for row in json.loads(Path('results/long/scale.json').read_text()):
        records.append(check(row,seen))
        print(records[-1],flush=True)
    Path('results/long/verified.json').write_text(json.dumps(dict(templates=len(seen),cases=records),indent=2)+'\n')
