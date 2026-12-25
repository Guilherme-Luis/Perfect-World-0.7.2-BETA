"""Reader for the 0.7.2 client's data/tasks.data (quest templates, file version 41).

The file is a dump of the client's ATaskTempl objects.  Layout recovered from the 0.7.2 loader
(ATaskTemplMan::LoadTasksFromPack 0x5c5e80 -> ATaskTempl::Load 0x5c5670 -> fixed data 0x5c3ef0) and checked
against every quest in the file; field names come from the 1.2.6 libtask.so DWARF info (ATaskTemplFixedData),
which has the same fields plus a few later ones (AbsTime/tmType/AvailFrequency, MonsCtrl/TrigCtrl,
CanSeekOut/ShowDirection/Marriage, RepuMax, GM, DynTaskType/SpecialAward) that 0.7.2 does not have.

  header : u32 magic 0x93858361, u32 version (41), u32 count, u32 offsets[count] (top-level quests)
  quest  : fixed data (499 bytes) + variable parts, description strings, 5 talk procs, u32 sub-quest count,
           sub-quests (same layout, recursive)
"""
import struct
from dataclasses import dataclass, field

MAGIC, VERSION = 0x93858361, 41
FIXED_SIZE = 499

# (offset, name, format) of the fixed block, 0.7.2 layout
FIXED = [
    (0, 'id', 'I'), (64, 'has_sign', 'B'), (69, 'type', 'I'), (73, 'time_limit', 'I'), (77, 'timetable', 'I'),
    (89, 'choose_one', 'B'), (90, 'rand_one', 'B'), (91, 'exe_child_in_order', 'B'), (92, 'parent_also_fail', 'B'),
    (93, 'parent_also_succ', 'B'), (94, 'can_give_up', 'B'), (95, 'can_redo', 'B'),
    (96, 'can_redo_after_failure', 'B'), (97, 'clear_as_give_up', 'B'), (98, 'need_record', 'B'),
    (99, 'fail_as_player_die', 'B'), (100, 'max_receiver', 'I'), (104, 'delv_in_zone', 'B'), (105, 'delv_world', 'I'),
    (109, 'delv_min', '3f'), (121, 'delv_max', '3f'), (133, 'trans_to', 'B'), (134, 'trans_world', 'I'),
    (138, 'trans_pt', '3f'), (150, 'auto_deliver', 'B'), (151, 'death_trig', 'B'), (152, 'clear_acquired', 'B'),
    (153, 'suitable_level', 'I'), (157, 'show_prompt', 'B'), (158, 'key_task', 'B'), (159, 'delv_npc', 'I'),
    (163, 'award_npc', 'I'), (167, 'skill_task', 'B'), (168, 'lev_min', 'I'), (172, 'lev_max', 'I'),
    (176, 'show_by_lev', 'B'), (177, 'prem_items_n', 'I'), (185, 'show_by_items', 'B'), (186, 'given_items_n', 'I'),
    (190, 'given_cmn_n', 'I'), (194, 'given_tsk_n', 'I'), (202, 'deposit', 'I'), (206, 'show_by_deposit', 'B'),
    (207, 'reputation', 'i'), (211, 'show_by_repu', 'B'), (212, 'prem_task_n', 'I'), (216, 'prem_tasks', '5I'),
    (236, 'show_by_pre_task', 'B'), (237, 'period', 'I'), (241, 'show_by_period', 'B'), (242, 'faction', 'I'),
    (246, 'show_by_faction', 'B'), (247, 'gender', 'I'), (251, 'show_by_gender', 'B'), (252, 'occupations_n', 'I'),
    (256, 'occupations', '8I'), (288, 'show_by_occup', 'B'), (289, 'spouse', 'B'), (290, 'show_by_spouse', 'B'),
    (291, 'cotask', 'I'), (295, 'cotask_cond', 'I'), (299, 'mutex_n', 'I'), (303, 'mutex_tasks', '5I'),
    (323, 'skill_lev', '4i'), (339, 'teamwork', 'B'), (340, 'rcv_by_team', 'B'), (341, 'shared_task', 'B'),
    (342, 'shared_achieved', 'B'), (343, 'check_teammate', 'B'), (344, 'teammate_dist', 'f'), (348, 'all_fail', 'B'),
    (349, 'cap_fail', 'B'), (350, 'cap_succ', 'B'), (351, 'succ_dist', 'f'), (355, 'dism_as_self_fail', 'B'),
    (356, 'rcv_chck_mem', 'B'), (357, 'rcv_mem_dist', 'f'), (361, 'cnt_by_mem_pos', 'B'), (362, 'cnt_mem_dist', 'f'),
    (366, 'team_mems_n', 'I'), (374, 'show_by_team', 'B'), (375, 'method', 'I'), (379, 'finish_type', 'I'),
    (383, 'monster_wanted_n', 'I'), (391, 'items_wanted_n', 'I'), (399, 'gold_wanted', 'I'),
    (403, 'npc_to_protect', 'I'), (407, 'protect_time', 'I'), (411, 'npc_moving', 'I'), (415, 'npc_dest_site', 'I'),
    (419, 'reach_min', '3f'), (431, 'reach_max', '3f'), (443, 'reach_site_id', 'I'), (447, 'wait_time', 'I'),
    (451, 'award_type_s', 'I'), (455, 'award_type_f', 'I'),
    (483, 'parent', 'I'), (487, 'prev_sibling', 'I'), (491, 'next_sibling', 'I'), (495, 'first_child', 'I'),
]
# ATaskTempl method (enumMethod) and finish type values, from the 1.2.6 libtask
METHOD_NONE, METHOD_KILL_MONSTER, METHOD_COLLECT_ITEMS, METHOD_TALK_TO_NPC, METHOD_REACH_SITE, METHOD_WAIT_TIME = range(6)
AWARD_NORMAL, AWARD_RATIO_SCALE, AWARD_ITEMS_SCALE = 0, 1, 2


