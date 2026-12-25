"""Disassemble functions of the 1.2.6 libtask.so (task engine, symbols + DWARF) - reference only."""
import os, pickle, sys
from capstone import Cs, CS_ARCH_X86, CS_MODE_32
from elftools.elf.elffile import ELFFile

BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'ref126', 'gamed')
syms = pickle.load(open(os.path.join(BASE, 'libtask_syms.pkl'), 'rb'))
byaddr = {v[0]: k for k, v in syms.items()}
_f = open(os.path.join(BASE, 'libtask.so'), 'rb')
_elf = ELFFile(_f)
segs = [(s['p_vaddr'], s['p_filesz'], s['p_offset']) for s in _elf.iter_segments() if s['p_type'] == 'PT_LOAD']
md = Cs(CS_ARCH_X86, CS_MODE_32)
# PLT stubs -> imported names (calls into gs / libc)
plt = {}
try:
    rel = _elf.get_section_by_name('.rel.plt'); dyn = _elf.get_section_by_name('.dynsym')
    pltsec = _elf.get_section_by_name('.plt')
    for i, r in enumerate(rel.iter_relocations()):
        plt[pltsec['sh_addr'] + 16 * (i + 1)] = dyn.get_symbol(r['r_info_sym']).name
except Exception:
    pass


def read(va, n):
    for v, sz, off in segs:
        if v <= va < v + sz:
            _f.seek(off + va - v)
            return _f.read(min(n, v + sz - va))
    return b''


def name(k):
    return next(s for s in syms if k in s) if k not in syms else k


def dis(k, out=print):
    k = name(k)
    va, size = syms[k]
    out('== %s %s %d' % (k, hex(va), size))
    for i in md.disasm(read(va, size), va):
        t = ''
        if i.mnemonic in ('call', 'jmp') and i.op_str.startswith('0x'):
            a = int(i.op_str, 16)
            t = byaddr.get(a, plt.get(a, ''))
        out('%s %s %s %s' % (hex(i.address), i.mnemonic, i.op_str, t))


if __name__ == '__main__':
    for k in sys.argv[1:]:
        dis(k)
