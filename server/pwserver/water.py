"""Water areas of the world map, read from the client's own maps/world/bsdata/<tile>.dat.

File: 'MOXB', u32 version (1 in 0.5.0, 2 in 0.7.2; version 2 adds a u32), then blocks at the offsets listed at
the end of the file (u32 offsets[n]; u32 n). A water block starts with the tag 0x10002000 and is stored raw;
the other blocks are grids of other data (raw in version 1, zlib pages of 32 KB in version 2).
Water block: u32 n; n x {u32 argb, f32 height, f32 ?, u32 w, u32 l, f32 cell, vec3 centre, u8 mask[w * l],
shoreline wave meshes}. The mask is row-major along +x, rows from the north (+z) edge. The wave meshes are not
decoded: the next area is found by its header signature (opaque colour, height == centre y, sane grid).
Checked against the terrain: water cells lie below the water height (~93-95%; the rest are shore cells).
"""
import os, struct

WATER_TAG = 0x10002000


def _header(u, p):
    if p + 36 > len(u):
        return None
    argb, h, _, w, l, cell, cx, cy, cz = struct.unpack_from('<IffIIffff', u, p)
    if argb >> 24 != 0xff or h != cy or not 1.0 <= cell <= 128.0 or not (0 < w <= 256 and 0 < l <= 256):
        return None
    return h, w, l, cell, cx, cz


def _section(u, start, end):
    n = struct.unpack_from('<I', u, start)[0]
    p, out = start + 4, []
    for _ in range(n):
        while p + 36 <= end and _header(u, p) is None:
            p += 4
        hd = _header(u, p) if p + 36 <= end else None
        if hd is None:
            break
        h, w, l, cell, cx, cz = hd
        p += 36
        out.append((cx - w * cell / 2, cz + l * cell / 2, w, l, cell, h, u[p:p + w * l]))
        p += w * l
    return out


def _areas(b):
    if len(b) < 20:
        return []
    cnt = struct.unpack_from('<I', b, len(b) - 4)[0]
    table = len(b) - 4 - 4 * cnt
    if not 0 < cnt < 4096 or table < 8:
        return []
    offs = sorted(struct.unpack_from('<%dI' % cnt, b, table)) + [table]
    out = []
    for o, end in zip(offs, offs[1:]):
        if o + 8 <= end and struct.unpack_from('<I', b, o)[0] == WATER_TAG:
            out += _section(b, o + 4, end)
    return out


class WaterMap:
    def __init__(self, world_dir):
        self.areas = []                 # (west x, north z, w, l, cell, height, mask)
        d = os.path.join(world_dir, 'bsdata')
        if os.path.isdir(d):
            for fn in os.listdir(d):
                if fn.endswith('.dat'):
                    self.areas += _areas(open(os.path.join(d, fn), 'rb').read())

    def height(self, x, z):
        """Water surface height at (x, z), or None when the point is not water."""
        best = None
        for x0, z0, w, l, cell, h, mask in self.areas:
            col = int((x - x0) // cell)
            row = int((z0 - z) // cell)
            if 0 <= col < w and 0 <= row < l and mask[row * w + col] and (best is None or h > best):
                best = h
        return best
