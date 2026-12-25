"""xref helpers: callers of a function, refs to a string."""
import struct, sys
from pe_util import *
img = Image()
_calls = None
def all_calls():
    global _calls
    if _calls is None:
        _calls = {}
        a, b = img.secs['.text']; m = img.mem
        for off in range(a - img.base, b - img.base - 5):
            if m[off] == 0xe8:
                t = img.base + off + 5 + struct.unpack_from('<i', m, off + 1)[0]
                if a <= t < b:
                    _calls.setdefault(t, []).append(img.base + off)
    return _calls
def callers(t):
    return all_calls().get(t, [])
def str_va(s):
    i = img.mem.find(s.encode() + b'\0')
    return img.base + i if i >= 0 else None
def str_refs(s):
    va = str_va(s)
    return [x - 1 for x in img.xrefs_imm(va)] if va else []
def func_start(va):
    """Heuristic: scan back for padding (nop/int3) boundary."""
    p = va
    while p > img.secs['.text'][0]:
        b = img.mem[p - 1 - img.base]
        if b in (0x90, 0xcc):
            # check the previous few bytes also padding/ret
            return p
        p -= 1
    return p

def func_of(va):
    """Nearest call target <= va (more reliable function start)."""
    ts = [t for t in all_calls() if t <= va]
    return max(ts) if ts else None
