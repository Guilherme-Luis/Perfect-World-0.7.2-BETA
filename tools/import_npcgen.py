"""One-off importer: build server/data/spawns.json from the 1.2.6 server's npcgen.data (reference only).

* Positions/groups come from tools/ref126/world/npcgen.data (copied out of the 1.2.6 server VM disk).
* Template ids are stable between versions, so a spawn is kept only when its id exists in the 0.7.2
  client's elements.data (as NPC or monster); content added after 2005 is skipped.
* Heights are re-fitted to the 0.7.2 terrain.
* Portuguese names from the 1.2.6 elements.data are stored as a readable reference ('name_pt').
Nothing from 1.2.6 is copied into the client or read by the server at runtime.

usage: python import_npcgen.py
"""
import json, math, os, random, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'server'))
from pwserver.npcgen import read as read_npcgen
from pwserver.gamedata import GameData
from pwserver.terrain import Terrain

EL072 = os.path.join(ROOT, 'pw-2005', 'element')
EL126 = os.path.join(ROOT, 'PW 126 CLIENTE', 'element', 'data', 'elements.data')
LAYOUT126 = os.path.join(HERE, 're', 'elements126_layout.json')
NPCGEN = os.path.join(HERE, 'ref126', 'world', 'npcgen.data')
OUT = os.path.join(ROOT, 'server', 'data', 'spawns.json')


def names_pt():
    """id -> Portuguese name for monsters (list 38, name at +8) and NPCs (list 57, name at +4)."""
    out = {}
    if not (os.path.exists(EL126) and os.path.exists(LAYOUT126)):
        return out
    d = open(EL126, 'rb').read()
    lay = json.load(open(LAYOUT126))
    for idx, noff in ((38, 8), (57, 4)):
        r = lay[idx]
        for k in range(r['count']):
            p = r['offset'] + k * r['size']
            tid = struct.unpack_from('<I', d, p)[0]
            out[tid] = d[p + noff:p + noff + 64].decode('utf-16-le', 'ignore').split('\0')[0].strip()
    return out


def dir_byte(dx, dz):
    # client: angle = byte * 1.40625 deg, facing = (cos a, 0, sin a)  -> angle measured from +X toward +Z
    return int(round((math.degrees(math.atan2(dz, dx)) % 360) / 1.40625)) & 0xff


def main():
    rnd = random.Random(126)
    gd = GameData(os.path.join(EL072, 'data', 'elements.data'))
    ter = Terrain(os.path.join(EL072, 'maps', 'world'))
    pt = names_pt()
    ng = read_npcgen(NPCGEN)
    out = []
    stats = {'areas': len(ng['areas']), 'kept_groups': 0, 'skipped_groups': 0, 'npc': 0, 'monster': 0}
    for a in ng['areas']:
        x0, y0, z0 = a.pos
        ex, ey, ez = (abs(v) for v in a.spread)
        d = dir_byte(a.dir[0], a.dir[2]) if (a.dir[0] or a.dir[2]) else rnd.randint(0, 255)
        hc = ter.height(x0, z0)
        # npcgen heights include buildings/platforms/bridges (same geometry in 0.7.2): trust them unless the
        # point would end up under the 0.7.2 terrain (terrain changed there)
        on_structure = hc is not None and y0 - hc > 1.5
        for g in a.groups:
            if g.tid in gd.npcs:
                kind, name = 'npc', gd.npcs[g.tid].name
            elif g.tid in gd.monsters:
                kind, name = 'monster', gd.monsters[g.tid].name
            else:
                stats['skipped_groups'] += 1
                continue
            stats['kept_groups'] += 1
            for i in range(max(1, g.amount)):
                if i == 0 or (ex == 0 and ez == 0):
                    x, z = x0, z0
                else:
                    x, z = x0 + rnd.uniform(-ex, ex), z0 + rnd.uniform(-ez, ez)
                h = ter.height(x, z)
                if h is None:
                    y = y0
                elif on_structure:
                    y = max(y0, h)
                elif i == 0 or (ex == 0 and ez == 0):
                    y = max(y0, h)
                else:
                    y = h
                e = {'kind': kind, 'tid': g.tid, 'name': name, 'x': round(x, 2), 'y': round(y, 2),
                     'z': round(z, 2), 'dir': d if i == 0 else rnd.randint(0, 255)}
                if g.tid in pt:
                    e['name_pt'] = pt[g.tid]
                if kind == 'monster':
                    e['level'] = gd.monsters[g.tid].level
                    if g.aggressive:
                        e['aggr'] = g.aggressive
                    e['respawn'] = g.respawn            # seconds, npcgen group value (1.2.6 npcgen.data)
                out.append(e)
                stats[kind] += 1
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    if os.path.exists(OUT):
        os.replace(OUT, OUT + '.generated.bak')
    json.dump(out, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    print(stats)
    print('wrote', OUT)


if __name__ == '__main__':
    main()
