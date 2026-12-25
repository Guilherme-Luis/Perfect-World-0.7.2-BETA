"""One-off importer: water areas of the main world from the 1.2.6 server watermap (reference only).

watermap/<n>.wmap (n = sub-terrain index, 8 x 11 grid of 1024 m, row-major from the north-west corner):
  u32 version, f32 sub width, f32 sub length, u32 count, count x {f32 cx, f32 cz, f32 half_w, f32 half_l, f32 height}
  (cx, cz relative to the sub-terrain centre; z grows to the north)
Output: server/data/water.json = [[x1, z1, x2, z2, height], ...] in world coordinates.
"""
import json, os, struct

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, 'ref126', 'world', 'watermap')
OUT = os.path.join(os.path.dirname(HERE), 'server', 'data', 'water.json')
W, L, SUB, COLS = 8192.0, 11264.0, 1024.0, 8

out = []
for fn in os.listdir(SRC):
    if not fn.endswith('.wmap'):
        continue
    n = int(fn.split('.')[0]) - 1
    sr, sc = divmod(n, COLS)
    b = open(os.path.join(SRC, fn), 'rb').read()
    cnt = struct.unpack_from('<I', b, 12)[0]
    ccx = -W / 2 + sc * SUB + SUB / 2           # sub-terrain centre in world coords
    ccz = L / 2 - sr * SUB - SUB / 2
    for i in range(cnt):
        cx, cz, hw, hl, h = struct.unpack_from('<5f', b, 16 + 20 * i)
        x, z = ccx + cx, ccz + cz
        out.append([round(x - hw, 2), round(z - hl, 2), round(x + hw, 2), round(z + hl, 2), round(h, 3)])
json.dump(out, open(OUT, 'w'))
print(len(out), 'water areas ->', OUT)
