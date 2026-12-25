import sys, os, struct, random
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'server'))
from test_crypto import e, mu, octets, read_octets, key
from pe_util import Image
from pwserver.crypto import CompressARCFourSecurity
img = Image()
obj = e.make('DecompressARCFourSecurity')
h = obj + 0x114
mu.mem_write(h + 0x2000, struct.pack('<II', h, 0))
mu.mem_write(h + 0x2020, b'\0' * 12)
fs = img.vtable_funcs(struct.unpack('<I', mu.mem_read(obj, 4))[0], 7)
e.call_thiscall(fs[1], obj, [octets(key)])
srv = CompressARCFourSecurity(key)
random.seed(1)
ok = 0; total = 0
for n in range(40):
    m = bytes(random.getrandbits(8) for _ in range(random.choice([1, 50, 700, 3000, 8191, 8192, 9000])))
    o = octets(srv.update(m))
    e.call_thiscall(fs[3], obj, [o])
    total += len(m)
    if read_octets(o) == m: ok += 1
    else: print('MISMATCH at', n, len(m)); break
print(f'{ok}/40 ok, {total} bytes total')
