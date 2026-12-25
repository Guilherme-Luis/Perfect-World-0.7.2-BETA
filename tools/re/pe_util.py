"""Helpers for reverse engineering elementclient.exe (x86 PE, MSVC 7.x)."""
import struct, re, sys, os
import pefile
from capstone import Cs, CS_ARCH_X86, CS_MODE_32

EXE = os.path.join(os.path.dirname(__file__), '..', '..', 'pw-2005', 'element', 'elementclient.exe')


class Image:
    def __init__(self, path=EXE):
        self.pe = pefile.PE(path, fast_load=False)
        self.base = self.pe.OPTIONAL_HEADER.ImageBase
        self.mem = bytearray(self.pe.get_memory_mapped_image())
        self.md = Cs(CS_ARCH_X86, CS_MODE_32)
        self.md.detail = False
        self.secs = {s.Name.rstrip(b'\0').decode(): (self.base + s.VirtualAddress, self.base + s.VirtualAddress + s.Misc_VirtualSize) for s in self.pe.sections}
        self.imports = {}
        for e in self.pe.DIRECTORY_ENTRY_IMPORT:
            for i in e.imports:
                self.imports[i.address] = (e.dll.decode() + '!' + (i.name.decode() if i.name else str(i.ordinal)))

    def u32(self, va):
        return struct.unpack_from('<I', self.mem, va - self.base)[0]

    def bytes(self, va, n):
        return bytes(self.mem[va - self.base: va - self.base + n])

    def cstr(self, va, maxlen=256):
        o = va - self.base
        e = self.mem.find(b'\0', o, o + maxlen)
        return bytes(self.mem[o:e])

    def in_sec(self, va, name):
        a, b = self.secs[name]
        return a <= va < b

    def disasm(self, va, n=200, stop_ret=True):
        out = []
        code = self.bytes(va, 0x4000)
        for ins in self.md.disasm(code, va):
            out.append(ins)
            if len(out) >= n:
                break
            if stop_ret and ins.mnemonic in ('ret',) :
                break
        return out

    def find_all(self, pat, sec=None):
        res = []
        start = 0
        while True:
            i = self.mem.find(pat, start)
            if i < 0:
                break
            va = self.base + i
            if sec is None or self.in_sec(va, sec):
                res.append(va)
            start = i + 1
        return res

    # --- RTTI ---
    def rtti(self):
        """Return {class_name: [vtable_va,...]}"""
        tds = {}
        for m in re.finditer(rb'\.\?AV([A-Za-z0-9_@?$]+)@@\0', self.mem):
            td = self.base + m.start() - 8
            tds[td] = m.group(1).decode()
        # COL: sig(0), offset, cdOffset, pTD, pCHD
        res = {}
        rdata = self.secs['.rdata']
        data = bytes(self.mem)
        tdset = set(tds)
        cols = {}
        for off in range(rdata[0] - self.base, rdata[1] - self.base - 20, 4):
            sig, o, cd, ptd = struct.unpack_from('<IIII', data, off)
            if sig == 0 and ptd in tdset:
                cols[self.base + off] = (tds[ptd], o)
        # vtables: a pointer to COL followed by vtable
        colset = set(cols)
        for off in range(rdata[0] - self.base, rdata[1] - self.base - 4, 4):
            p = struct.unpack_from('<I', data, off)[0]
            if p in colset:
                name, o = cols[p]
                res.setdefault(name, []).append((self.base + off + 4, o))
        return res

    def vtable_funcs(self, vt, maxn=40):
        fs = []
        text = self.secs['.text']
        for i in range(maxn):
            p = self.u32(vt + 4 * i)
            if not (text[0] <= p < text[1]):
                break
            fs.append(p)
        return fs

    def xrefs_imm(self, value, sec='.text'):
        """Find occurrences of a 32-bit immediate in a section (raw byte search)."""
        return self.find_all(struct.pack('<I', value), sec)


def fmt(ins):
    return f'{ins.address:08x}: {ins.mnemonic} {ins.op_str}'
