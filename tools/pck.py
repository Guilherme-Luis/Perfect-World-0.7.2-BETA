"""Angelica Engine .pck archive tool (Perfect World client, format v2.0.2).

Layout:
  [u32 0x4DCA23EF][u32 pck size][u32 ?]  file data (zlib or stored) ...  file table ...
  [u32 0xFDFDFEEE][u32 version][u32 table_offset ^ KEY1][256 bytes copyright]
  [u32 0xF00DBEEF][u32 file_count][u32 version]
Table entry: [u32 len ^ KEY1][u32 len ^ KEY2][len bytes: zlib(entry) or raw entry]
Entry (276 bytes): char path[260] (GBK), u32 offset, u32 size, u32 csize, u32 reserved

usage:
  python pck.py list    <file.pck>
  python pck.py extract <file.pck> <outdir> [filter-substring]
  python pck.py cat     <file.pck> <path-inside>
  python pck.py replace <file.pck> <path-inside> <newfile>      (rewrites the archive; keeps a .bak)
"""
import os, struct, sys, zlib

KEY1 = 0xA8937462
KEY2 = 0xF1A43653
ASIG1 = 0xFDFDFEEE
ASIG2 = 0xF00DBEEF
HDR_MAGIC = 0x4DCA23EF
ENTRY_SIZE = 276
TAIL_SIZE = 12 + 256 + 12


class Entry:
    def __init__(self, path, offset, size, csize, reserved=0):
        self.path, self.offset, self.size, self.csize, self.reserved = path, offset, size, csize, reserved

    def pack(self):
        p = self.path.encode('gbk')[:259]
        return p.ljust(260, b'\0') + struct.pack('<IIII', self.offset, self.size, self.csize, self.reserved)


class Pck:
    def __init__(self, fn):
        self.fn = fn
        self.f = open(fn, 'rb')
        f = self.f
        f.seek(-8, 2)
        self.count, self.version = struct.unpack('<II', f.read(8))
        f.seek(-TAIL_SIZE, 2)
        sig1, ver, toff = struct.unpack('<III', f.read(12))
        self.copyright = f.read(256)
        sig2, = struct.unpack('<I', f.read(4))
        if sig1 != ASIG1 or sig2 != ASIG2:
            raise ValueError(f'not a v2 pck: {sig1:x} {sig2:x}')
        self.table_offset = toff ^ KEY1
        f.seek(0)
        self.header = f.read(12)
        f.seek(self.table_offset)
        self.entries = []
        for _ in range(self.count):
            a, b = struct.unpack('<II', f.read(8))
            n = a ^ KEY1
            if (b ^ KEY2) != n:
                raise ValueError('table entry check failed')
            raw = f.read(n)
            if n < ENTRY_SIZE:
                raw = zlib.decompress(raw)
            path = raw[:260].split(b'\0', 1)[0].decode('gbk', 'replace')
            off, size, csize, res = struct.unpack_from('<IIII', raw, 260)
            self.entries.append(Entry(path, off, size, csize, res))

    def read(self, e):
        self.f.seek(e.offset)
        data = self.f.read(e.csize)
        if e.csize < e.size:
            data = zlib.decompress(data)
        return data

    def find(self, path):
        key = path.replace('/', '\\').lower()
        for e in self.entries:
            if e.path.lower() == key:
                return e
        return None


def write_pck(fn, header, files, version=0x00020002, copyright=None):
    """files: list of (path, data). Rebuilds an archive from scratch."""
    out = open(fn, 'wb')
    out.write(header[:12] if header else struct.pack('<III', HDR_MAGIC, 0, 0))
    entries = []
    for path, data in files:
        comp = zlib.compress(data, 9)
        if len(comp) >= len(data):
            comp = data
        e = Entry(path, out.tell(), len(data), len(comp))
        out.write(comp)
        entries.append(e)
    table_offset = out.tell()
    for e in entries:
        raw = e.pack()
        c = zlib.compress(raw, 9)
        if len(c) >= ENTRY_SIZE:
            c = raw
        out.write(struct.pack('<II', len(c) ^ KEY1, len(c) ^ KEY2))
        out.write(c)
    out.write(struct.pack('<III', ASIG1, version, table_offset ^ KEY1))
    cr = copyright or b'Angelica File Package'.ljust(256, b"\0")
    out.write(cr[:256].ljust(256, b'\0'))
    out.write(struct.pack('<III', ASIG2, len(entries), version))
    total = out.tell()
    out.seek(4)
    out.write(struct.pack('<I', total))
    out.close()


def main(argv):
    if len(argv) < 3:
        print(__doc__)
        return 1
    cmd, fn = argv[1], argv[2]
    p = Pck(fn)
    if cmd == 'list':
        for e in p.entries:
            print(f'{e.size:10d} {e.csize:10d}  {e.path}')
        print(f'{len(p.entries)} files')
    elif cmd == 'extract':
        outdir = argv[3]
        flt = argv[4].lower() if len(argv) > 4 else None
        n = 0
        for e in p.entries:
            if flt and flt not in e.path.lower():
                continue
            dst = os.path.join(outdir, *e.path.split('\\'))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            with open(dst, 'wb') as o:
                o.write(p.read(e))
            n += 1
        print(f'extracted {n} files to {outdir}')
    elif cmd == 'cat':
        e = p.find(argv[3])
        if not e:
            print('not found'); return 1
        sys.stdout.buffer.write(p.read(e))
    elif cmd == 'replace':
        target, newfile = argv[3], argv[4]
        new = open(newfile, 'rb').read()
        files = []
        found = False
        for e in p.entries:
            if e.path.lower() == target.replace('/', '\\').lower():
                files.append((e.path, new)); found = True
            else:
                files.append((e.path, p.read(e)))
        if not found:
            files.append((target.replace('/', '\\'), new))
        header, cr, ver = p.header, p.copyright, p.version
        p.f.close()
        bak = fn + '.bak'
        if not os.path.exists(bak):
            os.replace(fn, bak)
        write_pck(fn, header, files, ver, cr)
        print(f'{"replaced" if found else "added"} {target} in {fn} (backup: {bak})')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
