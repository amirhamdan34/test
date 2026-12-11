"""Optional hardware-free check using the official MicroPython assembler.

Pass a downloaded ports/rp2/modules/rp2.py as the sole argument. This script
does not contact a Pico, open a serial port, or run the firmware's main loop.
"""
import ast
from pathlib import Path
import sys
import types

class PIO:
    SHIFT_LEFT=0
    SHIFT_RIGHT=1
    JOIN_NONE=0
    OUT_LOW=0

sys.modules['_rp2']=types.SimpleNamespace(PIO=PIO)
sys.modules['micropython']=types.SimpleNamespace(const=lambda v:v)
module=types.ModuleType('rp2')
exec(compile(Path(sys.argv[1]).read_text(encoding='utf-8'),sys.argv[1],'exec'),module.__dict__)
tree=ast.parse((Path(__file__).resolve().parents[1]/'firmware'/'main.py').read_text(encoding='utf-8'))
fns=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ('coordinated_steps','frame_barrier')]
ns={'rp2':module}
exec(compile(ast.Module(body=fns,type_ignores=[]),'main.py','exec'),ns)
sizes={fn.name:len(ns[fn.name][0]) for fn in fns}
assert sum(sizes.values())<=32,sizes
print('Official MicroPython assembler OK:',sizes,'total',sum(sizes.values()),'/ 32')
