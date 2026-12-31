#!/usr/bin/env python3
"""Optimize combinational ASCII AIGER (.aag) with ABC and prove equivalence."""
from __future__ import annotations
import argparse, os, shlex, subprocess, sys, tempfile
from pathlib import Path

ABC_DEFAULT = Path(__file__).resolve().parent / "bin" / "abc"

def parse_aag(data: bytes):
    lines = data.decode("ascii").splitlines()
    if not lines or not lines[0].startswith("aag "):
        raise ValueError("expected ASCII AIGER header 'aag M I L O A'")
    h = lines[0].split()
    if len(h) != 6:
        raise ValueError("unsupported AIGER header extensions")
    M,I,L,O,A = map(int,h[1:6])
    if L:
        raise ValueError("sequential AIGER is unsupported; expected a combinational circuit")
    if len(lines) < 1 + I + O + A:
        raise ValueError("truncated AAG body")
    pos=1
    ins=[int(x) for x in lines[pos:pos+I]]; pos+=I
    outs=[int(x) for x in lines[pos:pos+O]]; pos+=O
    gates=[]
    for line in lines[pos:pos+A]:
        xs=list(map(int,line.split()))
        if len(xs)!=3: raise ValueError("malformed AND gate line")
        lhs,r0,r1=xs
        if min(r0,r1)<0 or lhs%2 or max(r0,r1)>=lhs: raise ValueError("non-topological or invalid AAG AND gate")
        if lhs != 2*(I+len(gates)+1): raise ValueError("AAG must use canonical dense variable numbering for ABC conversion")
        r0,r1=sorted((r0,r1),reverse=True)
        gates.append((lhs,r0,r1))
    if ins != [2*(i+1) for i in range(I)]: raise ValueError("AAG must use canonical input literals 2,4,... for ABC conversion")
    if M != I + A: raise ValueError("AAG header maximum variable must equal inputs plus AND gates")
    if any(x < 0 or x > 2*M+1 for x in ins+outs): raise ValueError("literal exceeds maximum variable")
    # Preserve optional symbol/comment trailer verbatim. ABC usually keeps names with -s.
    trailer=lines[pos:]
    return M,ins,outs,gates,trailer

def put_varint(n:int)->bytes:
    out=bytearray()
    while n & ~0x7f:
        out.append((n&0x7f)|0x80); n >>= 7
    out.append(n)
    return bytes(out)

def aag_to_aig(src:Path,dst:Path):
    M,ins,outs,gates,_=parse_aag(src.read_bytes())
    # Combinational AIGER binary omits the explicit input-literal section.
    out=bytearray(f"aig {M} {len(ins)} 0 {len(outs)} {len(gates)}\n".encode())
    for lit in outs: out.extend(f"{lit}\n".encode())
    for lhs,r0,r1 in gates:
        if r0 < r1: r0,r1=r1,r0
        if r0 >= lhs or r1 > r0: raise ValueError("invalid AIGER gate ordering")
        out.extend(put_varint(lhs-r0)); out.extend(put_varint(r0-r1))
    out.extend(b"c\nconverted from ASCII AIGER by abc_optimize.py\n")
    dst.write_bytes(out)

def get_varint(buf:bytes,pos:int):
    n=0; shift=0
    while True:
        if pos>=len(buf): raise ValueError("truncated binary AIGER delta")
        b=buf[pos]; pos+=1; n |= (b&127)<<shift
        if b<128: return n,pos
        shift+=7
        if shift>63: raise ValueError("oversized AIGER delta")

def aig_to_aag(src:Path,dst:Path,symbols=()):
    b=src.read_bytes(); nl=b.find(b"\n")
    if nl<0: raise ValueError("missing binary AIGER header newline")
    h=b[:nl].decode("ascii").split()
    if len(h)!=6 or h[0]!="aig": raise ValueError("ABC output was not standard binary AIGER")
    M,I,L,O,A=map(int,h[1:6])
    if L: raise ValueError("ABC returned sequential AIGER")
    p=nl+1; outs=[]
    for _ in range(O):
        end=b.find(b"\n",p)
        if end<0: raise ValueError("truncated AIGER outputs")
        outs.append(int(b[p:end])); p=end+1
    gates=[]
    for i in range(A):
        lhs=2*(I+i+1)
        d0,p=get_varint(b,p); d1,p=get_varint(b,p)
        r0=lhs-d0; r1=r0-d1
        gates.append((lhs,r0,r1))
    text=[f"aag {M} {I} 0 {O} {A}"]
    text += [str(2*(i+1)) for i in range(I)]
    text += [str(x) for x in outs]
    text += [f"{x} {y} {z}" for x,y,z in gates]
    text += list(symbols)
    text += ["c", "converted from ABC binary AIGER by abc_optimize.py"]
    dst.write_text("\n".join(text)+"\n",encoding="ascii")

def run(abc:Path,cmd:str):
    p=subprocess.run([str(abc),"-c",cmd],text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    return p.returncode,p.stdout

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("input",type=Path,help="combinational ASCII AIGER input (.aag)")
    ap.add_argument("output",type=Path,help="optimized ASCII AIGER output (.aag)")
    ap.add_argument("--abc",type=Path,default=ABC_DEFAULT,help=f"ABC executable (default {ABC_DEFAULT})")
    ap.add_argument("--log",type=Path,help="log file (default OUTPUT.log)")
    args=ap.parse_args()
    src=args.input.resolve(); dst=args.output.resolve(); log=(args.log or Path(str(dst)+".log")).resolve()
    if not src.is_file(): ap.error(f"input does not exist: {src}")
    if not args.abc.is_file(): ap.error(f"ABC executable not found: {args.abc}")
    # Parse before launching ABC to reject latches/invalid format early.
    parse_aag(src.read_bytes())
    dst.parent.mkdir(parents=True,exist_ok=True); log.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="squish-abc-") as td:
        td=Path(td); original=td/"original.aig"; optimized=td/"optimized.aig"
        aag_to_aig(src,original)
        script=(f'read_aiger {original}; print_stats; strash; rewrite; refactor; balance; '
                f'rewrite; refactor; balance; resub; rewrite; balance; dch; ifraig; '
                f'print_stats; write_aiger -s {optimized}')
        code,out=run(args.abc.resolve(),script)
        lines=["# ABC optimization",f"# executable: {args.abc.resolve()}",f"# source: {src}",out]
        if code or not optimized.exists():
            log.write_text("\n".join(lines),encoding="utf8"); print(out,file=sys.stderr); return code or 1
        _,_,_,_,trailer=parse_aag(src.read_bytes())
        symbols=[line for line in trailer if line.startswith(("i","o")) and len(line)>1 and line[1].isdigit()]
        aig_to_aag(optimized,dst,symbols)
        cec_code,cec_out=run(args.abc.resolve(),f'cec {original} {optimized}')
        lines += ["# ABC CEC",cec_out]
        log.write_text("\n".join(lines),encoding="utf8")
        print(out+cec_out,end="")
        if cec_code or "Networks are equivalent" not in cec_out:
            print("CEC did not confirm equivalence; output kept for diagnosis",file=sys.stderr)
            return cec_code or 2
    return 0
if __name__=="__main__": raise SystemExit(main())
