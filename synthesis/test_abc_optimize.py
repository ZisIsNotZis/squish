import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).with_name("abc_optimize.py")

class AbcAdapterTest(unittest.TestCase):
    def test_named_multigate_combinational_aag(self):
        source = '''aag 5 2 0 2 3
2
4
11
10
6 2 5
8 3 4
10 9 7
i0 a
i1 b
o0 xor
o1 and
c
example
'''
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            inp, out = root / 'in.aag', root / 'out.aag'
            inp.write_text(source)
            proc = subprocess.run([str(SCRIPT), str(inp), str(out)], capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            result = out.read_text()
            self.assertIn('o0 xor', result)
            self.assertIn('o1 and', result)
            self.assertIn('Networks are equivalent', proc.stdout)
            self.assertTrue(out.with_suffix('.aag.log').exists())

    def test_sequential_input_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            inp, out = root / 'seq.aag', root / 'out.aag'
            inp.write_text('aag 1 0 1 0 0\n2 0\n')
            proc = subprocess.run([str(SCRIPT), str(inp), str(out)], capture_output=True, text=True)
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn('sequential AIGER is unsupported', proc.stderr)

if __name__ == '__main__':
    unittest.main()
