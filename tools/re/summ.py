"""Summarize GNET marshal/unmarshal functions of elementclient.exe."""
import pickle, sys, re
from pe_util import *

img = Image()
r = pickle.load(open('rtti.pkl', 'rb'))
HELP = {0x42ed50: 'POP_BYTE', 0x42ed90: 'POP_INT', 0x42f840: 'POP_SHORT',
        0x42e750: 'PUSH_BYTE', 0x42e800: 'PUSH_SHORT', 0x42e8b0: 'PUSH_INT', 0x42da20: 'INSERT_RAW',
        0x723740: 'THROW', 0x42c790: 'reserve', 0x7683e4: 'realloc', 0x768398: 'memcpy'}


def func_body(va, maxn=900):
    out = []
    code = img.bytes(va, 0x6000)
    for ins in img.md.disasm(code, va):
        out.append(ins)
        if len(out) >= maxn:
            break
        if ins.mnemonic in ('ret', 'jmp') and ins.mnemonic == 'ret':
            nb = img.bytes(ins.address + ins.size, 1)[0]
            if nb in (0x90, 0xcc):
                break
    return out


def summarize(va, depth=0, seen=None):
    seen = seen or set()
    lines = []
    body = func_body(va)
    prev = []
    for ins in body:
        t = f'{ins.mnemonic} {ins.op_str}'
        if ins.mnemonic == 'call':
            try:
                tgt = int(ins.op_str, 16)
            except ValueError:
                m = re.match(r'dword ptr \[(0x[0-9a-f]+)\]', ins.op_str)
                tgt = int(m.group(1), 16) if m else None
                if tgt in img.imports:
                    lines.append(f'{ins.address:08x}  call {img.imports[tgt]}')
                    continue
                lines.append(f'{ins.address:08x}  call {ins.op_str}')
                continue
            name = HELP.get(tgt)
            ctx = ' | '.join(f'{p.mnemonic} {p.op_str}' for p in prev[-3:])
            if name == 'THROW' or name == 'reserve':
                continue
            lines.append(f'{ins.address:08x}  {name or "call %x" % tgt}   <- {ctx}')
        elif 'and edx, 0xe0' in t or 'and eax, 0xe0' in t or 'and ecx, 0xe0' in t:
            lines.append(f'{ins.address:08x}  COMPACT_UINT')
        elif re.search(r'0x7698c0', t):
            pass
        prev.append(ins)
    return lines


if __name__ == '__main__':
    for arg in sys.argv[1:]:
        if arg.startswith('0x'):
            va = int(arg, 16)
            print(f'=== {arg}')
            for l in summarize(va):
                print('   ', l)
            continue
        vt = r[arg + '@GNET'][0][0]
        fs = img.vtable_funcs(vt, 10)
        for idx, nm in [(0, 'marshal'), (1, 'unmarshal')]:
            if len(sys.argv) > 1 and nm == 'marshal' and '-m' not in sys.argv:
                continue
            print(f'=== {arg}.{nm} @ {fs[idx]:x}')
            for l in summarize(fs[idx]):
                print('   ', l)
