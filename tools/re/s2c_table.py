"""Build S2C command table from CECGameSession::ProcessGameData (0x5387a0)."""
import struct, re
from xref import *

N = 0xd3
SIZE_JT = 0x538454          # size-check jump table: cmd -> target
PG_IDX = 0x539da4           # ProcessGameData: byte index table
PG_JT = 0x539bcc            # ProcessGameData: jump table


def size_of(cmd):
    t = img.u32(SIZE_JT + 4 * cmd)
    ins = list(img.md.disasm(img.bytes(t, 0x40), t))[:8]
    # fixed-size pattern: "cmp dword ptr [esp + 0x20], N" or "mov eax, N; ..."
    if t == 0x538445:
        return 'UNK', t
    txt = '; '.join(f'{i.mnemonic} {i.op_str}' for i in ins[:3])
    m = re.search(r'mov dword ptr \[esp \+ 0x(?:c|10)\], (0x[0-9a-f]+|\d+)', txt)
    if m:
        v = int(m.group(1), 0)
        return (v if v < 0x80000000 else v - 0x100000000), t
    return 'var', t


def post_of(cmd):
    idx = img.mem[PG_IDX + cmd - img.base]
    t = img.u32(PG_JT + 4 * idx)
    ins = list(img.md.disasm(img.bytes(t, 0x60), t))
    pushes = []
    calls = []
    for i in ins:
        if i.mnemonic == 'push':
            pushes.append(i.op_str)
        if i.mnemonic == 'call':
            calls.append(i.op_str)
            if i.op_str == '0x42c250':
                break
        if i.mnemonic in ('ret', 'jmp'):
            break
    return t, pushes, calls


if __name__ == '__main__':
    for c in range(N):
        sz, st = size_of(c)
        t, pushes, calls = post_of(c)
        msg = pushes[-1] if pushes and calls and calls[-1] == '0x42c250' else '?'
        args = list(reversed(pushes))
        print(f'cmd 0x{c:02x} size={sz!s:>5} chk@{st:x}  handler@{t:x}  post({", ".join(args[:3])})  calls={calls}')
