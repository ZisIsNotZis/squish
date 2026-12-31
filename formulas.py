"""Compile bounded Boolean recurrences and replay every proposal against frozen labels."""
from pathlib import Path
import ast, json, tempfile
from aig import Graph, bdd, sweep, verify
from resub.run import oracle

ROOT = Path("results/formulas")
PROMPT = """Invent an efficient Boolean recurrence for Dyck-1 prefix recognition. This will replace the ideal component of a trained Transformer circuit; we handle its errors separately. Start height 0. Input x=0 increments, x=1 decrements. After EACH step output P=never negative AND height>0, T=never negative AND height=0. Once invalid both stay 0. Handle all prefixes of length 1 through 15. Minimize total unrolled two-input AND count, free NOT and sharing, OR costs one, XOR costs three. Return only a JSON object with keys init, odd, even. init is a list of 2..12 integer bits. State s0=P and s1=T so init starts [0,1]. Other bits entirely your design. odd and even are lists of exactly the same length of strings: simultaneous next-state expressions for odd numbered steps (1,3,...) and even steps (2,4,...). Expressions may use ONLY old bits s0,s1,..., current x, constants 0,1, parentheses, unary ~, binary &, |, ^ with Python precedence. No assignments, macros, indexing or extra keys. Explicitly write every expression. Use the same design for 7 and 15 steps. No prose."""
IDEAS = ["Choose your own representation.", "Exploit parity to share logic.", "Explore a compact binary representation.", "Explore a representation with nested predicates."]


# After first reaching height 8, at most seven steps remain.
NEXT = ["(~x&(s0|s1))|(x&s2)", "x&s0&~s2"] + [
    f"(~x&s{0 if j==2 else j-1})|(x&s{j+1})" for j in range(2,8)
] + ["s8|(~x&s7)"]
SEED = dict(init=[0,1]+[0]*7,odd=NEXT,even=NEXT)


def compile_rule(g, rule):
    if type(rule)!=dict or set(rule) != {'init','odd','even'}:
        raise ValueError("keys")
    state = rule['init']
    if type(state)!=list or not 2<=len(state)<=12 or state[:2]!=[0,1] or any(type(b)!=int or b not in (0,1) for b in state):
        raise ValueError("initial bits")
    phases = []
    for key in ('odd','even'):
        exprs = rule[key]
        if type(exprs)!=list or len(exprs)!=len(state) or any(type(s)!=str or len(s)>512 for s in exprs):
            raise ValueError(key)
        phases.append([ast.parse(s.strip(),mode='eval').body for s in exprs])
    def emit(t):
        if isinstance(t,ast.Name) and t.id in env:
            return env[t.id]
        if isinstance(t,ast.Constant) and type(t.value)==int and t.value in (0,1):
            return t.value
        if isinstance(t,ast.UnaryOp) and isinstance(t.op,ast.Invert):
            return emit(t.operand)^1
        ops = {ast.BitAnd:g.and_,ast.BitOr:g.or_,ast.BitXor:g.xor}
        if isinstance(t,ast.BinOp) and type(t.op) in ops:
            return ops[type(t.op)](emit(t.left),emit(t.right))
        raise ValueError("unsupported expression")
    out = []
    for i,x in enumerate(g.inputs):
        env = {f's{j}':v for j,v in enumerate(state)}
        env['x'] = x
        state = [emit(t) for t in phases[i%2]]
        out.extend(state[:2])
    return out


def ideal(n):
    from bench import truth
    def labels(bits):
        h = 0
        ok = True
        out = []
        for b in bits:
            h += 1-2*b
            ok &= h>=0
            out.extend([ok and h>0,ok and h==0])
        return out
    return truth(n,labels)


def threshold(g):
    # y[j] means still valid with height at least j.
    y = [1]
    out = []
    for x in g.inputs:
        y = [g.mux(x,y[j+1] if j+1<len(y) else 0,y[max(0,j-1)]) for j in range(len(y)+1)]
        out.extend([y[1],g.and_(y[0],y[1]^1)])
    return out


def score(n,forms,folder):
    from exceptions import machine
    from compare import abc,SAT
    target,base = oracle(n),ideal(n)
    delta = [a^b for a,b in zip(target,base)]
    pv = [d if i%2==0 else d^delta[i-1] for i,d in enumerate(delta)]
    results = {}
    for name,rule in [('onehot',machine),('threshold',threshold),('seed',SEED),*forms.items()]:
        if not name.isascii() or not name.isalnum():
            raise ValueError("invalid trial name")
        row = results[name] = {}
        g,c = bdd(n,pv,list(reversed(range(n))))
        corrections = [v if i%2==0 else g.xor(c[i-1],v) for i,v in enumerate(c)]
        try:
            y = rule(g) if callable(rule) else compile_rule(g,rule)
        except (SyntaxError,TypeError,ValueError,RecursionError) as exc:
            row['invalid'] = type(exc).__name__
            continue
        h,o = sweep(g,y)
        src = folder/f'{name}_{n+1}.aag'
        h.write(src,o)
        row['ideal'] = verify(src,n,base)
        out = [g.xor(corrections[i],t) for i,t in enumerate(y)]
        h,o = sweep(g,out)
        h.write(src,o)
        row['raw'] = verify(src,n,target)
        if row['raw']['mismatches'] != row['ideal']['mismatches']:
            raise ValueError("residual")
        if row['raw']['mismatches']:
            continue
        dst = src.with_suffix('.abc.aag')
        abc(src,dst,SAT)
        row['abc'] = verify(dst,n,target)
        if row['abc']['mismatches']:
            raise ValueError(row)
    return results


if __name__=='__main__':
    forms = json.loads((ROOT/'rules.json').read_text())
    feedback = ROOT/'feedback.json'
    if feedback.exists():
        forms.update(json.loads(feedback.read_text()))
    with tempfile.TemporaryDirectory() as d:
        results = {str(n+1):score(n,forms,Path(d)) for n in (7,15)}
    (ROOT/'scores.json').write_text(json.dumps(results,indent=2))
