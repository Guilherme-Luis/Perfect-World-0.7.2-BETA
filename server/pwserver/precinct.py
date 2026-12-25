"""Client precinct file (maps/<world>/precinct.clt, UTF-16): districts with a revive point and a polygon.

Block:  "name"
        id n_points ...
        rx, ry, rz            <- city revive point
        x y z  (n_points lines, polygon on the XZ plane)
"""
import math, re


class Precincts:
    def __init__(self, path):
        txt = open(path, 'rb').read().decode('utf-16')
        lines = [l.strip() for l in txt.splitlines()]
        self.items = []
        i = 0
        while i < len(lines):
            m = re.match(r'^"([^"]*)"$', lines[i])
            if m and i + 2 < len(lines) and re.match(r'^\d+\s+\d+', lines[i + 1]):
                head = lines[i + 1].split()
                n = int(head[1])
                rv = [float(v) for v in re.split(r'[,\s]+', lines[i + 2]) if v]
                poly = []
                for k in range(n):
                    pts = [float(v) for v in lines[i + 3 + k].split()]
                    poly.append((pts[0], pts[2]))
                self.items.append({'name': m.group(1), 'id': int(head[0]), 'revive': rv[:3], 'poly': poly})
                i += 3 + n
            else:
                i += 1

    @staticmethod
    def _inside(x, z, poly):
        c = False
        n = len(poly)
        for k in range(n):
            x1, z1 = poly[k]
            x2, z2 = poly[(k + 1) % n]
            if (z1 > z) != (z2 > z) and x < (x2 - x1) * (z - z1) / ((z2 - z1) or 1e-9) + x1:
                c = not c
        return c

    def revive_point(self, x, z):
        for p in self.items:
            if p['poly'] and self._inside(x, z, p['poly']):
                return p['revive']
        best = min(self.items, key=lambda p: math.hypot(p['revive'][0] - x, p['revive'][2] - z))
        return best['revive']
