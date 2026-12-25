"""Disassemble functions of the 1.2.6 game server (ref126/gamed/gs, ELF i386 with symbols) - reference only."""
import pickle, sys, struct, os
from capstone import Cs, CS_ARCH_X86, CS_MODE_32
from elftools.elf.elffile import ELFFile

BASE = os.path.join(os.path.dirname(__file__), '..', 'ref126', 'gamed')
syms = pickle.load(open(os.path.join(BASE, 'gs_syms.pkl'), 'rb'))
byaddr = {v[0]: k for k, v in syms.items()}
f = open(os.path.join(BASE, 'gs'), 'rb')
elf = ELFFile(f)
segs = [(s['p_vaddr'], s['p_filesz'], s['p_offset']) for s in elf.iter_segments() if s['p_type'] == 'PT_LOAD']
md = Cs(CS_ARCH_X86, CS_MODE_32)


def read(va, n):
    for v, sz, off in segs:
        if v <= va < v + sz:
            f.seek(off + va - v)
            return f.read(min(n, v + sz - va))
    return b''


def demangle(n):
    return n


def dis(name_or_va):
    if isinstance(name_or_va, str):
        k = name_or_va if name_or_va in syms else next(s for s in syms if name_or_va in s)
        va, size = syms[k]
        print('==', k, hex(va), size)
    else:
        va, size = name_or_va, 0x200
    for i in md.disasm(read(va, size or 0x200), va):
        t = ''
        if i.mnemonic in ('call', 'jmp') and i.op_str.startswith('0x'):
            t = byaddr.get(int(i.op_str, 16), '')
        elif 'ptr [' in i.op_str and '0x8' in i.op_str:
            pass
        print(hex(i.address), i.mnemonic, i.op_str, t)


def rodata_float(va):
    return struct.unpack('<f', read(va, 4))[0], struct.unpack('<d', read(va, 8))[0]


if __name__ == '__main__':
    for a in sys.argv[1:]:
        dis(a)
