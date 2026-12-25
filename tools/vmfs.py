"""Read files from the 1.2.6 server VM disk (streamOptimized VMDK, Linux ext fs) without running the VM.

usage:
  python vmfs.py find <name-substring> [maxdepth]
  python vmfs.py ls <path>
  python vmfs.py get <path> <local-out>
"""
import os, sys
from dissect.hypervisor.disk.vmdk import VMDK
from dissect.volume.disk import Disk
from dissect.extfs import ExtFS

VMDK_PATH = os.path.join(os.path.dirname(__file__), 'vm', 'classico-disk001.vmdk')


def open_fs():
    fh = open(VMDK_PATH, 'rb')
    vmdk = VMDK(fh)
    disk = Disk(vmdk)
    out = []
    for part in disk.partitions:
        try:
            fs = ExtFS(part.open())
            out.append((part, fs))
        except Exception:
            pass
    return out


def walk(inode, path, depth, maxdepth, needle, hits):
    if depth > maxdepth:
        return
    try:
        entries = list(inode.iterdir())
    except Exception:
        return
    for e in entries:
        name = e.filename if isinstance(e.filename, str) else (e.filename or b'').decode('utf-8', 'replace')
        if name in ('.', '..'):
            continue
        p = path.rstrip('/') + '/' + name
        if needle in name.lower():
            hits.append(p)
        try:
            if e.filetype == 0o040000 or str(e.filetype).endswith('DIR') or e.filetype == 2:
                if p.startswith(('/proc', '/sys', '/dev', '/usr/share', '/usr/lib', '/lib', '/var/lib/dpkg')):
                    continue
                walk(e, p, depth + 1, maxdepth, needle, hits)
        except Exception:
            pass


if __name__ == '__main__':
    fss = open_fs()
    cmd = sys.argv[1]
    for part, fs in fss:
        if cmd == 'find':
            hits = []
            walk(fs.get('/'), '/', 0, int(sys.argv[3]) if len(sys.argv) > 3 else 8, sys.argv[2].lower(), hits)
            for h in hits:
                print(h)
        elif cmd == 'ls':
            try:
                for e in fs.get(sys.argv[2]).iterdir():
                    print(e.filename, e.filetype, e.size)
            except Exception as ex:
                print('err', ex)
        elif cmd == 'get':
            data = fs.get(sys.argv[2]).open().read()
            os.makedirs(os.path.dirname(os.path.abspath(sys.argv[3])), exist_ok=True)
            open(sys.argv[3], 'wb').write(data)
            print('wrote', len(data), sys.argv[3])
            break
