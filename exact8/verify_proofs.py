"""Replay the reduced binary DRAT proofs independently of CaDiCaL."""
import gzip,hashlib,json,subprocess,tempfile
from pathlib import Path

ROOT=Path(__file__).resolve().parent
def check():
    if hashlib.sha256((ROOT.parent/"models/dyck/oracle8.txt").read_bytes()).hexdigest()!="36bea148d8e18f63245aebdbdb8c4464a493fe720f590bacef9ada83ad458ee3":
        raise ValueError("proofs belong to the frozen 8-token oracle")
    with tempfile.TemporaryDirectory() as tmp:
        base=Path(tmp)
        subprocess.run(["gcc","-O2",ROOT/"checker/drat-trim.c","-o",base/"check"],check=True)
        for k in (4,5,6):
            record=json.loads((ROOT/f"k{k}_cadical195_2000000_proof.json").read_text())
            if not (record["status"]=="UNSAT" and record["hidden"]==k and record["targets"]==9 and not record["cuts"]):
                raise ValueError(record)
            for suffix in ("cnf","trim"):
                data=gzip.decompress((ROOT/f"proofs/k{k}.{suffix}.gz").read_bytes())
                if hashlib.sha256(data).hexdigest()!=record[suffix+"_digest"]:
                    raise ValueError((k,suffix))
                (base/suffix).write_bytes(data)
            replay=subprocess.run(["./check","cnf","trim","-i"],cwd=base,capture_output=True)
            if replay.returncode or b"s VERIFIED" not in replay.stdout:
                raise ValueError(replay.stdout[-1000:])
            print("Verified",9+k,flush=True)
    return 16
if __name__=="__main__":
    check()
