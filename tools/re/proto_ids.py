"""Extract GNET protocol type ids from stub constructors in elementclient.exe."""
import pickle, re
from pe_util import *

img = Image()
r = pickle.load(open('rtti.pkl', 'rb'))
STUBMAP = 0x52fa40
PROTO_VT = 0x76990c

res = {}
for name, vts in r.items():
    if not name.endswith('@GNET') or '@' in name[:-5]:
        continue
    vt = vts[0][0]
    for x in img.xrefs_imm(vt):
        st = x - 0x100
        ins = list(img.md.disasm(img.bytes(st, 0x110), st))
        # resync: only keep instructions that end exactly on/after
        regs = {}
        typ = None
        saw_stub = False
        saw_pvt = False
        for i in ins:
            if i.address > x:
                break
            m = re.match(r'mov (e[a-d]x|e[sd]i|ebp), (0x[0-9a-f]+|\d+)$', f'{i.mnemonic} {i.op_str}')
            if m:
                regs[m.group(1)] = int(m.group(2), 0)
            m = re.match(r'mov dword ptr \[(e[a-d]x|e[sd]i|ebp) \+ 4\], (\w+)$', f'{i.mnemonic} {i.op_str}')
            if m:
                v = m.group(2)
                if v.startswith('0x') or v.isdigit():
                    typ = int(v, 0)
                elif v in regs:
                    typ = regs[v]
                saw_stub = False
                saw_pvt = False
            if i.mnemonic == 'mov' and hex(PROTO_VT) in i.op_str:
                saw_pvt = True
            if i.mnemonic == 'call' and i.op_str == hex(STUBMAP):
                saw_stub = True
        if typ is not None and saw_stub and saw_pvt:
            res[name[:-5]] = typ
            break

if __name__ == '__main__':
    for n, t in sorted(res.items(), key=lambda a: a[1]):
        print(f'{t:5d} 0x{t:03x} {n}')
    pickle.dump(res, open('proto_ids.pkl', 'wb'))
    missing = [n[:-5] for n in r if n.endswith('@GNET') and n[:-5] not in res]
    print('no id:', missing)
