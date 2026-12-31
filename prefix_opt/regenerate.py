"""Regenerate SAT exclusions from the frozen truth table without solving."""
import sys,gzip,contextlib
import last_pin
from run import s,ROOT,tables,prefix

class StopEncoding(Exception):pass
class Capture:
    def __init__(self,**opts):self.lines=[]
    def add_clause(self,clause):
        self.lines.append(" ".join(map(str,clause))+" 0\n")
    def nof_clauses(self):return len(self.lines)
    def solve(self):
        global body
        body=''.join(self.lines).encode()
        raise StopEncoding

def regenerate():
    sys.modules['check_witness']=last_pin
    s.Solver=Capture
    count=0
    for case in ['2','3','4','5','6','closed','target',*[f'rank{i}' for i in range(7)]]:
        n=int(case) if case.isdigit() else 5 if case=='closed' else 6
        s.N=n
        s.MASK,s.X=tables(n)
        s.oracle=lambda:[v>>32 for v in prefix(6)] if case=='closed' else prefix(n)
        wit=None if case=='closed' or case.isdigit() else case
        for path in sorted((ROOT/case).glob('*.trim.gz')):
            k=int(path.name[1])
            try:
                with contextlib.redirect_stdout(None):s.solve(k,0,'cadical195',witness=wit)
            except StopEncoding:pass
            else:raise ValueError('no CNF captured')
            header,clauses=gzip.decompress(path.with_name(f'k{k}.cnf.gz').read_bytes()).split(b'\n',1)
            assert int(header.split()[-1])==body.count(b'\n') and body==clauses,path
            count+=1
    print(count,'CNFs rebuilt byte-for-byte (clause body)')
if __name__=='__main__':regenerate()
