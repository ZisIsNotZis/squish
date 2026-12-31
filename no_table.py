# /// script
# requires-python = ">=3.11,<3.13"
# dependencies = ["dd==0.6.0","z3-solver==4.15.4.0"]
# ///
"""Replay the entire symbolic path in an empty working directory without labels."""
import hashlib,json,os,resource,sys,tempfile,time
from pathlib import Path
from dyck import build
from sparse_readout import build as sparse
from symbolic_share import run as compose
from mixed import emit
from compose_check import run as minimize


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


if __name__=="__main__":
    if os.environ.get("PYTHONHASHSEED")!="0":
        raise SystemExit("Use PYTHONHASHSEED=0 to reproduce deterministic gate order")
    root=Path.cwd()
    with tempfile.TemporaryDirectory(prefix="squish-symbolic-") as directory:
        os.chdir(directory)
        try:
            folder=Path("models/dyck")
            folder.mkdir(parents=True)
            inputs={}
            for name in ("dyck1.py","dyck1_weights.csv"):
                dst=folder/name
                dst.write_bytes((root/dst).read_bytes())
                inputs[name]=digest(dst)
            start=time.perf_counter()
            for n in (8,16):
                build(n)
                sparse(n,check_oracle=False)
                compose(n)
            emit(16)
            for n in (8,16):
                minimize(n)
            result={}
            for n in (8,16):
                path=Path(f"results/dyck{n}/symbolic/equivalence.json")
                rec=json.loads(path.read_text())
                winner=Path(rec["best"])
                result[n]=dict(best=str(winner),sha256=digest(winner),score=rec["score"])
                if digest(root/winner)!=digest(winner):
                    raise ValueError("nonreproducible winner")
            report=dict(python=sys.version,inputs=inputs,results=result,seconds=time.perf_counter()-start,
                        peak_process_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
            print(report,flush=True)
            (root/"results/no_table.json").write_text(json.dumps(report,indent=2))
        finally:
            os.chdir(root)
