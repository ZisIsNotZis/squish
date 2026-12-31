"""Transfer the second edit onto the graph that skipped a depth-increasing edit."""
from unordered import read,replace,verify,oracle,Path,json
from aig import tables

def values(g):
    mask,xs=tables(15)
    v=[0,mask]
    for x in xs:v.extend((x,x^mask))
    for a,b in g.nodes:
        x=v[a]&v[b]
        v.extend((x,x^mask))
    return v

folder=Path('results/partial/edges_short')
report=json.loads((folder/'report.json').read_text())
g,y=read(report[0]['source'])
expected=oracle(15)
for hit in report[0]['search']['hits']:
    h,z=replace(g,y,{hit['root']:hit['expr']})
    path=folder/'depth37.aag'
    h.write(path,z)
    score=verify(path,15,expected)
    if score['depth']<=37 and not score['mismatches']:break
else:raise ValueError('no depth-preserving edit')
print(hit,score)
prev=values(read(report[1]['source'])[0])
here=values(h)
def match(t):return here.index(prev[t])
edit=report[1]['search']['hits'][0]
root=match(2*edit['root'])
assert root%2==0
expr=edit['expr']
mapped=[match(t) for t in expr[:3]]+expr[3:]
h,z=replace(h,z,{root//2:mapped})
path=folder/'transfer.rejected'
h.write(path,z)
score=verify(path,15,expected)
print(root//2,mapped,score)
assert score['mismatches']==21 and score['first']==5954
(folder/'transfer.json').write_text(json.dumps(dict(root=root//2,expr=mapped,score=score),indent=2)+'\n')

# Recompute sensitivity rather than inheriting it from the deeper graph.
from unordered import parallel
shallow=read(folder/'depth37.aag')
scan=parallel(*shallow,False,None,True)
(folder/'depth_scan.json').write_text(json.dumps(scan,indent=2)+'\n')
