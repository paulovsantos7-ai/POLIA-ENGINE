#!/usr/bin/env python3
"""Exercise the real exported C ABI, without graphics, including the entire mission."""
import ctypes as C
import math
from pathlib import Path
class Snapshot(C.Structure):
    _fields_ = [(k, C.c_float) for k in ('x','y','z','vx','vy')] + [('state', C.c_uint32), ('flags', C.c_uint32), ('hp', C.c_int32)]
assert C.sizeof(Snapshot) == 32 and C.alignment(Snapshot) == 4
lib = C.CDLL(str(Path(__file__).resolve().parents[1] / 'build/libsimcore.so'))
lib.RobinInit.argtypes=[]; lib.RobinInit.restype=None
lib.RobinStep.argtypes=[C.c_uint32,C.c_void_p,C.c_int32]; lib.RobinStep.restype=C.c_int32
buf=(Snapshot*16)()
buf[15].flags=0xDEADBEEF
lib.RobinInit()
assert lib.RobinStep(0,None,15)==0
assert lib.RobinStep(0,buf,14)==0
assert lib.RobinStep(0,C.byref(buf,1),15)==0

def tick(mask):
    assert lib.RobinStep(mask,buf,15)==15
    assert buf[15].flags==0xDEADBEEF
    assert all(math.isfinite(getattr(s,k)) for s in buf[:15] for k in ('x','y','z','vx','vy'))
    assert 0<=buf[0].hp<=1000
    assert 7<=buf[0].vx<=38

tick(0)
assert buf[0].state==1, 'invalid calls must not advance the simulation'
for target in [2,3,4,5,6,7,9,10,11,12,13]:
    o=buf[target]
    for i in range(2400):
        p,m=buf[0],buf[1]
        dx,dz=o.x-p.x,o.z-p.z
        d=math.hypot(dx,dz)
        a=math.remainder(math.atan2(dx,dz)-m.x,2*math.pi)
        mask=(2 if a>.035 else (1 if a<-.035 else 0)) | (128 if abs(a)<.7 else 0)
        if o.state==4:
            if d<20 and abs(a)<.5: mask|=8
            elif p.y<o.y+2: mask|=4
            elif p.y>o.y+4: mask|=8
        elif p.y<o.y-.7: mask|=4
        elif p.y>o.y+.7: mask|=8
        tick(mask)
        if buf[target].flags==2: break
    else: raise AssertionError(f'target {target} not reached')
    print(f'TARGET_PASS {target} ticks={i+1} seeds={buf[0].flags} restored={buf[1].flags}')
assert buf[1].flags==2 and buf[0].flags==0
assert sum(s.state==1 and s.flags==2 for s in buf[2:15])==6
assert sum(s.state==2 and s.flags==2 for s in buf[2:15])==3
print(f'ROBIN_MISSION_PASS ticks={buf[0].state} restored=2/2, ABI=32 bytes, canary=PASS')
