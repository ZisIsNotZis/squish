"""Read every emitted output bit against the published model's complete label table."""
import hashlib,json,sys
from pathlib import Path
from aig import tables,verify
from bench import truth
from dyck import MODEL
from verify_lower import verified_bound


def certify(n):
    root = Path(f"results/dyck{n}")
    src = MODEL/f"oracle{n}.txt"
    labels = src.read_text().splitlines()
    if len(labels)!=1<<(n-1) or any(len(line)!=n-1 or set(line)-set("FPT") for line in labels):
        raise ValueError("Incomplete oracle")
    def oracle(bits):
        row = labels[sum(x<<i for i,x in enumerate(bits))]
        return [int(char==label) for char in row for label in "PT"]
    expected = truth(n-1,oracle)
    mask,cols = tables(n-1)
    def rep(t):
        return min(t,t^mask)
    lower = len(set(map(rep,expected))-set(map(rep,[0,*cols])))
    targets,hidden,stronger = verified_bound(n)
    if targets!=lower:
        raise ValueError("distinct output count disagrees")
    elimination = stronger
    if n == 8:
        from exact8.verify_proofs import check
        if (targets,hidden)!=(9,4):
            raise ValueError("exact synthesis requires nine classes and >=4 helpers")
        from prefix_opt.bound import check as lifted
        stronger=max(check(),lifted())
    elif n==16:
        import subprocess
        result=subprocess.run(['uv','run','--python','3.13','--with','python-sat==1.8.dev24',
                               'lower16/check45.py','3120','302'],check=True,text=True,capture_output=True)
        if result.stdout.splitlines()[-1] != f'verified {targets} 24 45':
            raise ValueError('45-gate proof did not verify')
        stronger=max(stronger,45)
    stages = {}
    for path in sorted(root.glob("*.aag")):
        check = verify(path,n-1,expected)
        stages[path.stem] = dict(**check,sha256=hashlib.sha256(path.read_bytes()).hexdigest())
        print(n,path.name,check["ands"],check["depth"],check["mismatches"],flush=True)
    valid = [k for k,v in stages.items() if v["mismatches"]==0]
    best = min(valid,key=lambda k:(stages[k]["ands"],stages[k]["depth"])) if valid else None
    errors = {}
    for x,line in enumerate(labels):
        count = 0
        ref = ""
        for i in range(n-1):
            count += -1 if x>>i&1 else 1
            ref += "F" if count<0 or ref.endswith("F") else "P" if count else "T"
        if ref!=line:
            errors[x] = [ref,line]
    summary = dict(oracle_sha256=hashlib.sha256(src.read_bytes()).hexdigest(),stages=stages,
                   lower=stronger,elimination_bound=elimination,nontrivial_outputs=lower,hidden_bound=stronger-targets,best=best,task_errors=len(errors),first_errors=list(errors.items())[:3])
    (root/"certificate.json").write_text(json.dumps(summary,indent=2))
    if len(valid)!=len(stages):
        raise ValueError("One or more circuits rejected")
    print("bounds",stronger,stages[best]["ands"],"imperfect task sequences",len(errors))

if __name__=="__main__":
    for n in sys.argv[1:]:
        certify(int(n))
