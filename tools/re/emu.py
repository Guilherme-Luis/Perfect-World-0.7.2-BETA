"""Emulate GNET unmarshal functions of elementclient.exe with Unicorn to recover wire layouts.

usage: python emu.py <ClassName|0xFUNC> [hexstream]
"""
import sys, struct, pickle
from unicorn import *
from unicorn.x86_const import *
from pe_util import Image

img = Image()
BASE = img.base
STUB = 0x10000000
HEAP = 0x20000000
STACK = 0x30000000
MAGIC_RET = 0x0DEAD000

THROW_FN = 0x723740


class Emu:
    def __init__(self):
        mu = Uc(UC_ARCH_X86, UC_MODE_32)
        size = (len(img.mem) + 0xfff) & ~0xfff
        mu.mem_map(BASE, size)
        mu.mem_write(BASE, bytes(img.mem))
        mu.mem_map(STUB, 0x10000)
        mu.mem_map(HEAP, 0x1000000)
        mu.mem_map(STACK - 0x100000, 0x100000)
        mu.mem_map(MAGIC_RET, 0x1000)
        mu.mem_map(0, 0x1000)  # tolerate small null derefs
        self.mu = mu
        self.heap = HEAP + 0x100
        self.sizes = {}
        self.stubs = {}
        # patch IAT
        i = 0
        for iat, name in img.imports.items():
            sa = STUB + i * 16
            mu.mem_write(sa, b'\xc3')
            mu.mem_write(iat, struct.pack('<I', sa))
            self.stubs[sa] = name
            i += 1
        mu.hook_add(UC_HOOK_CODE, self.on_stub, begin=STUB, end=STUB + 0x10000)
        mu.hook_add(UC_HOOK_CODE, self.on_throw, begin=THROW_FN, end=THROW_FN)
        for a in (0x643280, 0x4016d0):
            mu.hook_add(UC_HOOK_CODE, self.on_new, begin=a, end=a)
        self.log = []

    def alloc(self, n):
        n = max(n, 1)
        a = self.heap
        self.heap += (n + 0xf) & ~0xf
        self.sizes[a] = n
        self.mu.mem_write(a, b'\0' * n)
        return a

    def arg(self, k):
        esp = self.mu.reg_read(UC_X86_REG_ESP)
        return struct.unpack('<I', self.mu.mem_read(esp + 4 + 4 * k, 4))[0]

    def on_stub(self, mu, addr, size, ud):
        name = self.stubs.get(addr, '?')
        fn = name.split('!')[1]
        ret = 0
        if fn in ('malloc', '??2@YAPAXI@Z'):
            ret = self.alloc(self.arg(0))
        elif fn == 'realloc':
            p, n = self.arg(0), self.arg(1)
            ret = self.alloc(n)
            if p:
                old = self.sizes.get(p, 0)
                mu.mem_write(ret, bytes(mu.mem_read(p, min(old, n))))
        elif fn == 'calloc':
            ret = self.alloc(self.arg(0) * self.arg(1))
        elif fn in ('memcpy', 'memmove'):
            d, s, n = self.arg(0), self.arg(1), self.arg(2)
            mu.mem_write(d, bytes(mu.mem_read(s, n)))
            self.log.append(('memcpy', d, s, n))
            if getattr(self, 'events', None) is not None and self.sbuf <= s < self.sbuf + self.slen:
                self.events.append(('CPY', s - self.sbuf, n))
            ret = d
        elif fn == 'memset':
            d, c, n = self.arg(0), self.arg(1), self.arg(2)
            mu.mem_write(d, bytes([c & 0xff]) * n)
            ret = d
        elif fn in ('free', '??3@YAXPAX@Z'):
            ret = 0
        else:
            self.log.append(('import', name))
            if fn in ('EnterCriticalSection', 'LeaveCriticalSection', 'InitializeCriticalSection', 'DeleteCriticalSection'):
                # stdcall 1 arg: emulate ret 4
                esp = mu.reg_read(UC_X86_REG_ESP)
                r = struct.unpack('<I', mu.mem_read(esp, 4))[0]
                mu.reg_write(UC_X86_REG_ESP, esp + 8)
                mu.reg_write(UC_X86_REG_EIP, r)
                return
        mu.reg_write(UC_X86_REG_EAX, ret)

    def on_new(self, mu, addr, size, ud):
        esp = mu.reg_read(UC_X86_REG_ESP)
        r = struct.unpack('<I', mu.mem_read(esp, 4))[0]
        mu.reg_write(UC_X86_REG_EAX, self.alloc(self.arg(0)))
        mu.reg_write(UC_X86_REG_ESP, esp + 4)
        mu.reg_write(UC_X86_REG_EIP, r)

    def on_throw(self, mu, addr, size, ud):
        self.log.append(('THROW',))
        mu.emu_stop()

    def run(self, func, stream, objsize=0x800, this=None):
        mu = self.mu
        sbuf = self.alloc(len(stream) + 16)
        mu.mem_write(sbuf, stream)
        os_ = self.alloc(0x40)
        mu.mem_write(os_, struct.pack('<IIIIIII', 0x7698c0, sbuf, sbuf + len(stream), len(stream), 0, 0, 0))
        obj = this or self.alloc(objsize)
        self.obj, self.objsize, self.sbuf, self.slen = obj, objsize, sbuf, len(stream)
        esp = STACK - 0x1000
        mu.mem_write(esp, struct.pack('<II', MAGIC_RET, os_))
        mu.reg_write(UC_X86_REG_ESP, esp)
        mu.reg_write(UC_X86_REG_ECX, obj)
        events = []
        self.events = events

        def on_read(mu, access, addr, size, value, ud):
            if sbuf <= addr < sbuf + len(stream):
                events.append(('R', addr - sbuf, size))

        def on_write(mu, access, addr, size, value, ud):
            if addr == os_ + 0x10:
                events.append(('POS', value))
        h1 = mu.hook_add(UC_HOOK_MEM_READ, on_read)
        h2 = mu.hook_add(UC_HOOK_MEM_WRITE, on_write)
        self.log = []
        try:
            mu.emu_start(func, MAGIC_RET, count=2000000)
        except UcError as e:
            events.append(('ERR', str(e), hex(mu.reg_read(UC_X86_REG_EIP))))
        mu.hook_del(h1)
        mu.hook_del(h2)
        pos = struct.unpack('<I', mu.mem_read(os_ + 0x10, 4))[0]
        return events, pos, obj

    def call_thiscall(self, func, this, args=()):
        mu = self.mu
        esp = STACK - 0x2000
        mu.mem_write(esp, struct.pack('<I', MAGIC_RET) + b''.join(struct.pack('<I', a) for a in args))
        mu.reg_write(UC_X86_REG_ESP, esp)
        mu.reg_write(UC_X86_REG_ECX, this)
        mu.emu_start(func, MAGIC_RET, count=2000000)
        return mu.reg_read(UC_X86_REG_EAX)

    def make(self, cls, ci=5):
        """Instantiate a protocol via its Clone() on a zeroed template."""
        r = pickle.load(open('rtti.pkl', 'rb'))
        vt = r[cls + '@GNET'][0][0]
        import re as _re
        allvt = {v for vs in r.values() for v, o in vs}
        obj = self.alloc(0x800)
        clone = img.vtable_funcs(vt, 8)[ci]
        for ins in img.disasm(clone, 600):
            m = _re.match(r'dword ptr \[e\w\w(?: \+ (0x[0-9a-f]+|\d+))?\], (0x[0-9a-f]+)$', ins.op_str)
            if ins.mnemonic == 'mov' and m and int(m.group(2), 16) in allvt:
                off = int(m.group(1), 0) if m.group(1) else 0
                self.mu.mem_write(obj + off, struct.pack('<I', int(m.group(2), 16)))
        self.mu.mem_write(obj, struct.pack('<I', vt))
        try:
            return self.call_thiscall(clone, obj)
        except UcError as e:
            print('clone failed', e, hex(self.mu.reg_read(UC_X86_REG_EIP)))
            return obj

    def read_obj(self, obj, n):
        return bytes(self.mu.mem_read(obj, n))


