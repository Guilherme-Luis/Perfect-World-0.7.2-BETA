"""Run the client's elementskill.dll under Unicorn and dump the skill learning table.

usage: python skill_emu.py [out.json]
Calls the exported static functions (NextSkill, GetName, GetType, GetRequiredLevel/Sp/Money/Book)
after running the DLL's CRT start-up (which registers every skill).
"""
import json, math, os, re, struct, sys
import pefile
from unicorn import *
from unicorn.x86_const import *

DLL = os.path.join(os.path.dirname(__file__), '..', '..', 'pw-2005', 'element', 'elementskill.dll')
STUB, HEAP, STACK, RET = 0x01000000, 0x02000000, 0x08000000, 0x00ff0000

# _initterm(begin, end): call every non-null function pointer
INITTERM = bytes.fromhex('5657' '8b74240c' '8b7c2410' '3bf7' '730d' '8b06' '85c0' '7402' 'ffd0' '83c604' 'ebef' '5f5e' 'c3')
# _ftol: truncate st(0) to a 64-bit integer in edx:eax
FTOL = bytes.fromhex('83ec10' 'd97c2408' '668b442408' '80cc0c' '668944240c' 'd96c240c' 'df3c24' 'd96c2408' '8b0424' '8b542404' '83c410' 'c3')


class SkillDll:
    def __init__(self, path=DLL):
        pe = pefile.PE(path)
        self.base = pe.OPTIONAL_HEADER.ImageBase
        img = pe.get_memory_mapped_image()
        mu = self.mu = Uc(UC_ARCH_X86, UC_MODE_32)
        mu.mem_map(self.base, (len(img) + 0xfff) & ~0xfff)
        mu.mem_write(self.base, img)
        mu.mem_map(STUB, 0x10000)
        mu.mem_map(HEAP, 0x4000000)
        mu.mem_map(STACK - 0x100000, 0x100000)
        mu.mem_map(RET, 0x1000)
        mu.mem_map(0, 0x1000)       # fs:[0] (SEH chain) with a zero FS base
        mu.mem_write(RET, b'\xf4')
        self.heap = HEAP + 0x10
        self.names = {}
        k = 0
        for e in pe.DIRECTORY_ENTRY_IMPORT:
            for i in e.imports:
                name = (i.name or b'').decode()
                sa = STUB + 0x100 + k * 0x40
                k += 1
                if name == '_initterm':
                    code = INITTERM
                elif name == '_ftol':
                    code = FTOL
                elif name in ('InterlockedExchange',):
                    code = b'\xc2\x08\x00'
                    self.names[sa] = name
                elif name == 'Sleep':
                    code = b'\xc2\x04\x00'
                elif name == '_adjust_fdiv':
                    code = b'\0\0\0\0'          # data import
                else:
                    code = b'\xc3'
                    self.names[sa] = name
                mu.mem_write(sa, code)
                mu.mem_write(i.address, struct.pack('<I', sa))
        mu.hook_add(UC_HOOK_CODE, self.on_stub, begin=STUB, end=STUB + 0x10000)
        self.exports = {e.name.decode(): self.base + e.address for e in pe.DIRECTORY_ENTRY_EXPORT.symbols if e.name}
        # CRT start-up: DllMain(hinst, DLL_PROCESS_ATTACH, 0) registers the skills
        self.call(self.base + pe.OPTIONAL_HEADER.AddressOfEntryPoint, (self.base, 1, 0))

    def alloc(self, n):
        a = self.heap
        self.heap += (max(n, 1) + 0xf) & ~0xf
        return a

    def arg(self, k):
        esp = self.mu.reg_read(UC_X86_REG_ESP)
        return struct.unpack('<I', self.mu.mem_read(esp + 4 + 4 * k, 4))[0]

    def on_stub(self, mu, addr, size, ud):
        name = self.names.get(addr)
        if name is None:
            return
        r = 0
        if name in ('malloc', '??2@YAPAXI@Z'):
            r = self.alloc(self.arg(0))
        elif name == 'memmove':
            d, s, n = self.arg(0), self.arg(1), self.arg(2)
            mu.mem_write(d, bytes(mu.mem_read(s, n))); r = d
        elif name == 'strncpy':
            d, s, n = self.arg(0), self.arg(1), self.arg(2)
            src = bytes(mu.mem_read(s, n)).split(b'\0')[0]
            mu.mem_write(d, (src + b'\0' * n)[:n]); r = d
        elif name == 'InterlockedExchange':
            t, v = self.arg(0), self.arg(1)
            r = struct.unpack('<I', mu.mem_read(t, 4))[0]
            mu.mem_write(t, struct.pack('<I', v))
        elif name in ('_fpclass', '_isnan', '_finite', '_copysign', '_ecvt', '_fcvt'):
            v = self.double(0)
            if name == '_fpclass':
                r = (2 if math.isnan(v) else (0x200 if v > 0 else 4) if math.isinf(v) else
                     (0x40 if math.copysign(1, v) > 0 else 0x20) if v == 0 else (0x100 if v > 0 else 8))
            elif name == '_isnan':
                r = int(math.isnan(v))
            elif name == '_finite':
                r = int(math.isfinite(v))
            elif name == '_copysign':
                self.ret_double(math.copysign(v, self.double(2)))
            else:                       # _ecvt/_fcvt(double v, int n, int *decpt, int *sign)
                n, pdec, psign = self.arg(2), self.arg(3), self.arg(4)
                n = n if n < 0x80000000 else 0
                av = abs(v) if math.isfinite(v) else 0.0
                if name == '_fcvt':
                    digits = str(round(av * 10 ** n)) if av else '0'
                    dec = len(digits) - n
                    if digits == '0':
                        digits, dec = '0' * max(n, 1), 0
                else:
                    if av == 0:
                        digits, dec = '0' * max(n, 1), 0
                    else:
                        e = math.floor(math.log10(av)) + 1
                        digits = str(round(av * 10 ** (n - e)))
                        if len(digits) > n:
                            digits, e = digits[:n], e + 1
                        dec = e
                mu.mem_write(pdec, struct.pack('<i', dec))
                mu.mem_write(psign, struct.pack('<i', int(v < 0)))
                buf = self.alloc(len(digits) + 1)
                mu.mem_write(buf, digits.encode() + b'\0')
                r = buf
        elif name in ('_onexit', '__dllonexit'):
            r = self.arg(0)
        elif name == '_CxxThrowException':
            raise RuntimeError('C++ exception thrown inside the DLL')
        mu.reg_write(UC_X86_REG_EAX, r)

    def double(self, k):
        esp = self.mu.reg_read(UC_X86_REG_ESP)
        return struct.unpack('<d', self.mu.mem_read(esp + 4 + 4 * k, 8))[0]

    def ret_double(self, v):
        # x87 result: push v onto the FPU stack by loading it from scratch memory
        a = STUB + 0xf000
        self.mu.mem_write(a, struct.pack('<d', v))
        self.pending_fld = a

    def call(self, fn, args=()):
        mu = self.mu
        sp = STACK - 0x1000
        frame = struct.pack('<I', RET) + b''.join(struct.pack('<I', a & 0xffffffff) for a in args)
        sp -= len(frame)
        mu.mem_write(sp, frame)
        mu.reg_write(UC_X86_REG_ESP, sp)
        mu.emu_start(fn, RET, count=50_000_000)
        return mu.reg_read(UC_X86_REG_EAX)

    def fn(self, prefix):
        return next(v for k, v in self.exports.items() if k.startswith(prefix))

    def wstr(self, a, maxlen=256):
        if not a:
            return ''
        b = bytes(self.mu.mem_read(a, maxlen))
        n = next((i for i in range(0, maxlen, 2) if b[i:i + 2] == b'\0\0'), maxlen)
        return b[:n].decode('utf-16-le', 'replace')


