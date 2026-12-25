"""One-off importer: build server/data/mines.json (gathering points) from the 1.2.6 server's npcgen.data.

* Areas come from the resource section of tools/ref126/world/npcgen.data (reference only, 1.2.6).
* A resource is kept only when its template id exists in the 0.7.2 client's MINE_ESSENCE list, so only
  gathering points the 0.7.2 client knows (name, model, tool, materials) are placed.
* Areas driven by a controller (event spawns, ctrl_id != 0) and one-shot event refresh times are skipped.
* The server places the mines inside each area at start-up and after every refresh, with 0.7.2 terrain heights.

usage: python import_mines.py
"""
import collections, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'server'))
from pwserver.npcgen import read as read_npcgen
from pwserver.gamedata import GameData

ELEMENTS = os.path.join(ROOT, 'pw-2005', 'element', 'data', 'elements.data')
NPCGEN = os.path.join(HERE, 'ref126', 'world', 'npcgen.data')
OUT = os.path.join(ROOT, 'server', 'data', 'mines.json')
MAX_REFRESH = 24 * 3600         # 1.2.6 uses 3000000 s for "spawn once" event resources: skip them


def main():
    gd = GameData(ELEMENTS)
    ng = read_npcgen(NPCGEN)
    out, skipped = [], collections.Counter()
    for a in ng['res_areas']:
        if a.ctrl_id:
            skipped['controlled'] += len(a.res)
            continue
        for r in a.res:
            if r.tid not in gd.mines:
                skipped['not in 0.7.2'] += 1
                continue
            if r.refresh > MAX_REFRESH or r.number <= 0:
                skipped['event'] += 1
                continue
            out.append({'tid': r.tid, 'name': gd.mines[r.tid]['name'],
                        'x': round(a.pos[0], 2), 'y': round(a.pos[1], 2), 'z': round(a.pos[2], 2),
                        'ext_x': round(a.ext[0], 2), 'ext_z': round(a.ext[1], 2), 'number': r.number,
                        'refresh': r.refresh, 'hei_off': round(r.hei_off, 2), 'dir': list(a.dir)})
    data = {'_source': 'areas: 1.2.6 npcgen.data resource section (reference); mines: 0.7.2 MINE_ESSENCE',
            'areas': out}
    json.dump(data, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    print('areas kept', len(out), 'mines', sum(e['number'] for e in out), 'skipped', dict(skipped))
    print('wrote', OUT)


if __name__ == '__main__':
    main()
