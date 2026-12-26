"""Game world: players, NPCs / monsters, visibility, simple AI and melee combat."""
import asyncio, heapq, json, logging, math, os, random, struct, time, unicodedata
from .octets import LE, from_utf16, Writer
from . import protocols as P
from .gamedata import GameData
from .terrain import Terrain
from .water import WaterMap
from . import spawns as SP
from .precinct import Precincts
from .inventory import Inventory
from .gamedata import EQUIP_LISTS
from . import rules126 as R
from . import equipment as EQ
from . import tasks as TK
from .quests import Quests          # game rules/values derived from the 1.2.6 server (see rules126.py)

log = logging.getLogger('world')


class S2C:
    SELF_INFO_1 = 0x08
    NOTIFY_POS = 0x0E                 # f32 pos[3]; int worldtag  (client jumps there, loading the map if needed)
    HOST_DIED = 0x1C                  # int killer; f32 pos[3]   (opens the revive dialog)
    TRASH_PW_STATE = 0x81             # u8 has password
    TRASH_OPEN = 0x82                 # u16 capacity (client opens Win_Storage)
    TRASH_CLOSE = 0x83
    TRASH_MONEY = 0x84                # u32 money in storage
    TRASH_EXCHANGE = 0x85             # u8 a; u8 b              (inside storage)
    TRASH_MOVE = 0x86                 # u8 src; u8 dst; u32 n   (inside storage)
    TRASH_EXG_PACK = 0x87             # u8 trash; u8 pack       (swap storage <-> pack)
    PACK_TO_TRASH = 0x88              # u8 pack; u8 trash; u32 n
    TRASH_TO_PACK = 0x89              # u8 trash; u8 pack; u32 n
    TRASH_EXG_MONEY = 0x8A            # i32 pack delta; i32 storage delta
    UNFREEZE_ITEM = 0xB5              # u8 where; u16 slot  (client greys out items it asked to move)
    BREATH = 0xBD                     # int breath; int max_breath  (host is under water: camera dives, breath bar)
    STOP_BREATH = 0xBE                # (empty)  host surfaced
    PLAYER_REVIVAL = 0x1D             # int id; u16 type (0 town, 1 in place); f32 pos[3]
    NPC_INFO_LIST = 0x09              # u16 count, info_npc[count]
    OBJECT_LEAVE_SLICE = 0x0D         # int id   (NPC ids are routed to the NPC manager and removed)
    OBJECT_MOVE = 0x0F                # int id; f32 dest[3]; u16 use_time(ms); i16 speed(8.8); u8 mode
    NPC_DIED = 0x14                   # int id; int killer
    HOST_START_ATTACK = 0x54          # int target; u16 ammo left; u8 ?  (enters melee work)
    SELF_STOPATTACK = 0x17            # u32 flags
    SELF_ATTACKRESULT = 0x18          # int target; int damage; u8 flag; u8 speed(x50ms)
    BE_ATTACKED = 0x1A                # int attacker; int damage; u8 equip(0x7f none); u8 flag; i8 speed
    NPC_INFO_00 = 0x21                # int id; int hp; int max_hp
    PICKUP_MONEY = 0x1E               # int amount (client adds it and prints "获得了 %d 金币")
    OBTAIN_ITEM = 0x63                # same layout as PICKUP_ITEM, message "获得 %d 个 %s"
    PICKUP_ITEM = 0x1F                # int tid; u16 amount; u16 slot_total; u8 where; u8 slot
    EQUIP_ITEM = 0x30                 # u8 pack; u8 equip; u16 pack count; u16 equip count (swap)
    EXCHANGE_PACK_ITEM = 0x2C         # u8 a; u8 b
    MOVE_PACK_ITEM = 0x2D             # u8 src; u8 dst; u16 count
    MATTER_INFO_LIST = 0x0A          # u16 count; info_matter {int id; int tid; f32 pos[3]}[count]
    MATTER_ENTER = 0x12               # info_matter (20 bytes): an item appears on the ground
    MATTER_DISAPPEAR = 0x15           # int id (ids 0xC0000000|n are routed to the matter manager)
    START_FLY = 0x60                  # int id: take off (host flag 0x10, fly work)
    STOP_FLY = 0x61                   # int id: land
    SIT_DOWN = 0x6F                   # int id
    STAND_UP = 0x70                   # int id
    DO_EMOTE = 0x71                   # int id; u16 emote (0..28, the "E" panel emotes)
    REMOVE_ITEM = 0x2E                # u8 where; u8 slot; u16 count; int tid; u8 reason
    SELF_ITEM_INFO = 0x28             # u8 where; u8 slot; int tid; int count; u16 crc; u16 len; data
    RECEIVE_EXP = 0x24                # u16 exp; u16 sp
    GATHER_START = 0x6B               # int player; int mine; u16 time (ms; the client adds 2 s) -> work 5
    GATHER_STOP = 0x6C                # int player: ends the gathering work / animation
    RUSH_MODE = 0xCF                  # u8 on: host flag 0x591 (flysword rush, the client spends fly time too)
    UNSELECT = 0x27                   # (empty)
    NPC_GREETING = 0x46               # int npc id: client opens the NPC's service dialog
    SELECT_TARGET = 0x34              # int id  (client only targets after this confirmation)
    SELF_INFO_00 = 0x26               # level, hp/mp, exp, sp, ap (36 bytes)
    SELF_INVENTORY_DETAIL = 0x2B      # u8 where, u8 capacity, u32 len, data
    SELF_GET_PROPERTY = 0x32          # u32 status points + ROLEEXTPROP (37 dwords)
    MONEY = 0x52                      # u32 money, u32 max money
    SKILL_DATA = 0x5A                 # int count; {i16 id; i8 level; i16 ability}[count]
    SKILL_SP_COST = 0x5E              # int sp  (client subtracts it)
    LEARN_SKILL = 0x5F                # int id; int level  (adds/updates the skill; level 0 removes)
    OBJECT_CAST_SKILL = 0x55          # int caster; int target; int skill; u16 prepare ms; u8 level
    SELF_SKILL_INTERRUPTED = 0x57     # u8 reason
    SET_COOLDOWN = 0xC6               # int index (<0x11 generic, 0x400+id skill); int ms
    SKILL_END = 0x7B                  # (empty) host's current skill finished
    TASK_DATA = 0x69                  # u32 len, active[len], u32 len, finished[len]


INV_PACK, INV_EQUIP, INV_TASK, INV_TRASH = 0, 1, 2, 3
MONEY_TID = 3044                    # 金币: the money pile on the ground (0.7.2 elements list 26; 1.2.6 uses the same id)
PACK_SIZE, EQUIP_SIZE, TRASH_SIZE = 32, 18, 16
TASK_PACK_SIZE = 20                 # quest items (任务物品 tab)
VIEW, VIEW_DROP, CELL = 110.0, 140.0, 64.0
TICK = 0.25
RETURN_HOME_RANGE = R.RETURN_HOME_RANGE
NPC_ID_BASE = 0x80000000


def dist2d(a, b):
    return math.hypot(a[0] - b[0], a[2] - b[2])


def dir_byte(src, dst):
    # client: angle = byte * 1.40625 deg, facing = (cos a, 0, sin a)
    return int(round((math.degrees(math.atan2(dst[2] - src[2], dst[0] - src[0])) % 360) / 1.40625)) & 0xff


class Npc:
    def __init__(self, nid, spec, templ):
        self.nid = nid
        self.kind = spec['kind']
        self.tid = spec['tid']
        self.name = spec.get('name_pt') or spec['name']
        self.name_cn = spec['name']
        self.home = [spec['x'], spec['y'], spec['z']]
        self.pos = list(self.home)
        self.dir = spec.get('dir', 0)
        self.templ = templ
        self.max_hp = templ.hp if templ else 100
        self.hp = self.max_hp
        self.alive = True
        self.respawn_at = 0
        self.target = None              # Player being fought
        self.aggro_until = 0
        self.returning = False
        self.next_attack = 0
        self.next_wander = time.time() + random.uniform(0, R.RAMBLE_PERIOD)   # desynchronise the herd
        self.busy_until = 0             # moving
        # npcgen group respawn time in seconds (1.2.6 npcgen.data); the corpse stays 4 s, so never less
        self.respawn = max(5, spec.get('respawn', 10))
        aggr = spec.get('aggr', 0)
        self.aggressive = bool(templ) and (aggr == 1 or (aggr == 0 and templ.aggressive == 1))


class Player:
    def __init__(self, session, roleinfo, extra):
        self.s = session
        self.info = roleinfo
        self.roleid = roleinfo.roleid
        self.name = from_utf16(roleinfo.name)
        self.pos = [roleinfo.posx, roleinfo.posy, roleinfo.posz]
        self.dir = 0
        self.exp = extra['exp']
        self.sp = extra['sp']
        self.money = extra['money']
        self.level = max(1, roleinfo.level)
        self.ap, self.max_ap = 0, 100
        self.visible = set()
        self.visible_matters = set()
        self.target = None
        self.attacking = False
        self.next_attack = 0
        self.last_hit_taken = 0
        self.dead = False
        self.underwater = False
        self.breath, self.max_breath = 120, 120   # [1.2.6: breath_ctrl ctor, capacity 120]
        self.talk_npc = None
        self.worldtag = roleinfo.worldtag or 1
        self.blob = session.server.db.get_json(self.roleid)
        self.pack = Inventory(PACK_SIZE, self.blob.get('pack'))
        self.equip = Inventory(EQUIP_SIZE, self.blob.get('equip'))
        self.trash = Inventory(TRASH_SIZE, self.blob.get('trash'))
        self.task_pack = Inventory(TASK_PACK_SIZE, self.blob.get('task_pack'))
        self.trash_money = self.blob.get('trash_money', 0)
        self.skills = {int(k): v for k, v in self.blob.get('skills', {}).items()}   # skill id -> level
        self.cast = None                # skill being cast (dict), see World.c2s_29
        self.cooldowns = {}             # skill id -> time it can be used again
        self.hp_acc = self.mp_acc = 0       # 1/8 regen accumulators [1.2.6: gactive_imp::func::Update]
        self.sit_since = 0                  # 0 = standing
        self.flying = False
        self.gather = None              # gathering in progress (dict), see World.c2s_36
        self.rush = False               # flysword rush mode ("speed fly" in the E panel)
        self.combat_until = 0
        self.recalc()
        self.hp, self.mp = self.max_hp, self.max_mp

    def recalc(self):
        # [1.2.6: player_template / property_policy] class base values + level growth + stat points,
        # plus the equipped weapon (slot 0), armor totals and the flying item.
        self.cls = self.info.occupation
        pts = tuple(self.blob.get('points', (0, 0, 0, 0)))
        eq = getattr(self, 'equip', None)
        wa = eq.attrs(0) if eq else None
        if wa and wa.get('kind'):
            wa = None
        arm = EQ.armor_totals([eq.attrs(i) for i in range(1, len(eq.slots))]) if eq else None
        bonus = EQ.addon_bonus([eq.attrs(i) for i in range(len(eq.slots))]) if eq else None
        st = R.player_stats(self.cls, self.level, pts, EQ.weapon_props(wa) if wa else None, arm, bonus)
        fa = eq.attrs(EQ.FLY_SLOT) if eq else None
        # [1.2.6: general_aerocraft_item::OnActivate / flysword_fly_filter::Active -> EnhanceFlySpeed]
        # the flying item's speed is added; a flysword in rush mode adds its rush speed on top
        st['fly_speed'] = st['fly_speed'] + (fa['speed'] if fa else 0.0) + \
            (fa.get('rush', 0.0) if fa and self.rush else 0.0)
        self.stats = st
        self.vit, self.eng, self.str, self.agi = st['vitality'], st['energy'], st['strength'], st['agility']
        self.max_hp, self.max_mp = st['max_hp'], st['max_mp']
        self.dmg_low, self.dmg_high = st['damage_low'], st['damage_high']
        self.defense, self.armor, self.attack_rate = st['defense'], st['armor'], st['attack']
        self.attack_interval = st['attack_speed'] / 20.0          # ticks of 50 ms
        # [1.2.6: player_template::GetStatusPointPerLevel] 5 free points per level
        self.status_points = max(0, R.STATUS_POINTS_PER_LEVEL * (self.level - 1) - sum(pts))
        self.hp = min(getattr(self, 'hp', self.max_hp), self.max_hp)
        self.mp = min(getattr(self, 'mp', self.max_mp), self.max_mp)