def parse_desc(t):
    """Fields shown in the skill tooltip: range, MP, prepare/cast/interval seconds, extra damage."""
    t = re.sub(r'\^[0-9a-fA-F]{6}', '', t).replace('\u3000', ' ').replace('\r', '').replace('\n', '')
    num = lambda pat: (lambda m: float(m.group(1)) if m else None)(re.search(pat, t))
    rng = 0.0 if re.search(r'施放距离\s*近身', t) else num(r'(?:施放|施法)距离\s*([\d.]+)')
    dmg = num(r'附加\s*([\d.]+)') or num(r'造成\s*([\d.]+)\s*点?的?\S{0,4}伤害')
    return {'range': rng, 'mp': num(r'消耗真气\s*([\d.]+)') or 0,
            'prepare': num(r'(?:准备|吟唱)时间\s*([\d.]+)') or 0,
            'cast': num(r'(?:施放|施法)时间\s*([\d.]+)') or 0,
            'cooldown': num(r'(?:施放|施法)间隔\s*([\d.]+)') or 0,
            'damage': dmg or 0, 'magic': bool(re.search(r'(火|水|木|金|土)系|法术伤害|魔法伤害', t)),
            'element': (lambda m: '金木水火土'.index(m.group(1)) if m else -1)(re.search(r'(金|木|水|火|土)系', t)),
            'harmful': '伤害' in t}


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), '..', '..', 'server', 'data', 'skills.json')
    d = SkillDll()
    f_next = d.fn('?NextSkill@'); f_name = d.fn('?GetName@ElementSkill@GNET@@SAPBGI@Z')
    f_type = d.fn('?GetType@ElementSkill@GNET@@SADI@Z')
    f_desc = d.fn('?GetDescription@ElementSkill@GNET@@SAPBGIHPAGPAI@Z')
    req = {k: d.fn(f'?GetRequired{k}@ElementSkill@GNET@@SAHIH@Z') for k in ('Level', 'Sp', 'Money', 'Book')}
    buf, nbuf = d.alloc(8192), d.alloc(16)
    skills = {}
    sid = d.call(f_next, (0,))
    seen = set()
    while sid and sid not in seen and len(seen) < 5000:
        seen.add(sid)
        levels = []
        for lv in range(1, 21):
            r = {k: d.call(f, (sid, lv)) for k, f in req.items()}
            r = {k: (v - (1 << 32) if v & 0x80000000 else v) for k, v in r.items()}
            if lv > 1 and r == levels[-1][0]:
                break
            d.mu.mem_write(nbuf, struct.pack('<I', 4000))
            d.call(f_desc, (sid, lv, buf, nbuf))
            levels.append((r, parse_desc(d.wstr(buf, 8000))))
        skills[sid] = {'name': d.wstr(d.call(f_name, (sid,))), 'type': d.call(f_type, (sid,)) & 0xff,
                       'levels': [[r['Level'], r['Sp'], r['Money'], r['Book']] for r, _ in levels],
                       'use': [u for _, u in levels]}
        sid = d.call(f_next, (sid,))
    with open(out, 'w', encoding='utf-8') as fp:
        json.dump(skills, fp, ensure_ascii=False, indent=0)
    print(len(skills), 'skills ->', out)
    for k in list(skills)[:6]:
        print(k, skills[k]['name'], skills[k]['type'], skills[k]['levels'][0], skills[k]['use'][0])


if __name__ == '__main__':
    main()