class _R:
    def __init__(self, d, p):
        self.d, self.p = d, p

    def take(self, n):
        b = self.d[self.p:self.p + n]
        self.p += n
        return b

    def u32(self):
        return struct.unpack('<I', self.take(4))[0]

    def wstr(self):
        n = self.u32()
        return self.take(2 * n).decode('utf-16-le', 'replace').rstrip('\0')


def _item_wanted(b):
    # ITEM_WANTED (13 bytes): u32 item, u8 common item, u32 count, f32 probability
    tid, common, num, prob = struct.unpack('<IBIf', b)
    return {'item': tid, 'common': common, 'count': num, 'prob': prob}


def _monster_wanted(b):
    # MONSTER_WANTED (22 bytes): u32 monster, u32 count, u32 drop item, u32 drop count, u8 common item,
    # f32 drop probability, u8 killer level
    m, n, item, icount, common, prob, killer_lev = struct.unpack('<4IBfB', b)
    return {'monster': m, 'count': n, 'item': item, 'item_count': icount, 'common': common, 'prob': prob,
            'killer_lev': killer_lev}


def _award_data(r):
    """AWARD_DATA, 0.7.2 file layout: 60 bytes, then the candidate item groups (loader 0x5c49f0)."""
    b = r.take(60)
    v = struct.unpack_from('<9I', b, 0)
    a = {'gold': v[0], 'exp': v[1], 'new_task': v[2], 'sp': v[3], 'reputation': struct.unpack_from('<i', b, 16)[0],
         'period': v[5], 'relay_station': v[6], 'storehouse': v[7], 'fury': v[8],
         'trans_world': struct.unpack_from('<I', b, 36)[0], 'trans_pt': struct.unpack_from('<3f', b, 40),
         'cands': []}
    for _ in range(struct.unpack_from('<I', b, 52)[0]):
        rand_choose = r.take(1)[0]
        n = r.u32()
        a['cands'].append({'rand': rand_choose, 'items': [_item_wanted(r.take(13)) for _ in range(n)]})
    return a


