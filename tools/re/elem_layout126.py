"""Recover the 1.2.6 elements.data layout from its client loader (0x60ff00) and resolve names by id."""
import json, struct, sys
from pe_util import Image

EXE = '../../PW 126 CLIENTE/element/elementclient.exe'
DATA = '../../PW 126 CLIENTE/element/data/elements.data'
LOADER = 0x60ff00
FREAD = 0x83d398
img = Image(EXE)


def body(f, n=0x20000):
    out = []
    for i in img.md.disasm(img.bytes(f, n), f):
        out.append(i)
        if i.mnemonic == 'ret' and img.bytes(i.address + i.size, 1)[0] in (0x90, 0xcc):
            break
    return out


def freads(f):
    """fread sizes inside a helper (pushes: FILE, 1, size, buf in reverse)."""
    out, pushes, reg = [], [], None
    for i in body(f, 0x3000):
        if i.mnemonic == 'mov' and f'dword ptr [{FREAD:#x}]' in i.op_str:
            reg = i.op_str.split(',')[0]
        if i.mnemonic == 'push':
            pushes.append(i.op_str)
        elif i.mnemonic == 'call':
            if (i.op_str == reg or i.op_str == f'dword ptr [{FREAD:#x}]') and len(pushes) >= 3:
                out.append((pushes[-2], pushes[-3]))
            pushes = []
    return out


def layout():
    seq, pushes, reg = [], [], None
    for i in body(LOADER):
        if i.mnemonic == 'mov' and f'dword ptr [{FREAD:#x}]' in i.op_str:
            reg = i.op_str.split(',')[0]
        if i.mnemonic == 'push':
            pushes.append(i.op_str)
        elif i.mnemonic == 'call':
            if i.op_str == reg and len(pushes) >= 3:
                seq.append(('fread', pushes[-2]))
            elif i.op_str.startswith('0x'):
                seq.append(('call', int(i.op_str, 16)))
            pushes = []
    items = []
    k = 1                                   # skip version header read
    while k < len(seq):
        e = seq[k]
        if e[0] == 'fread' and e[1] == '4':
            # inline list: R4, call(reserve), Rsize, call(add)
            j = k + 1
            while j < len(seq) and seq[j][0] == 'call':
                j += 1
            if j < len(seq) and seq[j][0] == 'fread' and seq[j][1] != '4':
                items.append(int(seq[j][1], 0)); k = j + 1; continue
            # R4 followed by loop of calls: talk procs
            items.append('talk'); k += 1; continue
        if e[0] == 'call':
            fr = freads(e[1])
            if len(fr) >= 2 and fr[0][0] == '4':
                try:
                    items.append(int(fr[1][0], 0))
                except ValueError:
                    items.append(('var', fr))
        k += 1
    return items


def parse(items):
    d = open(DATA, 'rb').read()
    p = 4
    res = []
    for idx, sz in enumerate(items):
        if p + 4 > len(d):
            break
        cnt = struct.unpack_from('<I', d, p)[0]; p += 4
        start = p
        if sz == 'talk':
            for _ in range(cnt):
                p += 4 + 0x80
                nw = struct.unpack_from('<i', d, p)[0]; p += 4
                for _ in range(nw):
                    p += 8
                    tl = struct.unpack_from('<i', d, p)[0]; p += 4 + tl * 2
                    no = struct.unpack_from('<i', d, p)[0]; p += 4 + no * 0x88
        elif isinstance(sz, int):
            p += cnt * sz
        else:
            print('unknown item', idx, sz); break
        res.append({'index': idx, 'count': cnt, 'size': sz, 'offset': start})
    return res, p, len(d)


if __name__ == '__main__':
    items = layout()
    print(len(items), items)
    res, end, total = parse(items)
    print('end', end, 'total', total)
    json.dump(res, open('elements126_layout.json', 'w'), indent=0)