def wire(events, stream):
    toks = []
    last = 0
    for e in events:
        if e[0] == 'POS':
            d = e[1] - last
            if d != 0:
                toks.append([last, d, stream[last:e[1]].hex()])
            last = e[1]
        elif e[0] == 'CPY':
            if toks and toks[-1][1] in (1, 2, 4) and toks[-1][0] + toks[-1][1] == e[1]:
                toks[-1].append('LEN')
            toks.append([e[1], e[2], 'OCTETS'])
            last = e[1] + e[2]
        elif e[0] == 'ERR':
            toks.append(['ERR', e[1], e[2]])
    out = []
    for t in toks:
        if t[0] == 'ERR':
            out.append('ERR ' + t[1] + ' ' + t[2]); continue
        if len(t) > 3 and t[3] == 'LEN':
            out.append(f'@{t[0]:3d} CU({t[2]})')
        elif t[2] == 'OCTETS':
            out[-1] += f' + octets[{t[1]}]'
        else:
            kind = {1: 'B', 2: 'I16', 4: 'I32', 8: 'I64'}.get(t[1], f'raw{t[1]}')
            out.append(f'@{t[0]:3d} {kind:4s} {t[2]}')
    return out


def describe(events, stream):
    """Collapse events into: stream[a:b] -> obj+off."""
    out = []
    lastpos = 0
    for e in events:
        if e[0] == 'POS':
            if e[1] != lastpos:
                out.append(f'  pos {lastpos:3d} -> {e[1]:3d}  bytes={stream[lastpos:e[1]].hex()}')
                lastpos = e[1]
        elif e[0] == 'W':
            out.append(f'      W obj+0x{e[1]:x} [{e[2]}] = 0x{e[3]:x}')
        elif e[0] == 'ERR':
            out.append('  ' + repr(e))
    return out


def unmarshal_of(cls):
    r = pickle.load(open('rtti.pkl', 'rb'))
    vt = r[cls + '@GNET'][0][0]
    return img.vtable_funcs(vt, 4)[1]


if __name__ == '__main__':
    target = sys.argv[1]
    ci = 5
    if ':' in target:
        target, ci = target.split(':'); ci = int(ci)
    func = int(target, 16) if target.startswith('0x') else unmarshal_of(target)
    if len(sys.argv) > 2:
        stream = bytes.fromhex(sys.argv[2])
    else:
        stream = bytes(range(1, 0x80)) * 2
    e = Emu()
    this = None
    if not target.startswith('0x'):
        this = e.make(target, ci)
    ev, pos, obj = e.run(func, stream, this=this)
    print(f'{target} unmarshal @{func:x}: consumed {pos} bytes; log={[l for l in e.log if l[0] != "memcpy"][:10]}')
    for l in wire(ev, stream):
        print('   ', l)