@dataclass
class Task:
    id: int
    name: str
    f: dict
    prem_items: list = field(default_factory=list)
    given_items: list = field(default_factory=list)
    monsters: list = field(default_factory=list)
    items: list = field(default_factory=list)
    award_s: dict = None
    award_f: dict = None
    ratio_s: dict = None
    ratio_f: dict = None
    items_s: dict = None
    items_f: dict = None
    desc: str = ''
    ok_text: str = ''
    no_text: str = ''
    tribute: str = ''
    talks: list = field(default_factory=list)
    children: list = field(default_factory=list)
    parent: object = None

    def __getattr__(self, k):            # fixed fields as attributes
        f = self.__dict__.get('f')
        if f is not None and k in f:
            return f[k]
        raise AttributeError(k)


def _load(r):
    b = r.take(FIXED_SIZE)
    f = {}
    for off, name, fmt in FIXED:
        v = struct.unpack_from('<' + fmt, b, off)
        f[name] = v[0] if len(v) == 1 else v
    t = Task(f['id'], b[4:64].decode('utf-16-le', 'ignore').split('\0')[0], f)
    if f['has_sign']:
        r.take(60)                                       # signature, 30 wide chars
    r.take(40 * f['timetable'])                          # start/end task_tm (20 bytes each)
    t.prem_items = [_item_wanted(r.take(13)) for _ in range(f['prem_items_n'])]
    t.given_items = [_item_wanted(r.take(13)) for _ in range(f['given_items_n'])]
    if f['teamwork']:
        r.take(32 * f['team_mems_n'])
    t.monsters = [_monster_wanted(r.take(22)) for _ in range(f['monster_wanted_n'])]
    t.items = [_item_wanted(r.take(13)) for _ in range(f['items_wanted_n'])]
    t.award_s = _award_data(r)
    t.award_f = _award_data(r)
    for key in ('ratio_s', 'ratio_f'):                   # AWARD_RATIO_SCALE: count, f32 ratios[5], awards
        n = r.u32()
        ratios = struct.unpack('<5f', r.take(20))
        setattr(t, key, {'ratios': ratios[:n], 'awards': [_award_data(r) for _ in range(n)]})
    for key in ('items_s', 'items_f'):                   # AWARD_ITEMS_SCALE: count, item, u32 counts[5], awards
        n = r.u32()
        item = r.u32()
        counts = struct.unpack('<5I', r.take(20))
        setattr(t, key, {'item': item, 'counts': counts[:n], 'awards': [_award_data(r) for _ in range(n)]})
    t.desc, t.ok_text, t.no_text = r.wstr(), r.wstr(), r.wstr()
    t.tribute = r.wstr()
    for _ in range(5):                                   # talk procs: delivery, unqualified, delivered, exec, award
        tid = r.u32()
        text = r.take(0x80).decode('utf-16-le', 'ignore').split('\0')[0]
        wins = []
        for _w in range(r.u32()):
            wid, parent, n = r.u32(), r.u32(), r.u32()
            wtext = r.take(2 * n).decode('utf-16-le', 'ignore').rstrip('\0')
            opts = []
            for _o in range(r.u32()):
                ob = r.take(0x88)
                opts.append({'id': struct.unpack_from('<I', ob, 0)[0],
                             'text': ob[4:].decode('utf-16-le', 'ignore').split('\0')[0]})
            wins.append({'id': wid, 'parent': parent, 'text': wtext, 'options': opts})
        t.talks.append({'id': tid, 'text': text, 'windows': wins})
    for _ in range(r.u32()):
        c = _load(r)
        c.parent = t
        t.children.append(c)
    return t


def load(path):
    """-> (dict id -> Task for every quest and sub-quest, list of top-level quests)"""
    d = open(path, 'rb').read()
    magic, version, count = struct.unpack_from('<3I', d, 0)
    if magic != MAGIC or version != VERSION:
        raise ValueError('unexpected tasks.data %x v%d' % (magic, version))
    offs = struct.unpack_from('<%dI' % count, d, 12)
    tops, allt = [], {}

    def index(t):
        allt[t.id] = t
        for c in t.children:
            index(c)
    for o in offs:
        t = _load(_R(d, o))
        tops.append(t)
        index(t)
    return allt, tops