class World:
    def __init__(self, server):
        self.server = server
        self.players = {}
        self.npcs = {}
        self.grid = {}
        el = os.path.join(server.client_dir, 'element')
        t0 = time.time()
        self.gd = GameData(os.path.join(el, 'data', 'elements.data'))
        self.terrain = Terrain(os.path.join(el, 'maps', 'world'))
        # the client's own water areas (maps/world/bsdata): where water monsters may swim
        self.sea = WaterMap(os.path.join(el, 'maps', 'world'))
        specs = SP.load_or_generate(os.path.join(server.data_dir, 'spawns.json'), self.gd, self.terrain,
                                    os.path.join(el, 'maps', 'world'))
        dry = 0
        for k, spec in enumerate(specs):
            templ = self.gd.monsters.get(spec['tid']) if spec['kind'] == 'monster' else None
            n = Npc(NPC_ID_BASE | (k + 1), spec, templ)
            g = self.terrain.height(n.home[0], n.home[2]) if templ is not None else None
            if g is not None and templ.habitat == 0:
                # ground monsters stand on the ground: tools/import_npcgen.py gave every member of a spread npcgen
                # area the centre height when the centre was above the 0.7.2 terrain, so members spread down a
                # slope (and spots whose 1.2.6 ground was higher) hung in the air
                n.home[1] = g             # (and walking always follows the terrain: see npc_move)
                n.pos = list(n.home)
            elif g is not None and templ.habitat == 2:
                n.home[1] = max(n.home[1], g + 1.0)     # flyers stay off the ground
                n.pos = list(n.home)
            elif g is not None and templ.habitat == 1:
                spot = self.water_spot(n.home[0], n.home[2])
                if spot is None:
                    dry += 1            # a fish on dry land with no water within 40 m: not spawned
                    continue
                x, z, s = spot           # on the shore: moved to the nearest water
                n.home = [x, min(n.home[1], s) if (x, z) == (n.home[0], n.home[2]) else s - 0.3, z]
                n.pos = list(n.home)
            self.npcs[n.nid] = n
            self.grid.setdefault(self._cell(n.home), []).append(n)
        log.info('world: %d npcs/monsters loaded in %.1fs (%d water monsters on dry land not spawned, %d water areas)',
                 len(self.npcs), time.time() - t0, dry, len(self.sea.areas))
        self.dead = {}                  # nid -> Npc waiting to respawn
        self.matters = {}               # items on the ground and gathering points: id -> dict
        self.matter_seq = 0
        self.mgrid = {}                 # cell -> set of matter ids
        self.mine_respawns = []         # (time, area index)
        mpath = os.path.join(server.data_dir, 'mines.json')
        self.mine_areas = json.load(open(mpath, encoding='utf-8'))['areas'] if os.path.exists(mpath) else []
        for k, a in enumerate(self.mine_areas):
            for _ in range(a['number']):
                self.spawn_mine(k)
        log.info('world: %d gathering points', sum(1 for m in self.matters.values() if m.get('mine')))
        self.precincts = Precincts(os.path.join(el, 'maps', 'world', 'precinct.clt'))
        self.targets = {t['id']: t for t in SP.load_towns(os.path.join(el, 'maps', 'world'))}
        wpath = os.path.join(server.data_dir, 'water.json')
        self.water = json.load(open(wpath)) if os.path.exists(wpath) else []
        # skill learning table dumped from the client's elementskill.dll (tools/re/skill_emu.py):
        # id -> {name, type, levels: [[required level, sp, money, book], ...]}
        spath = os.path.join(server.data_dir, 'skills.json')
        self.skills = {int(k): v for k, v in json.load(open(spath, encoding='utf-8')).items()} if os.path.exists(spath) else {}
        # quests: the client's own data/tasks.data (0.7.2), engine in quests.py
        tasks, _top = TK.load(os.path.join(el, 'data', 'tasks.data'))
        self.quests = Quests(self, tasks)
        log.info('world: %d quests', len(tasks))
        apath = os.path.join(server.data_dir, 'addons126.json')
        if os.path.exists(apath):
            EQ.ADDON_RULES.update(json.load(open(apath, encoding='utf-8'))['addons'])
        self._task = None
        self.trace = False              # !trace: log every C2S command (debugging)

    def start(self):
        if self._task is None:
            self._task = asyncio.get_running_loop().create_task(self._run())

    # ---------- helpers ----------
    @staticmethod
    def _cell(pos):
        return int(pos[0] // CELL), int(pos[2] // CELL)

    def _near(self, pos, radius):
        cx, cz = self._cell(pos)
        r = int(radius // CELL) + 1
        for dx in range(-r, r + 1):
            for dz in range(-r, r + 1):
                for n in self.grid.get((cx + dx, cz + dz), ()):
                    if dist2d(n.pos, pos) <= radius:
                        yield n

    @staticmethod
    def cmd(cmd_id, body: bytes = b''):
        return struct.pack('<H', cmd_id) + body

    def watchers(self, n):
        return [p for p in self.players.values() if n.nid in p.visible]

    def broadcast_npc(self, n, data):
        for p in self.watchers(n):
            p.s.send_game(data)

    # ---------- lifecycle ----------
    def enter(self, session, roleid):
        self.start()
        rr = self.server.db.role(roleid)
        if not rr:
            log.warning('enter: no role %d', roleid)
            return
        ri, extra = rr
        p = Player(session, ri, extra)
        # equipment stored before its kind was generated (e.g. decorations bought earlier) gets attributes now
        for inv in (p.pack, p.equip, p.trash):
            for s in inv.slots:
                if s and len(s) < 3:
                    attrs = self.new_attrs(s[0])
                    if attrs:
                        s[2:] = [attrs]
        p.recalc()
        session.player = p
        self.players[p.roleid] = p
        log.info('%s (%d) entered world at %s', p.name, p.roleid, p.pos)
        self.send_self_info(p)

    def leave(self, p):
        self.players.pop(p.roleid, None)
        for n in self.npcs.values():
            if n.target is p:
                n.target = None
        self.save(p)
        log.info('%s left world', p.name)

    def save(self, p):
        p.info.posx, p.info.posy, p.info.posz = p.pos
        p.info.level = p.level
        p.info.worldtag = p.worldtag
        p.info.lastlogin_time = int(time.time())
        self.server.db.save_role(p.info, exp=p.exp, sp=p.sp, money=p.money)
        p.blob['pack'] = p.pack.dump()
        p.blob['equip'] = p.equip.dump()
        p.blob['trash'] = p.trash.dump()
        p.blob['task_pack'] = p.task_pack.dump()
        p.blob['trash_money'] = p.trash_money
        p.blob['skills'] = {str(k): v for k, v in p.skills.items()}
        self.server.db.set_json(p.roleid, p.blob)

    # ---------- S2C builders ----------
    def send_self_info(self, p):
        b = LE().i32(p.roleid).f32(p.pos[0]).f32(p.pos[1]).f32(p.pos[2])
        b.i32(p.exp).i32(p.sp).u16(0).u16(0).u8(p.dir).u32(0)
        p.s.send_game(self.cmd(S2C.SELF_INFO_1, b.bytes()))

    def send_self_info_00(self, p):
        b = LE().i16(p.level).u8(0).u8(0).i32(p.hp).i32(p.max_hp).i32(p.mp).i32(p.max_mp)
        b.i32(p.exp).i32(p.sp).i32(p.ap).i32(p.max_ap)
        p.s.send_game(self.cmd(S2C.SELF_INFO_00, b.bytes()))

    def send_ext_props(self, p):
        # u32 status points + extend_prop (148 bytes, same layout as the 1.2.6 gs struct extend_prop)
        st = p.stats
        b = LE().u32(p.status_points)
        b.i32(p.vit).i32(p.eng).i32(p.str).i32(p.agi).i32(p.max_hp).i32(p.max_mp)
        b.i32(st['hp_gen']).i32(st['mp_gen'])
        b.f32(st['walk_speed']).f32(st['run_speed']).f32(st['swim_speed']).f32(st['fly_speed'])
        b.i32(p.attack_rate).i32(p.dmg_low).i32(p.dmg_high).i32(st['attack_speed']).f32(st['attack_range'])
        for _ in range(10):                 # addon_damage[5] {low, high}
            b.i32(0)
        b.i32(st['magic_low']).i32(st['magic_high'])
        for r in st['resistance']:          # resistance[5]
            b.i32(r)
        b.i32(p.defense).i32(p.armor)
        b.i32(p.max_ap)
        p.s.send_game(self.cmd(S2C.SELF_GET_PROPERTY, b.bytes()))

    def send_inventory(self, p, where, inv):
        b = LE().u32(len(inv.dump()))
        for e in inv.dump():
            slot, tid, count = e[:3]
            data = self.item_content(tid, e[3] if len(e) > 3 else None)
            b.i32(slot).i32(tid).i32(count).u16(0).u16(len(data)).raw(data)
        items = b.bytes()
        p.s.send_game(self.cmd(S2C.SELF_INVENTORY_DETAIL, LE().u8(where).u8(len(inv.slots)).u32(len(items)).raw(items).bytes()))

    def item_content(self, tid, attrs):
        """Attribute bytes of an item instance (equipment only)."""
        if attrs and (tid in self.gd.weapons or tid in self.gd.armors or tid in self.gd.decorations
                      or tid in self.gd.flyswords or tid in self.gd.wings):
            return EQ.item_bytes(attrs)
        return b''

    def new_attrs(self, tid, dropped=False):
        for table, gen, kind in ((self.gd.weapons, EQ.generate_weapon, 'weapon'),
                                 (self.gd.armors, EQ.generate_armor, 'armor'),
                                 (self.gd.decorations, EQ.generate_decoration, 'decoration')):
            e = table.get(tid)
            if e:
                a = gen(e, self.gd.weapon_subs.get(e['sub']), dropped) if kind == 'weapon' else gen(e, dropped)
                # [1.2.6: GEN_ADDON_MODE] drops roll random addons from the drop list; shop items are plain
                # unless the item has fixed addons (fixed_props)
                if dropped or e.get('fixed_props'):
                    a['addons'] = EQ.generate_addons(e, self.gd.addon_table)
                    EQ.apply_addons(a, kind)
                return a
        if tid in self.gd.flyswords:
            return EQ.generate_flysword(self.gd.flyswords[tid])
        if tid in self.gd.wings:
            return EQ.generate_wing(self.gd.wings[tid])
        return None

    def give_item(self, p, tid, count=1, cmd=S2C.PICKUP_ITEM, dropped=False):
        it = self.gd.items.get(tid)
        if not it:
            return 0
        given = 0
        for slot, added, total in p.pack.add(tid, count, it.pile):
            attrs = self.new_attrs(tid, dropped)
            if attrs:
                p.pack.slots[slot][2:] = [attrs]
            p.s.send_game(self.cmd(cmd, LE().i32(tid).u16(added).u16(total).u8(INV_PACK).u8(slot).bytes()))
            if attrs:                   # the pickup message has no content: send the instance details
                self.send_item_info(p, INV_PACK, slot)
            given += added
        if given < count:
            self.system_msg(p, 'mochila cheia')
        return given

    def give_money(self, p, amount):
        if amount > 0:
            p.money += amount
            p.s.send_game(self.cmd(S2C.PICKUP_MONEY, LE().i32(amount).bytes()))

    def loot(self, p, n):
        # [1.2.6: gnpc_imp::DropItemFromData / itemdataman::generate_item_from_monster] - see rules126.
        # Money and items fall on the ground around the corpse (gmatter_money_imp / gmatter_item_imp),
        # reserved for the killer for the first 30 s.
        t = n.templ
        for amount in R.money_drops(t.money_avg, t.money_var, p.level, t.level):
            self.drop_to_ground(n.pos, MONEY_TID, amount, None, p.roleid)
        for tid in R.item_drops(t.drop_counts, t.drops, p.level, t.level):
            it = self.gd.items.get(tid)
            # weapons/armor/decorations get generated attributes
            if it and (it.list not in EQUIP_LISTS or tid in self.gd.weapons or tid in self.gd.armors
                       or tid in self.gd.decorations):
                self.drop_to_ground(n.pos, tid, 1, self.new_attrs(tid, True), p.roleid)
                log.info('%s drops %s', n.name, it.name)

    def c2s_11(self, p, body):          # equip / unequip: u8 pack slot; u8 equip slot (items are swapped)
        k, e = body[0], body[1]
        if k >= PACK_SIZE or e >= EQUIP_SIZE:
            return self.send_inventory(p, INV_PACK, p.pack)
        item = p.pack.slots[k]
        if item:
            a = p.pack.attrs(k)
            tid = item[0]
            if tid in self.gd.flyswords or tid in self.gd.wings:
                # [1.2.6: flysword_item / angel_wing_item::VerifyRequirement] level; wings only for the
                # winged-elf classes 6 and 7
                ok = e == EQ.FLY_SLOT and a and p.level >= a['req_level'] and (tid in self.gd.flyswords or p.cls in (6, 7))
            else:
                # the sub type's equip_mask lists the allowed slots (rings have two)
                ess = self.gd.armors.get(tid) or self.gd.decorations.get(tid)
                mask = 1 if tid in self.gd.weapons else ess['equip_mask'] if ess else 0
                ok = (mask >> e) & 1 and a and EQ.can_equip(a, p.cls, p.level, p.stats)
            if not ok:
                it = self.gd.items.get(tid)
                slot_ok = e == EQ.FLY_SLOT if (tid in self.gd.flyswords or tid in self.gd.wings) else (mask >> e) & 1
                why = 'nao e equipamento' if not a else 'slot errado' if not slot_ok else 'requisitos nao atendidos'
                log.info('%s cannot equip %s in slot %d (%s)', p.name, it.name if it else tid, e, why)
                self.system_msg(p, 'nao e possivel equipar este item (%s)' % why)
                self.send_inventory(p, INV_PACK, p.pack)
                self.send_inventory(p, INV_EQUIP, p.equip)
                # the client greys out both slots while waiting: release them (S2C 0xb5)
                p.s.send_game(self.cmd(S2C.UNFREEZE_ITEM, LE().u8(INV_PACK).u16(k).bytes()))
                p.s.send_game(self.cmd(S2C.UNFREEZE_ITEM, LE().u8(INV_EQUIP).u16(e).bytes()))
                return
        if e == EQ.FLY_SLOT and p.flying:
            self.land(p)
        p.pack.slots[k], p.equip.slots[e] = p.equip.slots[e], p.pack.slots[k]
        pk, eq = p.pack.slots[k], p.equip.slots[e]
        # S2C 0x30: u8 pack; u8 equip; u16 count now in the pack slot; u16 count now in the equip slot
        p.s.send_game(self.cmd(S2C.EQUIP_ITEM, LE().u8(k).u8(e).u16(pk[1] if pk else 0).u16(eq[1] if eq else 0).bytes()))
        # the client moves the item objects themselves, frozen flag included: the one coming back from the
        # equipment stays greyed out unless both slots are released (S2C 0xb5)
        p.s.send_game(self.cmd(S2C.UNFREEZE_ITEM, LE().u8(INV_PACK).u16(k).bytes()))
        p.s.send_game(self.cmd(S2C.UNFREEZE_ITEM, LE().u8(INV_EQUIP).u16(e).bytes()))
        p.recalc()
        self.send_ext_props(p)
        self.send_self_info_00(p)
        self.save(p)
        log.info('%s equip slot %d: %s', p.name, e, self.gd.items[eq[0]].name if eq else '-')

    # ---------- "E" panel actions ----------
    def c2s_2e(self, p, body):          # sit down (meditate, 打坐)
        if p.dead or p.flying or p.sit_since:
            return
        p.sit_since = time.time()
        p.attacking = False
        p.s.send_game(self.cmd(S2C.SIT_DOWN, LE().u32(p.roleid).bytes()))

    def c2s_2f(self, p, body):          # stand up
        if p.sit_since:
            p.sit_since = 0
            p.s.send_game(self.cmd(S2C.STAND_UP, LE().u32(p.roleid).bytes()))

    def c2s_30(self, p, body):          # emote: u16 id
        emote = struct.unpack_from('<H', body)[0]
        if not p.dead:
            p.s.send_game(self.cmd(S2C.DO_EMOTE, LE().u32(p.roleid).u16(emote).bytes()))

    def toggle_fly(self, p):
        """[1.2.6: flysword_item / angel_wing_item::OnUse] using the equipped flying item takes off or lands"""
        a = p.equip.attrs(EQ.FLY_SLOT)
        if p.flying:
            return self.land(p)
        if not a or p.dead or p.sit_since:
            return
        if a['kind'] == 'wing':
            if p.mp < a['mp_launch']:
                return self.system_msg(p, 'MP insuficiente para voar')
            p.mp -= a['mp_launch']
            self.send_self_info_00(p)
        p.flying = True
        p.s.send_game(self.cmd(S2C.START_FLY, LE().u32(p.roleid).bytes()))
        log.info('%s takes off', p.name)

    def land(self, p):
        self.set_rush(p, False)
        if p.flying:
            p.flying = False
            p.s.send_game(self.cmd(S2C.STOP_FLY, LE().u32(p.roleid).bytes()))
            self.send_item_info(p, INV_EQUIP, EQ.FLY_SLOT)
            log.info('%s lands', p.name)

    def fly_tick(self, p):
        """Once per second in the air.  [1.2.6: flysword_fly_filter::Heartbeat] a flysword spends fly time only
        in rush mode (SpendFlyTime -> flysword_item::OnFlying), and rush ends when the time runs out;
        wings cost mp_per_second."""
        a = p.equip.attrs(EQ.FLY_SLOT)
        if not a or p.dead:
            return self.land(p)
        if a['kind'] == 'flysword':
            if p.rush:
                a['cur_time'] = max(0, a['cur_time'] - 1)
                if a['cur_time'] <= 0:
                    self.set_rush(p, False)
        else:
            if p.mp < a['mp_per_second']:
                self.system_msg(p, 'MP insuficiente para continuar voando')
                return self.land(p)
            p.mp -= a['mp_per_second']
            self.send_self_info_00(p)

    def set_rush(self, p, on):
        a = p.equip.attrs(EQ.FLY_SLOT)
        on = bool(on and p.flying and a and a['kind'] == 'flysword' and a['cur_time'] > 0)
        if on == p.rush:
            return
        p.rush = on
        p.recalc()
        self.send_ext_props(p)
        p.s.send_game(self.cmd(S2C.RUSH_MODE, LE().u8(1 if on else 0).bytes()))
        if not on:
            self.send_item_info(p, INV_EQUIP, EQ.FLY_SLOT)     # current fly time
        log.info('%s rush mode %s', p.name, 'on' if on else 'off')

    def c2s_5a(self, p, body):          # flysword rush ("speed fly", E panel 17): int on
        on = struct.unpack_from('<i', body)[0] if len(body) >= 4 else 0
        a = p.equip.attrs(EQ.FLY_SLOT)
        if on and a and a['kind'] == 'flysword' and a['cur_time'] <= 0:
            self.system_msg(p, 'a espada voadora esta sem energia: recarregue com pedras de elemento')
        self.set_rush(p, on)

    def c2s_2b(self, p, body):          # recharge the equipped flysword: u8 pack slot (element stones); int count
        slot, count = struct.unpack_from('<Bi', body)
        s = p.pack.slots[slot] if slot < PACK_SIZE else None
        a = p.equip.attrs(EQ.FLY_SLOT)
        it = self.gd.items.get(s[0]) if s else None
        if s and it and it.list == 27 and a and a['kind'] == 'flysword' and a['time_per_element'] > 0 and count > 0:
            # [1.2.6: flysword_item::OnCharge] each element stone adds time_per_element up to max_time;
            # only the stones needed are used (gplayer_imp::RechargeEquippedFlySword -> DecAmount)
            tpe = a['time_per_element']
            need = -(-(a['max_time'] - a['cur_time']) // tpe) if a['cur_time'] < a['max_time'] else 0
            used = min(need, count, s[1])
            if used > 0:
                a['cur_time'] = min(a['max_time'], a['cur_time'] + used * tpe)
                tid = s[0]
                p.pack.remove(slot, used)
                p.s.send_game(self.cmd(S2C.REMOVE_ITEM, LE().u8(INV_PACK).u8(slot).u16(used).i32(tid).u8(0).bytes()))
                self.send_item_info(p, INV_EQUIP, EQ.FLY_SLOT)
                log.info('%s recharges the flysword with %d x %s -> %d/%d', p.name, used, it.name,
                         a['cur_time'], a['max_time'])
            else:
                self.system_msg(p, 'a espada voadora ja esta carregada')
        p.s.send_game(self.cmd(S2C.UNFREEZE_ITEM, LE().u8(INV_PACK).u16(slot).bytes()))
        p.s.send_game(self.cmd(S2C.UNFREEZE_ITEM, LE().u8(INV_EQUIP).u16(EQ.FLY_SLOT).bytes()))

    def c2s_16(self, p, body):          # spend status points: int vitality, energy, strength, agility
        add = struct.unpack_from('<4i', body)
        if any(x < 0 for x in add) or sum(add) == 0 or sum(add) > p.status_points:
            return self.send_ext_props(p)
        pts = list(p.blob.get('points', (0, 0, 0, 0)))
        p.blob['points'] = [a + b for a, b in zip(pts, add)]
        p.recalc()
        self.send_ext_props(p)
        self.send_self_info_00(p)
        self.save(p)
        log.info('%s spends status points %s -> %s', p.name, add, p.blob['points'])

    def c2s_28(self, p, body):          # use item: u8 where; u8 count; u16 slot; int tid
        if len(body) < 8 or p.dead:
            return
        where, _, slot, tid = struct.unpack_from('<BBHi', body)
        if where == INV_EQUIP and slot == EQ.FLY_SLOT:       # "fly" in the E panel uses the equipped item
            return self.toggle_fly(p)
        s = p.pack.slots[slot] if where == INV_PACK and slot < PACK_SIZE else None
        it = self.gd.items.get(tid)
        if not s or s[0] != tid or not it:
            return
        if it.list == 24:               # town scroll (回城香): back to the nearest town
            p.pack.remove(slot, 1)
            p.s.send_game(self.cmd(S2C.REMOVE_ITEM, LE().u8(where).u8(slot).u16(1).i32(tid).u8(0).bytes()))
            pos = self.town_point(p.pos)
            log.info('%s uses %s -> %s', p.name, it.name, self.nearest_town(pos)['name'])
            p.attacking = False
            return self.teleport(p, pos, 1)
        if it.medicine and p.level >= it.level:
            p.pack.remove(slot, 1)
            p.s.send_game(self.cmd(S2C.REMOVE_ITEM, LE().u8(where).u8(slot).u16(1).i32(tid).u8(0).bytes()))
            cd, hp, hps, mp, mps = it.medicine
            log.info('%s uses %s (+%d hp, +%d mp)', p.name, it.name, hp, mp)
            asyncio.get_running_loop().create_task(self._heal_over_time(p, hp, hps, mp, mps))
        else:
            log.info('%s uses item %s (not implemented)', p.name, it.name)

    async def _heal_over_time(self, p, hp, hps, mp, mps):
        steps = max(1, hps, mps)
        for k in range(steps):
            if p.dead or p.roleid not in self.players:
                return
            if hp:
                p.hp = min(p.max_hp, p.hp + (hp // max(1, hps) if hps else (hp if k == 0 else 0)))
            if mp:
                p.mp = min(p.max_mp, p.mp + (mp // max(1, mps) if mps else (mp if k == 0 else 0)))
            self.send_self_info_00(p)
            await asyncio.sleep(1)

    def c2s_09(self, p, body):          # get item detail: u8 where, u8 slot
        if len(body) < 2:
            return
        where, slot = body[0], body[1]
        inv = p.pack if where == INV_PACK else p.equip if where == INV_EQUIP else None
        if inv and slot < len(inv.slots):
            self.send_item_info(p, where, slot, inv)

    def send_item_info(self, p, where, slot, inv=None):
        inv = inv or (p.pack if where == INV_PACK else p.equip)
        s = inv.slots[slot]
        if s:
            data = self.item_content(s[0], inv.attrs(slot))
            p.s.send_game(self.cmd(S2C.SELF_ITEM_INFO, LE().u8(where).u8(slot).i32(s[0]).i32(s[1]).u16(0)
                                   .u16(len(data)).raw(data).bytes()))

    @staticmethod
    def npc_info(n):
        # int nid; int tid; float pos[3]; u16 crc; u8 dir; u32 state  (27 bytes)
        return LE().u32(n.nid).i32(n.tid).f32(n.pos[0]).f32(n.pos[1]).f32(n.pos[2]).u16(0).u8(n.dir).u32(0).bytes()

    def npc_hp(self, n):
        return self.cmd(S2C.NPC_INFO_00, LE().u32(n.nid).i32(max(0, n.hp)).i32(n.max_hp).bytes())

    def water_spot(self, x, z):
        """(x, z, surface) of swimmable water at or nearest to (x, z) within 40 m, else None."""
        for r in (0, 8, 16, 24, 32, 40):
            for k in range(1 if r == 0 else 16):
                a = k * math.pi / 8
                px, pz = x + r * math.cos(a), z + r * math.sin(a)
                s = self.sea.height(px, pz)
                g = self.terrain.height(px, pz)
                if s is not None and g is not None and g <= s - 0.3:
                    return px, pz, s
        return None

    def npc_step(self, n, dest, speed, run, stop_short=0.0):
        """Move toward dest at most ~1.2 s of travel (the client snaps moves longer than 15 m)."""
        d = dist2d(n.pos, dest) - stop_short
        if d <= 0.3:
            return False
        step = min(d, max(2.0, speed * 1.2))
        tot = dist2d(n.pos, dest)
        k = step / tot if tot > 0 else 0
        return self.npc_move(n, [n.pos[0] + (dest[0] - n.pos[0]) * k, n.pos[1] + (dest[1] - n.pos[1]) * k,
                                 n.pos[2] + (dest[2] - n.pos[2]) * k], speed, run)

    def npc_move(self, n, dest, speed, run=False):
        """Move by the monster's habitat (elements.data MONSTER_ESSENCE +0x344). False: the move is refused."""
        d = dist2d(n.pos, dest)
        ms = int(d / max(speed, 0.1) * 1000)
        y = self.terrain.height(dest[0], dest[2])
        habitat = n.templ.habitat if n.templ is not None else 0
        if habitat == 2:                    # air: keep flying (wander at the spawn altitude, dive to a target)
            y = max((y if y is not None else dest[1]) + 1.0, dest[1])
        elif habitat == 1:                  # water: never leave it; at most up to the surface
            surface = self.sea.height(dest[0], dest[2])
            if surface is None or (y is not None and y > surface - 0.3):
                return False                # dry land (or too shallow to swim)
            y = min(max(y, dest[1]) if y is not None else dest[1], surface)
        elif y is None:
            y = dest[1]
        dest = [dest[0], y, dest[2]]
        n.dir = dir_byte(n.pos, dest)
        pkt = self.cmd(S2C.OBJECT_MOVE, LE().u32(n.nid).f32(dest[0]).f32(dest[1]).f32(dest[2])
                       .u16(min(ms, 65000)).i16(int(speed * 256)).u8(1 if run else 0).bytes())
        old = self._cell(n.pos)
        n.pos = dest
        new = self._cell(n.pos)
        if old != new:
            self.grid[old].remove(n)
            self.grid.setdefault(new, []).append(n)
        n.busy_until = time.time() + ms / 1000
        self.broadcast_npc(n, pkt)
        return True

    # ---------- visibility ----------
    def update_view(self, p):
        new = [n for n in self._near(p.pos, VIEW) if n.alive and n.nid not in p.visible]
        if new:
            infos = [self.npc_info(n) for n in new]
            for k in range(0, len(infos), 40):
                chunk = infos[k:k + 40]
                p.s.send_game(self.cmd(S2C.NPC_INFO_LIST, LE().u16(len(chunk)).raw(b''.join(chunk)).bytes()))
            p.visible.update(n.nid for n in new)
        gone = [nid for nid in p.visible if dist2d(self.npcs[nid].pos, p.pos) > VIEW_DROP]
        for nid in gone:
            p.visible.discard(nid)
            p.s.send_game(self.cmd(S2C.OBJECT_LEAVE_SLICE, LE().u32(nid).bytes()))
        # items on the ground
        new = [m for m in self._near_matters(p.pos, VIEW) if m['id'] not in p.visible_matters]
        if new:
            p.s.send_game(self.cmd(S2C.MATTER_INFO_LIST, LE().u16(len(new)).raw(b''.join(self.matter_info(m) for m in new)).bytes()))
            p.visible_matters.update(m['id'] for m in new)
        for mid in [mid for mid in p.visible_matters if mid not in self.matters or dist2d(self.matters[mid]['pos'], p.pos) > VIEW_DROP]:
            p.visible_matters.discard(mid)
            p.s.send_game(self.cmd(S2C.MATTER_DISAPPEAR, LE().u32(mid).bytes()))

    # ---------- items on the ground (matters) ----------
    @staticmethod
    def matter_info(m):
        return LE().u32(m['id']).u32(m['tid'] & 0xffff).f32(m['pos'][0]).f32(m['pos'][1]).f32(m['pos'][2]).bytes()

    def _near_matters(self, pos, radius):
        cx, cz = self._cell(pos)
        r = int(radius // CELL) + 1
        for dx in range(-r, r + 1):
            for dz in range(-r, r + 1):
                for mid in self.mgrid.get((cx + dx, cz + dz), ()):
                    m = self.matters[mid]
                    if dist2d(m['pos'], pos) <= radius:
                        yield m

    def add_matter(self, m):
        self.matters[m['id']] = m
        self.mgrid.setdefault(self._cell(m['pos']), set()).add(m['id'])
        for q in self.players.values():
            if dist2d(q.pos, m['pos']) <= VIEW:
                q.visible_matters.add(m['id'])
                q.s.send_game(self.cmd(S2C.MATTER_ENTER, self.matter_info(m)))

    def spawn_mine(self, k):
        """[1.2.6: mine_spawner::CreateMine] a gathering point at a random spot of its npcgen resource area"""
        a = self.mine_areas[k]
        x = a['x'] + random.uniform(-a['ext_x'], a['ext_x'])
        z = a['z'] + random.uniform(-a['ext_z'], a['ext_z'])
        h = self.terrain.height(x, z)
        y = (h if h is not None else a['y']) + a['hei_off']
        self.matter_seq += 1
        self.add_matter({'id': 0xC0000000 | self.matter_seq, 'tid': a['tid'], 'mine': True, 'area': k,
                         'pos': [x, y, z], 'expire': None, 'gatherer': None})

    def drop_to_ground(self, at, tid, count, attrs, owner):
        """[1.2.6: DropItemData -> gmatter_item_imp, life 300 s, owner-only for the first 30 s]"""
        self.matter_seq += 1
        a = random.uniform(0, 2 * math.pi)
        r = random.uniform(0.5, 1.5)
        pos = [at[0] + r * math.cos(a), at[1], at[2] + r * math.sin(a)]
        h = self.terrain.height(pos[0], pos[2])
        if h is not None and abs(h - at[1]) < 3:
            pos[1] = h
        self.add_matter({'id': 0xC0000000 | self.matter_seq, 'tid': tid, 'count': count, 'attrs': attrs, 'pos': pos,
                         'expire': time.time() + R.MATTER_LIFE, 'owner': owner,
                         'owner_until': time.time() + R.MATTER_OWNER_TIME})

    def remove_matter(self, mid):
        m = self.matters.pop(mid, None)
        if m:
            self.mgrid.get(self._cell(m['pos']), set()).discard(mid)
        for q in self.players.values():
            if mid in q.visible_matters:
                q.visible_matters.discard(mid)
                q.s.send_game(self.cmd(S2C.MATTER_DISAPPEAR, LE().u32(mid).bytes()))

    def c2s_0e(self, p, body):          # drop a pack item on the ground: u8 slot; u16 count
        slot, cnt = struct.unpack_from('<BH', body)
        s = p.pack.slots[slot] if slot < PACK_SIZE else None
        if not s or p.dead:
            return self.send_inventory(p, INV_PACK, p.pack)
        tid, attrs = s[0], p.pack.attrs(slot)
        n = p.pack.remove(slot, max(1, cnt))
        p.s.send_game(self.cmd(S2C.REMOVE_ITEM, LE().u8(INV_PACK).u8(slot).u16(n).i32(tid).u8(0).bytes()))
        self.drop_to_ground(p.pos, tid, n, attrs, p.roleid)
        log.info('%s drops %s x%d', p.name, self.gd.items[tid].name if tid in self.gd.items else tid, n)

    def c2s_0f(self, p, body):          # drop an equipped item on the ground: u8 equip slot
        slot = body[0]
        s = p.equip.slots[slot] if slot < EQUIP_SIZE else None
        if not s or p.dead:
            return self.send_inventory(p, INV_EQUIP, p.equip)
        tid, cnt, attrs = s[0], s[1], p.equip.attrs(slot)
        p.equip.slots[slot] = None
        p.s.send_game(self.cmd(S2C.REMOVE_ITEM, LE().u8(INV_EQUIP).u8(slot).u16(cnt).i32(tid).u8(0).bytes()))
        self.drop_to_ground(p.pos, tid, cnt, attrs, p.roleid)
        p.recalc()
        self.send_ext_props(p)
        self.send_self_info_00(p)

    def c2s_06(self, p, body):          # pick up: int matter id; int tid
        mid, tid = struct.unpack_from('<Ii', body)
        m = self.matters.get(mid)
        if not m or m.get('mine') or p.dead or dist2d(m['pos'], p.pos) > 6.0:
            return
        if m['owner'] != p.roleid and time.time() < m['owner_until']:
            return self.system_msg(p, 'este item ainda pertence a outro jogador')
        if m['tid'] == MONEY_TID:
            self.remove_matter(mid)
            return self.give_money(p, m['count'])
        it = self.gd.items.get(m['tid'])
        if not it:
            return self.remove_matter(mid)
        free = sum(1 for x in p.pack.slots if x is None)
        if it.pile <= 1 and free < m['count']:
            return self.system_msg(p, 'mochila cheia')
        self.remove_matter(mid)
        if m['attrs']:
            for slot, added, total in p.pack.add(m['tid'], 1, 1):
                p.pack.slots[slot][2:] = [m['attrs']]
                p.s.send_game(self.cmd(S2C.PICKUP_ITEM, LE().i32(m['tid']).u16(added).u16(total).u8(INV_PACK).u8(slot).bytes()))
                self.send_item_info(p, INV_PACK, slot)
        else:
            self.give_item(p, m['tid'], m['count'])

    # ---------- gathering (mines, herbs, chests) ----------
    def c2s_36(self, p, body):          # gather: int mine; u16 tool where; u16 tool slot; int tool tid; int task
        mid, where, slot, tool_tid, task = struct.unpack_from('<IHHii', body)
        m = self.matters.get(mid)
        if p.gather or p.dead or p.flying:
            return
        if not m or not m.get('mine'):
            return self.system_msg(p, 'nao ha nada para coletar aqui')
        e = self.gd.mines[m['tid']]
        if dist2d(m['pos'], p.pos) > 8.0:
            return self.system_msg(p, 'muito longe para coletar')
        if m['gatherer'] and m['gatherer'] in self.players:
            return self.system_msg(p, 'outro jogador ja esta coletando aqui')   # [1.2.6: ERR_MINE_HAS_BEEN_LOCKED]
        if e['tool']:
            # [1.2.6: gmatter_mine_imp GM_MSG_GATHER_REQUEST] the request names the tool; it must be the
            # mine's id_equipment_required and really be in the pack
            s = p.pack.slots[slot] if where == INV_PACK and slot < PACK_SIZE else None
            if not s or s[0] != e['tool']:
                tool = self.gd.items.get(e['tool'])
                return self.system_msg(p, 'precisa de %s para coletar' % (tool.name if tool else e['tool']))
        # [1.2.6: mine_spawner::GenerateMineParam] gather time = Rand(time_min, time_max) seconds
        secs = random.randint(min(e['time']), max(e['time']))
        m['gatherer'] = p.roleid
        p.sit_since = 0
        p.gather = {'mid': mid, 'tid': m['tid'], 'end': time.time() + secs, 'pos': list(p.pos), 'slot': slot}
        pkt = self.cmd(S2C.GATHER_START, LE().u32(p.roleid).u32(mid).u16(min(secs * 1000, 65535)).bytes())
        for q in self.players.values():
            if dist2d(q.pos, p.pos) <= VIEW:
                q.s.send_game(pkt)
        log.info('%s gathers %s (%d s)', p.name, e['name'], secs)

    def gather_stop(self, p):
        g = p.gather
        if not g:
            return
        p.gather = None
        m = self.matters.get(g['mid'])
        if m and m.get('gatherer') == p.roleid:
            m['gatherer'] = None
        pkt = self.cmd(S2C.GATHER_STOP, LE().u32(p.roleid).bytes())
        for q in self.players.values():
            if dist2d(q.pos, p.pos) <= VIEW:
                q.s.send_game(pkt)

    def gather_done(self, p):
        g = p.gather
        m = self.matters.get(g['mid'])
        self.gather_stop(p)
        if not m:
            return
        e = self.gd.mines[m['tid']]
        # [1.2.6: mine_spawner::GenerateMineParam] material = RandSelect(materials); amount = num2 with
        # probability2, otherwise num1
        amount = e['num2'] if random.random() < e['prob2'] else e['num1']
        if e['materials'] and amount > 0:
            item = e['materials'][EQ.rand_select([pr for _i, pr in e['materials']])][0]
            got = self.give_item(p, item, amount, cmd=S2C.OBTAIN_ITEM)
            if not got:
                return                  # pack full: the mine stays
            log.info('%s gathered %s x%d', p.name, self.gd.items[item].name if item in self.gd.items else item, got)
        else:
            self.system_msg(p, 'nada encontrado (missao nao implementada)')
        if e['tool'] and e['eliminate_tool']:
            # [1.2.6: gather_result.eliminate_tool] the tool (e.g. a chest key) is used up
            s = p.pack.slots[g['slot']] if g['slot'] < PACK_SIZE else None
            if s and s[0] == e['tool']:
                p.pack.remove(g['slot'], 1)
                p.s.send_game(self.cmd(S2C.REMOVE_ITEM, LE().u8(INV_PACK).u8(g['slot']).u16(1).i32(e['tool']).u8(0).bytes()))
        if e['exp'] or e['sp']:
            self.gain_exp(p, e['exp'], e['sp'])   # [1.2.6: gplayer_imp::ReceiveExp(exp, skillpoint)]
        if not e['permanent']:
            # [1.2.6: gmatter_mine_imp::BeMined -> mine_spawner::Reclaim] gone until the npcgen refresh time
            self.remove_matter(m['id'])
            heapq.heappush(self.mine_respawns, (time.time() + max(5, self.mine_areas[m['area']]['refresh']), m['area']))

    # ---------- C2S ----------
    def on_c2s(self, p, data: bytes):
        if len(data) < 2:
            return
        cmd = struct.unpack_from('<H', data)[0]
        body = data[2:]
        if self.trace:
            log.info('trace C2S 0x%02x %s', cmd, body.hex())
        h = getattr(self, f'c2s_{cmd:02x}', None)
        if h:
            h(p, body)
        else:
            log.info('C2S 0x%02x (%d) %s', cmd, len(body), body.hex())

    def c2s_27(self, p, body):
        pack, equip, task = body[0], body[1], body[2]
        log.info('%s GET_ALL_DATA pack=%d equip=%d task=%d', p.name, pack, equip, task)
        self.send_self_info_00(p)
        self.send_ext_props(p)
        if pack:
            self.send_inventory(p, INV_PACK, p.pack)
        if equip:
            self.send_inventory(p, INV_EQUIP, p.equip)
        if task:
            self.send_inventory(p, INV_TASK, p.task_pack)
        p.s.send_game(self.cmd(S2C.MONEY, LE().u32(p.money).u32(2000000000).bytes()))
        self.send_skills(p)
        # Task data completes host initialisation; its handler makes the client request its UI config.
        self.quests.send_data(p)
        self.update_view(p)

    def stop_attack(self, p, why=''):
        """[1.2.6: session_normal_attack ends when another session (move, cancel) replaces it] the host
        leaves its melee work on SELF_STOPATTACK; without it every new attack result pulls the character
        back into the swing animation and the movement the player asked for is lost"""
        if p.attacking:
            p.attacking = False
            p.s.send_game(self.cmd(S2C.SELF_STOPATTACK, LE().u32(0).bytes()))
            log.info('%s stops attacking (%s)', p.name, why)

    def c2s_00(self, p, body):          # move: cur(3f) next(3f) use_time speed mode stamp
        if len(body) >= 24:
            self.stop_attack(p, 'move')
            p.pos = list(struct.unpack_from('<3f', body, 12))
            if p.gather and dist2d(p.pos, p.gather['pos']) > 1.0:
                self.gather_stop(p)
            self.update_view(p)
            self.check_water(p)

    def c2s_07(self, p, body):          # stop move: pos(3f) ...
        if len(body) >= 12:
            p.pos = list(struct.unpack_from('<3f', body, 0))
            self.update_view(p)
            self.check_water(p)

    def water_height(self, x, z):
        h = None
        for x1, z1, x2, z2, wh in self.water:
            if x1 <= x <= x2 and z1 <= z <= z2 and (h is None or wh > h):
                h = wh
        return h

    def check_water(self, p):
        w = self.water_height(p.pos[0], p.pos[2])
        under = w is not None and p.pos[1] + 1.6 < w and not p.dead
        if under and not p.underwater:
            p.underwater = True
            p.s.send_game(self.cmd(S2C.BREATH, LE().i32(p.breath).i32(p.max_breath).bytes()))
        elif not under and p.underwater:
            p.underwater = False
            p.s.send_game(self.cmd(S2C.STOP_BREATH))

    def c2s_02(self, p, body):          # select target
        tid = struct.unpack_from('<I', body)[0]
        p.target = tid
        p.s.send_game(self.cmd(S2C.SELECT_TARGET, LE().u32(tid).bytes()))
        n = self.npcs.get(tid)
        if n:
            p.s.send_game(self.npc_hp(n))
            log.info('%s selects %s (%s)', p.name, n.name, n.kind)

    def c2s_08(self, p, body):          # unselect / cancel
        p.target = None
        p.attacking = False
        p.s.send_game(self.cmd(S2C.UNSELECT))

    def c2s_03(self, p, body):          # normal attack (u8 force)
        n = self.npcs.get(p.target)
        log.info('%s attacks %s (dist %.1f)', p.name, n.name if n else hex(p.target or 0),
                 dist2d(p.pos, n.pos) if n else -1)
        if n and n.kind == 'monster' and n.alive:
            p.attacking = True
            p.next_attack = min(p.next_attack, time.time() + 0.3)
            # HOST_START_ATTACK puts the host in melee "work", which plays the swing animation on
            # every SELF_ATTACKRESULT (without it only the damage numbers appear)
            p.s.send_game(self.cmd(S2C.HOST_START_ATTACK, LE().u32(n.nid).u16(0).u8(0).bytes()))
        else:
            p.s.send_game(self.cmd(S2C.SELF_STOPATTACK, LE().u32(0).bytes()))

    def c2s_23(self, p, body):          # talk to NPC (hello)
        tid = struct.unpack_from('<I', body)[0]
        n = self.npcs.get(tid)
        log.info('%s talks to %s', p.name, n.name if n else hex(tid))
        if n and n.kind == 'npc':
            p.talk_npc = n
            p.s.send_game(self.cmd(S2C.NPC_GREETING, LE().u32(n.nid).bytes()))

    def c2s_25(self, p, body):          # NPC service: int type; int len; data
        if len(body) < 8:
            return
        stype, ln = struct.unpack_from('<2i', body)
        data = body[8:8 + ln]
        n = p.talk_npc
        h = getattr(self, f'service_{stype}', None)
        ok = False
        if h:
            try:
                ok = h(p, n, data) is not False
            except Exception:
                log.exception('service %d failed', stype)
        else:
            log.info('%s: NPC service %d from %s (%s)', p.name, stype, n.name if n else '?', data.hex())
            self.system_msg(p, f'serviço {stype} ainda não implementado')
        if not ok:
            self.service_fail(p, n)

    def service_7(self, p, n, data):    # task out (发放任务): u32 quest id
        self.quests.accept(p, struct.unpack_from('<I', data)[0])

    def service_8(self, p, n, data):    # task in (完成任务): u32 quest id
        self.quests.hand_in(p, struct.unpack_from('<I', data)[0])

    def c2s_31(self, p, body):          # task notify: u32 len; task_notify_base data
        ln = struct.unpack_from('<I', body)[0] if len(body) >= 4 else 0
        self.quests.on_client(p, body[4:4 + ln])

    def give_task_item(self, p, tid, count=1):
        it = self.gd.items.get(tid)
        pile = it.pile if it else 1
        for slot, added, total in p.task_pack.add(tid, count, pile):
            p.s.send_game(self.cmd(S2C.PICKUP_ITEM, LE().i32(tid).u16(added).u16(total).u8(INV_TASK).u8(slot).bytes()))

    def take_item(self, p, inv, tid, count):
        where = INV_TASK if inv is p.task_pack else INV_PACK
        for slot, s in enumerate(inv.slots):
            if count <= 0:
                break
            if s and s[0] == tid:
                n = min(count, s[1])
                inv.remove(slot, n)
                count -= n
                p.s.send_game(self.cmd(S2C.REMOVE_ITEM, LE().u8(where).u8(slot).u16(n).i32(tid).u8(0).bytes()))

    def service_fail(self, p, n):
        """Choosing a service closes the NPC dialog but keeps the client's 'talking to NPC' state
        (movement locked) until a service window is closed.  When the server cannot answer, reopen
        the NPC dialog so closing it releases the character."""
        if n:
            p.s.send_game(self.cmd(S2C.NPC_GREETING, LE().u32(n.nid).bytes()))

    def service_5(self, p, n, data):    # teleport (transmit): int index into the NPC's destination list
        idx = struct.unpack_from('<i', data)[0] if len(data) >= 4 else -1
        tpl = self.gd.npcs.get(n.tid) if n else None
        dests = self.gd.transmit.get(tpl.transmit, []) if tpl else []
        if not (0 <= idx < len(dests)):
            log.info('%s: bad teleport index %d', p.name, idx)
            self.system_msg(p, 'destino de teleporte inválido')
            return False
        target, fee, minlvl = dests[idx]
        t = self.targets.get(target)
        if not t:
            log.info('%s: unknown teleport target %d', p.name, target)
            self.system_msg(p, 'destino de teleporte desconhecido')
            return False
        if p.level < minlvl:
            self.system_msg(p, f'nível mínimo para este destino: {minlvl}')
            return False
        if p.money >= fee:
            p.money -= fee
            p.s.send_game(self.cmd(S2C.MONEY, LE().u32(p.money).u32(2000000000).bytes()))
        log.info('%s teleports to %s (%d)', p.name, t['name'], target)
        p.attacking = False
        self.teleport(p, [t['x'], t['y'], t['z']], 1)

    def send_money(self, p):
        p.s.send_game(self.cmd(S2C.MONEY, LE().u32(p.money).u32(2000000000).bytes()))

    def service_1(self, p, n, data):    # buy from NPC: u32 0; u32 n; n x {int tid; int shop_index; int count}
        if len(data) < 8:
            return
        cnt = struct.unpack_from('<I', data, 4)[0]
        items = [struct.unpack_from('<3i', data, 8 + 12 * k) for k in range(cnt) if 8 + 12 * k + 12 <= len(data)]
        cost = sum(self.gd.items[t].shop_price * c for t, _, c in items if t in self.gd.items and c > 0)
        if cost > p.money:
            return self.system_msg(p, 'dinheiro insuficiente')
        p.money -= cost
        self.send_money(p)
        for tid, _, c in items:
            if tid in self.gd.items and c > 0:
                self.give_item(p, tid, c, S2C.OBTAIN_ITEM)
        log.info('%s bought %s for %d', p.name, [(self.gd.items[t].name, c) for t, _, c in items if t in self.gd.items], cost)

    def service_19(self, p, n, data):   # sell to NPC: u32 ?; u32 n; n x {int tid; u16 slot; int count}
        if len(data) < 8:
            return
        cnt = struct.unpack_from('<I', data, 4)[0]
        gain = 0
        for k in range(cnt):
            o = 8 + 10 * k
            if o + 10 > len(data):
                break
            tid, slot, c = struct.unpack_from('<iHi', data, o)
            s = p.pack.slots[slot] if slot < PACK_SIZE else None
            if not s or s[0] != tid:
                continue
            n_ = p.pack.remove(slot, c)
            p.s.send_game(self.cmd(S2C.REMOVE_ITEM, LE().u8(INV_PACK).u8(slot).u16(n_).i32(tid).u8(0).bytes()))
            gain += self.gd.items[tid].price * n_ if tid in self.gd.items else 0
        p.money += gain
        self.send_money(p)
        log.info('%s sold items for %d', p.name, gain)

    # ---------- skills ----------
    def c2s_29(self, p, body):          # cast skill: int id; u8 force; u8 count; int targets[count]
        sid, force, cnt = struct.unpack_from('<iBB', body)
        targets = list(struct.unpack_from(f'<{cnt}I', body, 6)) if len(body) >= 6 + 4 * cnt else []
        now = time.time()
        sk, lv = self.skills.get(sid), p.skills.get(sid, 0)

        def fail(msg=None):
            p.s.send_game(self.cmd(S2C.SELF_SKILL_INTERRUPTED, LE().u8(0).bytes()))
            if msg:
                self.system_msg(p, msg)
            return None
        if p.dead or not sk or not lv or p.cast:
            return fail()
        use = sk['use'][min(lv, len(sk['use'])) - 1]
        if p.cooldowns.get(sid, 0) > now:
            return fail()
        mp = int(math.ceil(use['mp']))
        if p.mp < mp:
            return fail('MP insuficiente')
        n = self.npcs.get(targets[0]) if targets else None
        if use['harmful']:
            if not n or n.kind != 'monster' or not n.alive:
                return fail()
            rng = (use['range'] or 0) + (4.0 if not use['range'] else 3.0)   # melee skills: weapon reach
            if dist2d(p.pos, n.pos) > rng + 2.0:
                return fail('alvo muito longe')
        p.mp -= mp
        self.send_self_info_00(p)
        p.attacking = False
        prep, cast = use['prepare'], use['cast']
        cd = max(use['cooldown'], prep + cast)
        p.cooldowns[sid] = now + cd
        # SET_COOLDOWN: int index (0x400 + skill id for skills); int ms -> greys out the skill icon
        p.s.send_game(self.cmd(S2C.SET_COOLDOWN, LE().i32(0x400 + sid).i32(int(cd * 1000)).bytes()))
        p.cast = {'sid': sid, 'lv': lv, 'use': use, 'target': n.nid if n else 0,
                  'fire': now + prep, 'end': now + prep + max(cast, 0.3), 'done': False}
        p.s.send_game(self.cmd(S2C.OBJECT_CAST_SKILL, LE().u32(p.roleid).u32(n.nid if n else 0).i32(sid)
                               .u16(int(prep * 1000)).u8(lv).bytes()))
        log.info('%s casts %s lv%d on %s', p.name, sk['name'], lv, n.name if n else '-')

    def cast_step(self, p, now):
        c = p.cast
        if p.dead:
            p.cast = None
            return
        if not c['done'] and now >= c['fire']:
            c['done'] = True
            n = self.npcs.get(c['target'])
            use = c['use']
            if use['harmful'] and n and n.alive and n.kind == 'monster':
                # skill tooltip: "base attack + X" -> weapon roll + X through the normal attack pipeline
                if use['magic']:
                    self.player_magic_hit(p, n, now, use)
                else:
                    self.player_hit(p, n, now, extra=int(use['damage']))
        if now >= c['end']:
            p.cast = None
            p.s.send_game(self.cmd(S2C.SKILL_END))

    @staticmethod
    def skill_max_level(sk):
        """Real number of levels: elementskill.dll may answer one level past the last with all requirements 0
        (飞行器精通); only a free first level is a real all-zero level."""
        lv = sk['levels']
        n = len(lv)
        while n > 1 and list(lv[n - 1][:3]) == [0, 0, 0]:
            n -= 1
        return n

    def send_skills(self, p):
        # SKILL_DATA: int count; {i16 id; i8 level; i16 ability}[count] (passed to ElementSkill::LoadSkillData)
        b = LE().u32(len(p.skills))
        for sid, lv in p.skills.items():
            b.raw(struct.pack('<hbh', sid, lv, 0))
        p.s.send_game(self.cmd(S2C.SKILL_DATA, b.bytes()))

    def service_9(self, p, n, data):    # learn skill: int skill id (next level)
        if len(data) < 4:
            return False
        sid = struct.unpack_from('<i', data)[0]
        sk = self.skills.get(sid)
        if not sk:
            self.system_msg(p, f'habilidade {sid} desconhecida')
            return True
        lv = p.skills.get(sid, 0) + 1
        if lv > self.skill_max_level(sk):
            self.system_msg(p, f"{sk['name']} ja esta no nivel maximo")
            return True
        req_level, sp, money, book = sk['levels'][lv - 1]
        if p.level < req_level:
            self.system_msg(p, f"{sk['name']} nivel {lv}: requer nivel {req_level}")
        elif p.sp < sp:
            self.system_msg(p, f"{sk['name']} nivel {lv}: requer {sp} SP (voce tem {p.sp})")
        elif p.money < money:
            self.system_msg(p, f"{sk['name']} nivel {lv}: requer {money} moedas")
        else:
            p.sp -= sp
            p.money -= money
            p.skills[sid] = lv
            p.s.send_game(self.cmd(S2C.SKILL_SP_COST, LE().i32(sp).bytes()))
            self.send_money(p)
            p.s.send_game(self.cmd(S2C.LEARN_SKILL, LE().i32(sid).i32(lv).bytes()))
            self.save(p)
            log.info('%s learns %s (%d) level %d for %d SP, %d money', p.name, sk['name'], sid, lv, sp, money)
        return True                     # the skill window stays open either way

    def service_25(self, p, n, data):
        """Mail: the client tunnels GNET mail protocols through NPC service 25 as
        {int protocol id; marshalled protocol (big-endian)}."""
        if len(data) < 4:
            return False
        pid = struct.unpack_from('<i', data)[0]
        if pid == 4202:                 # GetMailList {int roleid; uint localsid}
            roleid, localsid = struct.unpack_from('>iI', data, 4)
            # GetMailList_Re {int retcode; int roleid; uint localsid; vector<GMailHeader>} -> opens the mailbox
            body = Writer().int(0).int(roleid).uint(localsid).cu(0).bytes()
            p.s.send_proto(P.encode(4203, body))
            log.info('%s opens mailbox (empty)', p.name)
            return True
        log.info('%s: mail protocol %d not implemented (%s)', p.name, pid, data[4:].hex())
        self.system_msg(p, 'correio: envio/leitura de cartas ainda nao implementado')
        return False

    def service_15(self, p, n, data):   # open storage (banker)
        # The first TRASH_OPEN of a session is consumed by the client, which then asks for the
        # storage contents with C2S 0x37 {u8 1}; c2s_37 answers with the data and a second
        # TRASH_OPEN, which opens Win_Storage.
        self.send_trash(p)
        log.info('%s opens storage (%d items, %d money)', p.name, len(p.trash.dump()), p.trash_money)

    def send_trash(self, p):
        self.send_inventory(p, INV_TRASH, p.trash)
        p.s.send_game(self.cmd(S2C.TRASH_MONEY, LE().u32(p.trash_money).bytes()))
        p.s.send_game(self.cmd(S2C.TRASH_PW_STATE, LE().u8(0).bytes()))
        p.s.send_game(self.cmd(S2C.TRASH_OPEN, LE().u16(TRASH_SIZE).bytes()))
        p.trash_open = True

    def c2s_2a(self, p, body):          # cancel action; also sent when Win_Storage is closed
        self.gather_stop(p)
        self.stop_attack(p, 'cancel')
        if getattr(p, 'trash_open', False):
            # TRASH_CLOSE ends the client's "using storage" state (host+0x93c), which otherwise
            # keeps blocking NPC conversations.
            p.trash_open = False
            p.s.send_game(self.cmd(S2C.TRASH_CLOSE))
            self.save(p)

    def c2s_37(self, p, body):          # get storage data (u8 detail) - client's answer to the first TRASH_OPEN
        self.send_trash(p)

    def c2s_3d(self, p, body):          # storage money: u32 deposit (pack -> storage); u32 withdraw
        dep, wd = struct.unpack_from('<II', body)
        dep = min(dep, p.money)
        wd = min(wd, p.trash_money + dep)
        delta = dep - wd                # moved into storage
        if not delta:
            return
        p.money -= delta
        p.trash_money += delta
        p.s.send_game(self.cmd(S2C.TRASH_EXG_MONEY, LE().i32(-delta).i32(delta).bytes()))
        log.info('%s storage money %+d (pack %d, storage %d)', p.name, delta, p.money, p.trash_money)

    # ----- pack / storage item moves -----
    @staticmethod
    def _move(src_inv, si, dst_inv, di, count, gd):
        """Move count items src[si] -> dst[di] (merge if same item, else only into an empty slot)."""
        s = src_inv.slots[si]
        if not s or count <= 0:
            return 0
        d = dst_inv.slots[di]
        pile = gd.items[s[0]].pile if s[0] in gd.items else 1
        if d is None:
            n = min(count, s[1])
            dst_inv.slots[di] = [s[0], n] + list(s[2:3])   # equipment keeps its attributes
        elif d[0] == s[0]:
            n = min(count, s[1], pile - d[1])
            d[1] += n
        else:
            return 0
        s[1] -= n
        if s[1] <= 0:
            src_inv.slots[si] = None
        return n

    def c2s_0c(self, p, body):          # exchange pack items: u8 a; u8 b
        a, b = body[0], body[1]
        if a < PACK_SIZE and b < PACK_SIZE:
            p.pack.swap(a, b)
            p.s.send_game(self.cmd(S2C.EXCHANGE_PACK_ITEM, LE().u8(a).u8(b).bytes()))

    def c2s_0d(self, p, body):          # move/split pack item: u8 src; u8 dst; u16 count
        src, dst, cnt = struct.unpack_from('<BBH', body)
        if src < PACK_SIZE and dst < PACK_SIZE:
            n = self._move(p.pack, src, p.pack, dst, cnt, self.gd)
            if n:
                p.s.send_game(self.cmd(S2C.MOVE_PACK_ITEM, LE().u8(src).u8(dst).u16(n).bytes()))

    # The client locks the items it moves until the server answers; on a refused move the
    # inventories are re-sent so nothing stays greyed out.
    def _resync(self, p):
        self.send_inventory(p, INV_PACK, p.pack)
        self.send_inventory(p, INV_TRASH, p.trash)

    def _unfreeze(self, p, *slots):
        for where, idx in slots:
            p.s.send_game(self.cmd(S2C.UNFREEZE_ITEM, LE().u8(where).u16(idx).bytes()))

    def c2s_38(self, p, body):          # exchange two storage slots: u8 a; u8 b
        a, b = body[0], body[1]
        if a < TRASH_SIZE and b < TRASH_SIZE:
            p.trash.swap(a, b)
            p.s.send_game(self.cmd(S2C.TRASH_EXCHANGE, LE().u8(a).u8(b).bytes()))
            self._unfreeze(p, (INV_TRASH, a), (INV_TRASH, b))

    def c2s_39(self, p, body):          # move/split inside storage: u8 src; u8 dst; u16 count
        a, b, cnt = struct.unpack_from('<BBH', body)
        n = self._move(p.trash, a, p.trash, b, cnt, self.gd) if a < TRASH_SIZE and b < TRASH_SIZE and a != b else 0
        if n:
            p.s.send_game(self.cmd(S2C.TRASH_MOVE, LE().u8(a).u8(b).u32(n).bytes()))
            self._unfreeze(p, (INV_TRASH, a), (INV_TRASH, b))
        else:
            self._resync(p)

    def c2s_3a(self, p, body):          # swap storage <-> pack: u8 trash; u8 pack
        t, k = body[0], body[1]
        if t < TRASH_SIZE and k < PACK_SIZE:
            p.trash.slots[t], p.pack.slots[k] = p.pack.slots[k], p.trash.slots[t]
            p.s.send_game(self.cmd(S2C.TRASH_EXG_PACK, LE().u8(t).u8(k).bytes()))
            self._unfreeze(p, (INV_TRASH, t), (INV_PACK, k))
            log.info('%s storage[%d] <-> pack[%d]', p.name, t, k)

    def c2s_3b(self, p, body):          # storage -> pack: u8 trash; u8 pack; u16 count
        t, k, cnt = struct.unpack_from('<BBH', body)
        n = self._move(p.trash, t, p.pack, k, cnt, self.gd) if t < TRASH_SIZE and k < PACK_SIZE else 0
        if n:
            p.s.send_game(self.cmd(S2C.TRASH_TO_PACK, LE().u8(t).u8(k).u32(n).bytes()))
            self._unfreeze(p, (INV_TRASH, t), (INV_PACK, k))
            log.info('%s storage[%d] -> pack[%d] x%d', p.name, t, k, n)
        else:
            self._resync(p)

    def c2s_3c(self, p, body):          # pack -> storage: u8 pack; u8 trash; u16 count
        k, t, cnt = struct.unpack_from('<BBH', body)
        n = self._move(p.pack, k, p.trash, t, cnt, self.gd) if t < TRASH_SIZE and k < PACK_SIZE else 0
        if n:
            p.s.send_game(self.cmd(S2C.PACK_TO_TRASH, LE().u8(k).u8(t).u32(n).bytes()))
            self._unfreeze(p, (INV_TRASH, t), (INV_PACK, k))
            log.info('%s pack[%d] -> storage[%d] x%d', p.name, k, t, n)
        else:
            self._resync(p)

    def service_22(self, p, n, data):   # sent by the client right after greeting (dialog opened)
        pass

    def c2s_01(self, p, body):          # logout: int type (0 = quit the game, 1 = back to character selection)
        kind = struct.unpack_from('<i', body)[0] if len(body) >= 4 else 0
        log.info('%s logout (type %d)', p.name, kind)
        # the game server answers with GNET PlayerLogout {result = type, roleid, provider link, localsid}
        # after saving; the client then quits or returns to the role list
        s = p.s
        self.leave(p)
        s.player = None
        s.send_proto(P.playerlogout(kind, p.roleid, 0, s.localsid))

    def c2s_4b(self, p, body):
        pass

    # ---------- combat ----------
    def player_hit(self, p, n, now, extra=0):
        """[1.2.6: GeneratePhysicDamage -> AttackJudgement (hit chance, defense) -> gnpc_imp::AdjustDamage
        (level punishment) -> DoDamage (>= 1)]; extra = flat skill damage added to the weapon roll."""
        p.combat_until = now + R.COMBAT_STATE_SECONDS
        raw = random.randint(p.dmg_low, p.dmg_high) + extra
        dmg = R.physical_hit(raw, p.attack_rate, p.level, n.templ.armor, n.templ.defense)
        if dmg is not None:
            dmg = max(1, int(dmg * R.attack_punish(p.level, n.templ.level)))
        shown = dmg or 0                                # 0 = miss
        n.hp -= shown
        log.info('%s hits %s for %s (%d/%d)', p.name, n.name, dmg if dmg is not None else 'miss', max(0, n.hp), n.max_hp)
        p.s.send_game(self.cmd(S2C.SELF_ATTACKRESULT, LE().u32(n.nid).i32(shown).u8(0)
                               .u8(min(255, p.stats['attack_speed'])).bytes()))
        self.broadcast_npc(n, self.npc_hp(n))
        if n.target is None:
            self.npc_aggro(n, p, now)
            n.next_attack = now + 1.0
        n.aggro_until = now + n.templ.aggro_time          # being hit refreshes the aggro timer
        if n.hp <= 0:
            self.npc_die(n, p, now)

    def player_magic_hit(self, p, n, now, use):
        """Magic skill damage: (magic attack roll + skill damage) reduced by the monster's resistance of the
        skill's element [1.2.6: AttackJudgement magic part].  Skills whose element is not in their tooltip
        use the monster's weakest resistance (the tooltip is the only element source in 0.7.2)."""
        p.combat_until = now + R.COMBAT_STATE_SECONDS
        st = p.stats
        raw = random.randint(st['magic_low'], max(st['magic_low'], st['magic_high'])) + int(use['damage'])
        md = n.templ.magic_defences
        res = md[use['element']] if 0 <= use.get('element', -1) < 5 else min(md)
        dmg = max(1, int(R.magic_hit(raw, p.level, res) * R.attack_punish(p.level, n.templ.level)))
        n.hp -= dmg
        log.info('%s magic-hits %s for %d (%d/%d)', p.name, n.name, dmg, max(0, n.hp), n.max_hp)
        p.s.send_game(self.cmd(S2C.SELF_ATTACKRESULT, LE().u32(n.nid).i32(dmg).u8(0)
                               .u8(min(255, st['attack_speed'])).bytes()))
        self.broadcast_npc(n, self.npc_hp(n))
        if n.target is None:
            self.npc_aggro(n, p, now)
        n.aggro_until = now + n.templ.aggro_time
        if n.hp <= 0:
            self.npc_die(n, p, now)

    def npc_aggro(self, n, p, now, help_call=True):
        n.target = p
        n.returning = False
        n.aggro_until = now + n.templ.aggro_time
        n.next_attack = max(n.next_attack, now + 0.8)
        if help_call and n.templ.ask_help:
            # monster_faction_ask_help: nearby idle monsters of those factions join the fight
            for h in self._near(n.pos, 30.0):
                if (h is not n and h.kind == 'monster' and h.alive and h.target is None and h.templ
                        and h.templ.monster_faction & n.templ.ask_help
                        and dist2d(h.pos, n.pos) <= max(10.0, h.templ.sight_range * 2)):
                    self.npc_aggro(h, p, now, help_call=False)

    def npc_die(self, n, killer, now):
        n.alive = False
        n.hp = 0
        n.target = None
        n.respawn_at = now + n.respawn                 # npcgen group respawn time (1.2.6 npcgen.data)
        self.dead[n.nid] = n
        self.broadcast_npc(n, self.cmd(S2C.NPC_DIED, LE().u32(n.nid).u32(killer.roleid).bytes()))
        killer.attacking = False
        killer.s.send_game(self.cmd(S2C.SELF_STOPATTACK, LE().u32(0).bytes()))
        # [1.2.6: gplayer_imp::ReceiveExp] exp/sp scaled by the level-difference table
        exp, sp = R.kill_rewards(max(0, n.templ.exp), max(0, n.templ.sp), killer.level, n.templ.level)
        self.gain_exp(killer, exp, sp)
        self.quests.on_kill(killer, n.tid)
        log.info('%s killed %s (+%d exp)', killer.name, n.name, exp)
        self.loot(killer, n)

        async def remove_corpse(nid=n.nid):
            await asyncio.sleep(4)
            for p in list(self.players.values()):
                if nid in p.visible:
                    p.visible.discard(nid)
                    p.s.send_game(self.cmd(S2C.OBJECT_LEAVE_SLICE, LE().u32(nid).bytes()))
        asyncio.get_running_loop().create_task(remove_corpse())

    def exp_to_next(self, level):
        """Experience from `level` to level+1: the 0.7.2 table (elements.data PLAYER_LEVELEXP_CONFIG id 202,
        same values as 1.2.6); the 1.2.6 one (rules126.lvlup_exp) only if the table is missing."""
        t = self.gd.level_exp
        return t[level - 1] if 1 <= level <= len(t) and t[level - 1] > 0 else R.lvlup_exp(level)

    @property
    def max_level(self):
        return len(self.gd.level_exp) or 150

    def gain_exp(self, p, exp, sp):
        """[1.2.6: gplayer_imp::ReceiveExp / IncExp]"""
        p.exp += exp
        p.sp += sp
        p.s.send_game(self.cmd(S2C.RECEIVE_EXP, LE().u16(min(exp, 65535)).u16(min(sp, 65535)).bytes()))
        leveled = False
        while p.level < self.max_level and p.exp >= self.exp_to_next(p.level):
            p.exp -= self.exp_to_next(p.level)
            p.level += 1
            leveled = True
        if leveled:
            p.recalc()
            p.hp, p.mp = p.max_hp, p.max_mp         # [1.2.6: gplayer_imp::LevelUp]
            self.send_ext_props(p)
            log.info('%s reached level %d', p.name, p.level)
        self.send_self_info_00(p)

    def npc_hit(self, n, p, now):
        # [1.2.6: monster damage_min..max -> AttackJudgement against the player's armor/defense -> DoDamage]
        p.combat_until = now + R.COMBAT_STATE_SECONDS
        dmg = R.physical_hit(random.randint(max(0, n.templ.dmg_low), max(0, n.templ.dmg_high)),
                             n.templ.attack, n.templ.level, p.armor, p.defense)
        dmg = min(dmg or 0, p.hp)
        p.hp -= dmg
        log.info('%s hits %s for %d (%d/%d)', n.name, p.name, dmg, p.hp, p.max_hp)
        p.last_hit_taken = now
        if p.gather and not self.gd.mines[p.gather['tid']]['uninterruptable']:
            self.gather_stop(p)                 # [1.2.6: gather_interrupt_filter::TranslateRecvAttack]
        n.dir = dir_byte(n.pos, p.pos)
        p.s.send_game(self.cmd(S2C.BE_ATTACKED, LE().u32(n.nid).i32(dmg).u8(0x7f).u8(0).u8(20).bytes()))
        self.send_self_info_00(p)
        if p.hp <= 0:
            self.player_die(p, n)

    def player_die(self, p, killer):
        self.gather_stop(p)
        self.land(p)
        p.sit_since = 0
        p.dead = True
        p.hp = 0
        p.attacking = False
        if p.underwater:
            p.underwater = False
            p.s.send_game(self.cmd(S2C.STOP_BREATH))
        for m in self.npcs.values():
            if m.target is p:
                m.target = None
        p.s.send_game(self.cmd(S2C.HOST_DIED, LE().u32(killer.nid if killer else 0)
                               .f32(p.pos[0]).f32(p.pos[1]).f32(p.pos[2]).bytes()))
        log.info('%s was killed by %s', p.name, killer.name if killer else '?')

    def revive(self, p, in_place):
        if not p.dead:
            return
        p.dead = False
        # [1.2.6: gplayer_imp::Resurrect] back with 10% HP/MP; resurrecting in town costs
        # exp_lost[sec_level] of the level's experience (ResurrectInTown / GetResurrectExpReduce)
        p.hp = max(1, int(p.max_hp * R.RESURRECT_HP_MP + 0.5))
        p.mp = int(p.max_mp * R.RESURRECT_HP_MP + 0.5)
        if not in_place:
            lost = R.death_exp_loss(p.level, lvlup=self.exp_to_next(p.level))
            p.exp = max(0, p.exp - lost)
            log.info('%s loses %d exp', p.name, lost)
        if in_place:
            pos = list(p.pos)
        else:
            pos = self.town_point(p.pos)
        p.s.send_game(self.cmd(S2C.PLAYER_REVIVAL, LE().u32(p.roleid).u16(1 if in_place else 0)
                               .f32(pos[0]).f32(pos[1]).f32(pos[2]).bytes()))
        if not in_place:
            self.teleport(p, pos, p.worldtag)
        self.send_self_info_00(p)
        log.info('%s revived %s', p.name, 'in place' if in_place else 'in town %s' % self.nearest_town(pos)['name'])

    def town_point(self, pos):
        """City revive point of the district the player is in (0.7.2 maps/world/precinct.clt), as the 1.2.6
        server does for ResurrectInTown / town scrolls (city_region revive positions).  The teleport targets
        are not used: some of them (e.g. 剑仙城) lie inside the 0.7.2 city models."""
        return list(self.precincts.revive_point(pos[0], pos[2]))

    def nearest_town(self, pos):
        return min(self.targets.values(), key=lambda t: math.hypot(t['x'] - pos[0], t['z'] - pos[2]))

    def teleport(self, p, pos, tag=1):
        p.pos = list(pos)
        p.worldtag = tag
        for nid in list(p.visible):
            p.s.send_game(self.cmd(S2C.OBJECT_LEAVE_SLICE, LE().u32(nid).bytes()))
        p.visible.clear()
        for mid in list(p.visible_matters):
            p.s.send_game(self.cmd(S2C.MATTER_DISAPPEAR, LE().u32(mid).bytes()))
        p.visible_matters.clear()
        p.s.send_game(self.cmd(S2C.NOTIFY_POS, LE().f32(pos[0]).f32(pos[1]).f32(pos[2]).i32(tag).bytes()))
        self.update_view(p)
        self.check_water(p)

    def c2s_04(self, p, body):          # revive dialog "回到附近城市": back to the nearest town
        self.revive(p, False)

    def c2s_05(self, p, body):          # revive dialog "使用复活卷轴": consume a revive scroll, revive in place
        if not p.dead:
            return
        for i, s in enumerate(p.pack.slots):
            if s and s[0] in self.gd.items and self.gd.items[s[0]].list == 26:
                tid = s[0]
                p.pack.remove(i, 1)
                p.s.send_game(self.cmd(S2C.REMOVE_ITEM, LE().u8(INV_PACK).u8(i).u16(1).i32(tid).u8(0).bytes()))
                return self.revive(p, True)
        self.system_msg(p, 'sem pergaminho de ressurreicao')

    def c2s_57(self, p, body):          # accept revive from another player
        self.revive(p, True)

    # ---------- main loop ----------
    async def _run(self):
        last_regen = last_save = time.time()
        while True:
            await asyncio.sleep(TICK)
            now = time.time()
            try:
                self._tick(now)
                if now - last_regen >= 1:       # [1.2.6: player heartbeat, once per second]
                    last_regen = now
                    self._regen(now)
                if now - last_save >= 30:
                    last_save = now
                    for p in list(self.players.values()):
                        self.save(p)
            except Exception:
                log.exception('tick error')

    def _admin(self):
        """Commands dropped in data/admin.txt (one per line: "<character name> !<gm command>"), run as if the
        character had typed them; lets the operator help a stuck player without a restart."""
        path = os.path.join(self.server.data_dir, 'admin.txt')
        if not os.path.exists(path):
            return
        try:
            lines = open(path, encoding='utf-8').read().splitlines()
            os.remove(path)
        except OSError:
            return
        for line in lines:
            name, _, cmd = line.strip().partition(' ')
            p = next((q for q in self.players.values() if q.name == name), None)
            if p and cmd.startswith('!'):
                log.info('admin: %s %s', name, cmd)
                self.gm_command(p, cmd)

    def _regen(self, now):
        self._admin()
        for mid in [mid for mid, m in self.matters.items() if m['expire'] and now >= m['expire']]:
            self.remove_matter(mid)
        while self.mine_respawns and self.mine_respawns[0][0] <= now:
            self.spawn_mine(heapq.heappop(self.mine_respawns)[1])
        for p in self.players.values():
            # [1.2.6: breath_ctrl::OnHeartbeat] -2 breath per second under water; when empty 15 damage
            # per second (BeHurt 15); full again on the surface
            if p.underwater and not p.dead:
                if p.breath > 0:
                    p.breath = max(0, p.breath - 2)
                else:
                    p.hp = max(0, p.hp - 15)
                    self.send_self_info_00(p)
                    if p.hp <= 0:
                        self.player_die(p, None)
                p.s.send_game(self.cmd(S2C.BREATH, LE().i32(p.breath).i32(p.max_breath).bytes()))
            elif p.breath < p.max_breath:
                p.breath = p.max_breath
            # [1.2.6: gplayer_imp::OnHeartbeat -> GenHPandMP] x4 outside the 15 s combat state
            if p.flying:
                self.fly_tick(p)
            if not p.dead and (p.hp < p.max_hp or p.mp < p.max_mp):
                fight = now < p.combat_until
                hp, mp = p.hp, p.mp
                # [1.2.6: sit_down_filter] after 1 s sitting: hp/mp gen +100%
                k = 2 if p.sit_since and now - p.sit_since >= 1 else 1
                p.hp, p.hp_acc = R.regen_tick(p.hp, p.hp_acc, p.stats['hp_gen'] * k, p.max_hp, fight)
                p.mp, p.mp_acc = R.regen_tick(p.mp, p.mp_acc, p.stats['mp_gen'] * k, p.max_mp, fight)
                if (hp, mp) != (p.hp, p.mp):
                    self.send_self_info_00(p)

    def _tick(self, now):
        # skills being cast, gathering
        for p in list(self.players.values()):
            if p.cast:
                self.cast_step(p, now)
            if p.gather and now >= p.gather['end']:
                self.gather_done(p)
        # players attacking
        for p in list(self.players.values()):
            if not p.attacking or p.dead:
                continue
            n = self.npcs.get(p.target)
            if not n or not n.alive or n.kind != 'monster':
                p.attacking = False
                continue
            if now >= p.next_attack and dist2d(p.pos, n.pos) <= 6.0:
                p.next_attack = now + p.attack_interval     # [1.2.6: attack_speed ticks of 50 ms]
                self.player_hit(p, n, now)
        # respawns
        for nid, n in list(self.dead.items()):
            if now >= n.respawn_at:
                del self.dead[nid]
                n.alive, n.hp, n.target = True, n.max_hp, None
                if n.pos != n.home:
                    old = self._cell(n.pos)
                    if n in self.grid.get(old, []):
                        self.grid[old].remove(n)
                    n.pos = list(n.home)
                    self.grid.setdefault(self._cell(n.pos), []).append(n)
                for p in self.players.values():
                    if dist2d(p.pos, n.pos) <= VIEW:
                        self.update_view(p)
        # monsters near players: fight / wander
        active = set()
        for p in self.players.values():
            active |= p.visible
        for nid in active:
            n = self.npcs.get(nid)
            if n is None or n.kind != 'monster' or not n.alive:
                continue
            # 1.2.6 rules (aggro_policy / ai_policy of its gs): an aggressive monster without a target
            # notices players inside its sight range; it forgets the target when aggro_time passes
            # without being hit, ignores it beyond aggro_range and goes home past 100 m from its spawn.
            if n.target is None and n.aggressive and not getattr(n, 'returning', False):
                for q in self.players.values():
                    if not q.dead and nid in q.visible and dist2d(q.pos, n.pos) <= n.templ.sight_range + 1.0:
                        self.npc_aggro(n, q, now)
                        break
            p = n.target
            if p is not None and p.dead:
                n.target = p = None
            if p is not None:
                if (p.roleid not in self.players or now >= n.aggro_until
                        or dist2d(n.pos, p.pos) > n.templ.aggro_range or dist2d(n.pos, n.home) > RETURN_HOME_RANGE):
                    n.target = None              # give up: go home and heal
                    n.returning = True
                    n.hp = n.max_hp
                    self.broadcast_npc(n, self.npc_hp(n))
                    continue
                d = dist2d(n.pos, p.pos)
                reach = max(2.0, n.templ.attack_range) + 1.0
                if d > reach and now >= n.busy_until:
                    self.npc_step(n, p.pos, n.templ.run_speed or 4.0, True, stop_short=reach - 0.5)
                elif d <= reach + 0.5 and now >= n.next_attack and now >= n.busy_until:
                    n.next_attack = now + n.templ.attack_interval
                    self.npc_hit(n, p, now)
            elif getattr(n, 'returning', False):
                if now >= n.busy_until and not self.npc_step(n, n.home, n.templ.run_speed or 4.0, True):
                    n.returning = False
            elif now >= n.next_wander and now >= n.busy_until:
                # [1.2.6: ai_rest_task (16 heartbeats) -> session_npc_cruise around home, range 10 m;
                #  ai_npcobject::GetPatrolPos = home + Rand(-r, r) on x and z]
                n.next_wander = now + R.RAMBLE_PERIOD
                r = R.RAMBLE_RANGE
                self.npc_move(n, [n.home[0] + random.uniform(-r, r), n.home[1], n.home[2] + random.uniform(-r, r)],
                              n.templ.walk_speed or 1.0)

    # ---------- chat ----------
    def system_msg(self, p, text):
        # channel 9 = system message (the client drops other channels without a known sender)
        # The client's (GBK) font has no Latin accents: strip them (ç -> c, ã -> a); CJK passes.
        text = ''.join(c for c in unicodedata.normalize('NFKD', text) if not unicodedata.combining(c))
        pkt = P.encode(P.CHATMESSAGE, Writer().byte(9).int(0).octets(('[Servidor] ' + text).encode('utf-16-le')).bytes())
        p.s.send_proto(pkt)

    def gm_command(self, p, text):
        a = text[1:].split()
        if not a:
            return
        c = a[0].lower()
        try:
            if c in ('ir', 'go', 'tp'):
                if len(a) == 2:
                    t = self.targets.get(int(a[1]))
                    if not t:
                        return self.system_msg(p, 'local desconhecido; use !locais')
                    self.teleport(p, [t['x'], t['y'], t['z']], 1)
                elif len(a) == 4:            # !ir x y z (exact height)
                    self.teleport(p, [float(a[1]), float(a[2]), float(a[3])], 1)
                else:
                    x, z = float(a[1]), float(a[2])
                    y = (self.terrain.height(x, z) or p.pos[1]) + 0.5
                    w = self.water_height(x, z)
                    if w is not None and w - 1.2 > y:
                        y = w - 1.2              # water: arrive floating at the surface
                    self.teleport(p, [x, y, z], 1)
            elif c == 'npc':
                q = ' '.join(a[1:]).lower()
                cands = [n for n in self.npcs.values() if n.kind == 'npc' and (q in n.name.lower() or q in n.name_cn.lower())]
                if not cands:
                    return self.system_msg(p, 'nenhum NPC com esse nome')
                n = min(cands, key=lambda n: dist2d(n.home, p.pos))
                ang = math.radians(n.dir * 1.40625)
                self.teleport(p, [n.home[0] + 2.5 * math.cos(ang), n.home[1] + 0.3, n.home[2] + 2.5 * math.sin(ang)], 1)
                self.system_msg(p, n.name)
            elif c == 'trace':
                self.trace = not self.trace
                self.system_msg(p, 'trace %s' % ('on' if self.trace else 'off'))
            elif c in ('armazem', 'banco'):
                self.service_15(p, None, b'')
            elif c == 'locais':
                self.system_msg(p, ' '.join(f"{t['id']}={t['name']}" for t in self.targets.values()))
            elif c in ('nivel', 'level'):
                p.level = max(1, min(self.max_level, int(a[1]))); p.exp = 0; p.recalc()
                p.hp, p.mp = p.max_hp, p.max_mp
                self.send_ext_props(p); self.send_self_info_00(p)
            elif c == 'sp':
                p.sp = max(0, int(a[1]))
                self.send_self_info_00(p)
                self.system_msg(p, f'SP = {p.sp}')
            elif c in ('dinheiro', 'money'):
                p.money = int(a[1])
                p.s.send_game(self.cmd(S2C.MONEY, LE().u32(p.money).u32(2000000000).bytes()))
            elif c == 'item':
                drop = a[-1].lower() in ('drop', 'd')          # !item <id> [qtd] drop: as a monster drop
                nums = [x for x in a[1:] if x.lstrip('-').isdigit()]
                tid = int(nums[0]); cnt = int(nums[1]) if len(nums) > 1 else 1
                if tid not in self.gd.items:
                    return self.system_msg(p, 'item desconhecido')
                self.give_item(p, tid, cnt, dropped=drop)
            elif c in ('cura', 'heal'):
                p.hp, p.mp = p.max_hp, p.max_mp; self.send_self_info_00(p)
            elif c in ('pos', 'onde'):
                self.system_msg(p, 'x=%.1f y=%.1f z=%.1f' % tuple(p.pos))
            else:
                self.system_msg(p, 'comandos: !ir <id>|<x z>, !npc <nome>, !armazem, !locais, !nivel N, !sp N, !dinheiro N, !item id [qtd], !cura, !pos')
        except (ValueError, IndexError):
            self.system_msg(p, 'parametros invalidos')

    def public_chat(self, p, channel, msg):
        text = from_utf16(msg)
        log.info('chat[%d] %s: %s', channel, p.name, text)
        if text.startswith('!'):
            return self.gm_command(p, text.strip())
        pkt = P.encode(P.CHATMESSAGE, Writer().byte(channel).int(p.roleid).octets(msg).bytes())
        for o in list(self.players.values()):
            if o is not p:              # the sender's client already shows its own line
                o.s.send_proto(pkt)
