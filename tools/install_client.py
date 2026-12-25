"""Install the Perfect World 0.7.2 public beta client from its own CDs, without running the 2005 installer.

The original installer (PW_DISK1\\install.exe) unpacks data1.cab + data2.cab + data3.cab, which form one
continuous stream (format worked out for this study):
  header   u32 entry count, u32 ?, u64 total size, u64 ?, u32 number of cabs, u32 0      (32 bytes)
  entry    wchar name[256] (path relative to the install folder), u32 type (0 folder, 1 file), u32 blocks
  file     blocks x { u32 compressed size, u32 original size, zlib data }   (blocks of 51200 bytes)

Sources looked for in the repository root (the first one found is used):
  - 完美世界公测客户端.zip (or any .zip holding PW_DISK1/data1.cab), read directly without extracting it
  - folders PW_DISK1, PW_DISK2, PW_DISK3

usage: python tools/install_client.py [source] [destination]     (default destination: ./pw-2005)
       python tools/install_client.py --verify [client folder]       (checks the files against the list
                                                                       tools/client_0.7.2_build1137.sha256)
"""
import glob, hashlib, os, struct, sys, zipfile, zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MANIFEST = os.path.join(ROOT, 'tools', 'client_0.7.2_build1137.sha256')
# files that tools/setup_client.py changes on purpose (their originals are kept as .orig / .bak)
CHANGED = {'element/dbserver.conf': 'element/dbserver.conf.orig', 'element/configs.pck': 'element/configs.pck.bak'}


def verify(dest):
    """Compare an installed client with the SHA-256 list of the 0.7.2 build 1137 CDs."""
    bad = 0
    for line in open(MANIFEST, encoding='utf-8'):
        if not line.strip() or line.startswith('#'):
            continue
        h, rel = line.rstrip('\n').split('  ', 1)
        path = os.path.join(dest, *CHANGED.get(rel, rel).split('/'))
        if not os.path.exists(path) and rel in CHANGED:
            path = os.path.join(dest, *rel.split('/'))
        if not os.path.exists(path):
            print('  falta: %s' % rel); bad += 1
            continue
        with open(path, 'rb') as f:
            if hashlib.sha256(f.read()).hexdigest() != h:
                print('  diferente: %s' % rel); bad += 1
    print('verificacao: %s' % ('ok, cliente 0.7.2 build 1137 identico aos CDs' if not bad else '%d arquivo(s) com problema' % bad))
    return 0 if not bad else 1


class Stream:
    """Reads several file objects one after the other as a single stream."""
    def __init__(self, opener_list):
        self.openers = list(opener_list)
        self.cur = None

    def read(self, n):
        out = bytearray()
        while len(out) < n:
            if self.cur is None:
                if not self.openers:
                    break
                self.cur = self.openers.pop(0)()
            chunk = self.cur.read(n - len(out))
            if not chunk:
                self.cur.close()
                self.cur = None
                continue
            out += chunk
        return bytes(out)


def find_source(arg=None):
    """-> list of callables opening data1/2/3.cab, and a description"""
    cands = [arg] if arg else []
    cands += sorted(glob.glob(os.path.join(ROOT, '*.zip'))) + [ROOT]
    for c in cands:
        if not c or not os.path.exists(c):
            continue
        if os.path.isfile(c) and zipfile.is_zipfile(c):
            z = zipfile.ZipFile(c)
            names = {os.path.basename(n.replace('\\', '/')).lower(): n for n in z.namelist()}
            if all('data%d.cab' % i in names for i in (1, 2, 3)):
                return [lambda n=names['data%d.cab' % i]: z.open(n) for i in (1, 2, 3)], c
        if os.path.isdir(c):
            paths = [os.path.join(c, 'PW_DISK%d' % i, 'data%d.cab' % i) for i in (1, 2, 3)]
            if all(os.path.exists(p) for p in paths):
                return [lambda p=p: open(p, 'rb') for p in paths], c
    return None, None


def install(openers, dest):
    s = Stream(openers)
    count, _x, total, _y, ncabs, _z = struct.unpack('<IIQQII', s.read(32))
    print('%d entradas, %.0f MB' % (count, total / 1e6))
    done = written = 0
    for _ in range(count):
        raw = s.read(0x200)
        end = next((i for i in range(0, 0x200, 2) if raw[i:i + 2] == b'\0\0'), 0x200)
        name = raw[:end].decode('utf-16-le')         # the rest of the buffer is leftover memory
        kind, blocks = struct.unpack('<II', s.read(8))
        path = os.path.join(dest, *name.split('\\'))
        if kind == 0:
            os.makedirs(path, exist_ok=True)
            continue
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'wb') as out:
            for _b in range(blocks):
                csize, usize = struct.unpack('<II', s.read(8))
                data = zlib.decompress(s.read(csize))
                if len(data) != usize:
                    raise ValueError('bloco corrompido em %s' % name)
                out.write(data)
                written += usize
        done += 1
        if done % 100 == 0:
            print('  %d de cerca de %d arquivos' % (done, count))
    print('%d arquivos instalados em %s' % (done, dest))


def main():
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(errors='replace')     # Windows consoles may not show Chinese paths
    if len(sys.argv) > 1 and sys.argv[1] == '--verify':
        return verify(os.path.abspath(sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, 'pw-2005')))
    src_arg = sys.argv[1] if len(sys.argv) > 1 else None
    dest = os.path.abspath(sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, 'pw-2005'))
    if os.path.exists(os.path.join(dest, 'element', 'elementclient.exe')):
        print('Cliente ja instalado em %s' % dest)
        return 0
    openers, where = find_source(src_arg)
    if not openers:
        print('ERRO: nao encontrei o cliente. Coloque na pasta do repositorio o arquivo')
        print('      完美世界公测客户端.zip (ou as pastas PW_DISK1, PW_DISK2 e PW_DISK3).')
        return 1
    print('Instalando o cliente a partir de %s ...' % where)
    install(openers, dest)
    return verify(dest)


if __name__ == '__main__':
    sys.exit(main())
