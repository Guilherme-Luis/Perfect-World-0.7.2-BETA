"""Recover the elements.data list layout from the client's loader (0x5ada80) and dump it to JSON."""
import json, struct
from xref import *

LOADER = 0x5ada80
TALK = 0x5af100
FREAD = 0x768414


def body(f, maxn=6000):
    out = []
    for i in img.md.disasm(img.bytes(f, 0x4000), f):
        out.append(i)
        if i.mnemonic == 'ret' and img.bytes(i.address + i.size, 1)[0] in (0x90, 0xcc):
            break
        if len(out) > maxn:
            break
    return out


def helper_size(h):
    sizes = []
    pushes = []
    for i in body(h):
        if i.mnemonic == 'push':
            pushes.append(i.op_str)
        elif i.mnemonic == 'call':
            if i.op_str == f'dword ptr [{FREAD:#x}]' and len(pushes) >= 3:
                try:
                    sizes.append(int(pushes[-2], 0))
                except ValueError:
                    pass
            pushes = []
    return sizes[1] if len(sizes) >= 2 and sizes[0] == 4 else None


def layout():
    seq = []
    pushes = []
    for i in body(LOADER, 20000):
        if i.mnemonic == 'push':
            pushes.append(i.op_str)
        elif i.mnemonic == 'call':
            if i.op_str == 'edi' and len(pushes) >= 3 and pushes[-3] == '1':
                seq.append(('fread', int(pushes[-2], 0)))
            elif i.op_str.startswith('0x'):
                t = int(i.op_str, 16)
                if t == TALK:
                    seq.append(('talk',))
                elif 0x5af000 < t < 0x5b2000:
                    s = helper_size(t)
                    if s:
                        seq.append(('helper', s))
            pushes = []
    lists = []
    k = 0
    while k < len(seq):
        e = seq[k]
        if e[0] == 'fread' and e[1] == 4 and k + 1 < len(seq):
            nxt = seq[k + 1]
            if nxt[0] == 'talk':
                lists.append('talk'); k += 2; continue
            if nxt[0] == 'fread':
                lists.append(nxt[1]); k += 2; continue
        if e[0] == 'helper':
            lists.append(e[1]); k += 1; continue
        k += 1
    return lists


def parse(path, lists):
    d = open(path, 'rb').read()
    p = 0
    out = []
    for idx, sz in enumerate(lists):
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
        else:
            p += cnt * sz
        out.append({'index': idx, 'count': cnt, 'size': sz, 'offset': start})
    return out, p, len(d)


if __name__ == '__main__':
    L = layout()
    res, end, total = parse('../../pw-2005/element/data/elements.data', L)
    for r in res:
        print(r)
    print('end', end, 'file', total)
    json.dump(res, open('elements_layout.json', 'w'), indent=1)
