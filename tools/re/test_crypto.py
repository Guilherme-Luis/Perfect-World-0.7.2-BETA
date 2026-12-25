"""Validate our RC4/MPPC against the client's own Security classes, run in Unicorn."""
import sys, os, struct
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'server'))
from emu import Emu
from pwserver.crypto import RC4, MPPCCompressor, ARCFourSecurity, CompressARCFourSecurity

OCTETS_VT = 0x7698c0
e = Emu()
mu = e.mu


def octets(data: bytes):
    o = e.alloc(16)
    buf = e.alloc(max(len(data), 1) * 2 + 16)
    mu.mem_write(buf, data)
    mu.mem_write(o, struct.pack('<IIII', OCTETS_VT, buf, buf + len(data), max(len(data), 1) * 2 + 16))
    return o


def read_octets(o):
    vt, b, en, cap = struct.unpack('<IIII', mu.mem_read(o, 16))
    return bytes(mu.mem_read(b, en - b))


def make_sec(clsname):
    return e.make(clsname)


key = bytes(range(16))
for cls, ours in ([] if __name__ != "__main__" else [('ARCFourSecurity', ARCFourSecurity), ('DecompressARCFourSecurity', None)]):
    obj = make_sec(cls)
    vt = struct.unpack('<I', mu.mem_read(obj, 4))[0]
    from pe_util import Image
    fs = e.mu and __import__('pe_util').Image().vtable_funcs(vt, 7)
    e.call_thiscall(fs[1], obj, [octets(key)])  # SetParameter
    msgs = [b'hello world' * 3, bytes(range(256)), b'\x00\x80\xff' * 50, os.urandom(3000)]
    if cls == 'ARCFourSecurity':
        rc = RC4(key)
        for m in msgs:
            o = octets(m)
            e.call_thiscall(fs[3], obj, [o])
            got = read_octets(o)
            print(cls, 'match' if got == rc.update(m) else 'MISMATCH', len(m))
    else:
        srv = CompressARCFourSecurity(key)
        for m in msgs:
            o = octets(srv.update(m))
            e.call_thiscall(fs[3], obj, [o])
            got = read_octets(o)
            print(cls, 'match' if got == m else 'MISMATCH', len(m), got[:20].hex())
