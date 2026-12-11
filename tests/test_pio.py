"""Cycle model of the actual four PIO programs; no RP2350 required."""
import ast
from pathlib import Path
import sys
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'firmware'))
from controller import coordinated_frame


def programs():
    tree=ast.parse((Path(__file__).resolve().parents[1]/'firmware'/'main.py').read_text(encoding='utf-8'))
    result={}
    def arg(a):
        if isinstance(a,ast.Constant): return a.value
        if isinstance(a,ast.Name): return a.id
        if isinstance(a,ast.Call): return ('rel',a.args[0].value)
        raise AssertionError(ast.dump(a))
    for fn in tree.body:
        if not isinstance(fn,ast.FunctionDef) or fn.name not in ('coordinated_steps','frame_barrier'): continue
        code,labels=[],{}
        for stmt in fn.body:
            expr=stmt.value
            extra=0
            side=None
            if isinstance(expr,ast.Subscript): extra,expr=expr.slice.value,expr.value
            if isinstance(expr,ast.Call) and isinstance(expr.func,ast.Attribute) and expr.func.attr=='side':
                side=expr.args[0].value
                expr=expr.func.value
            name=expr.func.id
            args=[arg(a) for a in expr.args]
            if name=='label': labels[args[0]]=len(code)
            elif name not in ('wrap','wrap_target'): code.append((name,args,extra,side))
        result[fn.name]=(code,labels)
    return result


class VM:
    def __init__(self, ident, program, fifo):
        self.ident=ident
        self.code,self.labels=program
        self.fifo=list(fifo)
        self.pc=self.delay=0
        self.reg=dict(x=0,y=0,osr=0,isr=0,null=0)
        self.pin=0
        self.direction=0
        self.direction_changes=[]
        self.wait_irq=None
        self.rises,self.falls,self.completions,self.releases=[],[],[],[]
    def step(self, flags, tick):
        if self.delay:
            self.delay-=1
            return 0,0
        name,args,extra,side=self.code[self.pc]
        if side is not None:
            if side!=self.pin: (self.rises if side else self.falls).append(tick)
            self.pin=side
        nxt=self.pc+1
        sets=clears=0
        if name=='pull':
            if not self.fifo: return 0,0
            self.reg['osr']=self.fifo.pop(0)
        elif name=='mov': self.reg[args[0]]=self.reg[args[1]]
        elif name=='out':
            dest,bits=args
            value=self.reg['osr']&((1<<bits)-1)
            self.reg['osr']>>=bits
            if dest=='pins':
                self.direction=value
                self.direction_changes.append((tick,value))
            else:self.reg[dest]=value
        elif name=='set':
            value=args[1]
            if value!=self.pin: (self.rises if value else self.falls).append(tick)
            self.pin=value
        elif name=='jmp':
            if len(args)==1: nxt=self.labels[args[0]]
            elif args[0]=='not_x':
                if not self.reg['x']: nxt=self.labels[args[1]]
            else:
                key=args[0][0]
                old=self.reg[key]
                self.reg[key]=(old-1)&0xffffffff
                if old: nxt=self.labels[args[1]]
        elif name=='irq':
            if len(args)==1: sets=1<<args[0]
            elif args[0]=='clear': clears=1<<args[1]
            else:
                index=(self.ident+args[1][1])%4
                if self.wait_irq is None:
                    self.wait_irq=index
                    return 1<<index,0
                if flags&(1<<index): return 0,0
                self.wait_irq=None
        elif name=='wait':
            polarity,_,index=args
            if bool(flags&(1<<index))!=bool(polarity): return 0,0
            if polarity: clears=1<<index
            if self.ident<3 and not polarity and index==3: self.releases.append(tick)
        elif name=='push': self.completions.append(tick)
        elif name!='nop': raise AssertionError(name)
        self.pc=nxt%len(self.code)
        self.delay=extra
        return sets,clears


def simulate(frames, delayed_axis=None, directions=None):
    code=programs()
    streams={a:[] for a in 'XYZ'}
    for i,(counts,duration) in enumerate(frames):
        payload,_=coordinated_frame(counts,1000000,duration)
        for a in streams:
            direction = directions[i].get(a,False) if directions else True
            streams[a].extend((42+int(direction),)+payload[a])
    delayed=[]
    if delayed_axis:
        delayed=streams[delayed_axis][4:]
        streams[delayed_axis]=streams[delayed_axis][:4]
    sms=[VM(i,code['coordinated_steps'],streams[a]) for i,a in enumerate('XYZ')]
    sms.append(VM(3,code['frame_barrier'],[]))
    flags=0
    for tick in range(200000):
        if delayed_axis and tick==3000: sms['XYZ'.index(delayed_axis)].fifo.extend(delayed)
        sets=clears=0
        for sm in sms:
            s,c=sm.step(flags,tick)
            sets|=s
            clears|=c
        flags=(flags|sets)&~clears
        if all(len(sm.completions)==len(frames) for sm in sms[:3]): return sms
    raise AssertionError('PIO deadlock')


class PIOTests(unittest.TestCase):
    def test_programs_fit_shared_instruction_memory(self):
        self.assertLessEqual(sum(len(p[0]) for p in programs().values()),32)
    def test_direction_changes_follow_last_fall_and_precede_next_rise(self):
        sms=simulate([({'X':7,'Y':3},.001),({'X':5,'Y':2},.001)],
                     directions=[dict(X=True,Y=False),dict(X=False,Y=True)])
        for sm in sms[:2]:
            tick,value=sm.direction_changes[1]
            self.assertGreater(tick,sm.falls[[7,3][sm.ident]-1])
            self.assertGreaterEqual(sm.rises[[7,3][sm.ident]]-tick,20)
    def test_three_axes_release_and_complete_on_same_cycles(self):
        frames=[({'X':17,'Y':9,'Z':0},.002),({'X':0,'Y':7,'Z':3},.003)]
        sms=simulate(frames)
        for i, (counts, duration) in enumerate(frames):
            _, ticks = coordinated_frame(counts, 1000000, duration)
            self.assertEqual(sms[0].completions[i] - sms[0].releases[i], ticks - 1)
        for i,a in enumerate('XYZ'):
            self.assertEqual(len(sms[i].rises),sum(f[0][a] for f in frames))
            self.assertEqual(sms[i].releases,sms[0].releases)
            self.assertEqual(sms[i].completions,sms[0].completions)
            self.assertTrue(all(b-a==5 for a,b in zip(sms[i].rises,sms[i].falls)))
            self.assertEqual(sms[i].pin,0)
    def test_late_fifo_payload_holds_all_axes_at_common_barrier(self):
        frames=[({'X':5,'Y':3,'Z':0},.001),({'X':9,'Y':7,'Z':0},.001)]
        sms=simulate(frames,delayed_axis='Y')
        self.assertGreater(sms[0].releases[1],3000)
        self.assertEqual(sms[0].releases,sms[1].releases)
        self.assertEqual(sms[0].completions,sms[2].completions)
