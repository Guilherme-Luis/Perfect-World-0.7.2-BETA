"""Quest engine: the server side of the task system, on the 0.7.2 quest data (data/tasks.data).

The client runs the same task library and mirrors every change from the server's notifications, so the
server keeps its own copy of each player's lists.  Rules ported from the 1.2.6 libtask.so (with symbols):
  [1.2.6: ATaskTempl::CheckDeliverTask]   prerequisites (level, premise/mutex quests, class, gender, items, gold)
  [1.2.6: ATaskTempl::DeliverTask]        the quest entry and its sub-quests (all / first in order / random one)
  [1.2.6: ATaskTempl::CheckKillMonster]   kill counters and monster drops for quests
  [1.2.6: ATaskTempl::RecursiveAward]     completion, next sub-quest in order, parent completion
  [1.2.6: ATaskTempl::DeliverByAwardData] gold, experience, skill points, items, follow-up quest
Wire formats (0.7.2 client): S2C 0x69 TASK_DATA {u32 len, ActiveTaskList, u32 len, FinishedTaskList},
S2C 0x6a TASK_VAR_DATA {u32 len, notify}, C2S 0x31 {u32 len, notify}; notify = task_notify_base
{u8 reason, u16 task} + reason data (CECTaskInterface / ATaskTempl::OnServerNotify 0x5c0c90).
"""
import logging, random, struct, time

log = logging.getLogger('world')

# server -> client reasons [1.2.6: ATaskTempl::NotifyClient]
SVR_NEW, SVR_COMPLETE, SVR_GIVE_UP, SVR_MONSTER_KILLED, SVR_FINISHED, SVR_ERROR = 1, 2, 3, 4, 5, 6
# client -> server reasons [1.2.6: OnClientNotify]
CLT_CHECK_FINISH, CLT_GIVE_UP, CLT_REACH_SITE, CLT_AUTO_DELIVER = 1, 2, 3, 4
# active entry state bits [1.2.6: ActiveTaskEntry::SetFinished/SetSuccess/SetGiveUp]
ST_FINISHED, ST_SUCCESS, ST_GIVE_UP = 1, 2, 4
MAX_ENTRIES = 100                     # ActiveTaskList: 100 entries of 32 bytes after an 8-byte header
ACTIVE_SIZE, FINISHED_SIZE = 3208, 4096
METHOD_KILL, METHOD_COLLECT, METHOD_TALK, METHOD_REACH, METHOD_WAIT = 1, 2, 3, 4, 5
FINISH_DIRECT, FINISH_NPC = 0, 1


def depth(t):
    """Entries a quest tree can use at once (client ATaskTempl::LoadFromBinFile 0x5c5300 / 1.2.6 +0x340)."""
    sub = [depth(c) for c in t.children]
    if not sub:
        return 1
    if t.choose_one or t.rand_one or t.exe_child_in_order:
        return 1 + max(sub)
    return 1 + sum(sub)


def sub_tags(state=0, tags=()):
    """task_sub_tags as the client copies it: u8 state, u8 0, u8 count, u8 tags[count]"""
    return struct.pack('<BBB', state, 0, len(tags)) + bytes(tags)


class Quests:
    def __init__(self, world, alltasks):
        self.w = world
        self.t = alltasks                     # id -> tasks.Task

    # ---------- player state ----------
    @staticmethod
    def state(p):
        st = p.blob.setdefault('quests', {'active': [], 'finished': {}})
        return st

    def active(self, p):
        return self.state(p)['active']

    def node(self, p, tid):
        return next((n for n in self.active(p) if n['id'] == tid), None)

    def children(self, p, tid):
        return [n for n in self.active(p) if n['parent'] == tid]

    # ---------- binary lists for S2C 0x69 ----------
    def active_bytes(self, p):
        act = self.active(p)[:MAX_ENTRIES]
        index = {n['id']: i for i, n in enumerate(act)}
        top = [n for n in act if n['parent'] is None]
        used = sum(depth(self.t[n['id']]) for n in top if n['id'] in self.t)
        head = struct.pack('<BBHB3x', len(act), min(255, used), 1, len(top))   # u16 1 = valid list
        body = b''
        for i, n in enumerate(act):
            sibs = [m for m in act if m['parent'] == n['parent']]
            k = sibs.index(n)
            kids = [m for m in act if m['parent'] == n['id']]
            body += struct.pack('<HBBBBBIHII3H5x', n['id'], index.get(n['parent'], 0xff),
                                index[sibs[k - 1]['id']] if k > 0 else 0xff,
                                index[sibs[k + 1]['id']] if k + 1 < len(sibs) else 0xff,
                                index[kids[0]['id']] if kids else 0xff, n['state'], n['time'], 0, 0, 0,
                                *(n['kills'] + [0, 0, 0])[:3])
        return head + body

    def finished_bytes(self, p):
        fin = sorted((int(k), v) for k, v in self.state(p)['finished'].items())
        return struct.pack('<I', len(fin)) + b''.join(
            struct.pack('<H', tid | (0 if ok else 0x8000)) for tid, ok in fin)

    def send_data(self, p):
        a, f = self.active_bytes(p), self.finished_bytes(p)
        p.s.send_game(self.w.cmd(0x69, struct.pack('<I', len(a)) + a + struct.pack('<I', len(f)) + f))

    def notify(self, p, reason, tid, data=b''):
        b = struct.pack('<BH', reason, tid) + data
        p.s.send_game(self.w.cmd(0x6a, struct.pack('<I', len(b)) + b))

    # ---------- prerequisites [1.2.6: ATaskTempl::CheckDeliverTask] ----------
    def check_deliver(self, p, t):
        st = self.state(p)
        fin = st['finished']
        if self.node(p, t.id):
            return 'quest ja ativa'
        if str(t.id) in fin and not (t.can_redo or (t.can_redo_after_failure and not fin[str(t.id)])):
            return 'quest ja concluida'
        if t.lev_min and p.level < t.lev_min or t.lev_max and p.level > t.lev_max:
            return 'nivel inadequado (%d-%d)' % (t.lev_min, t.lev_max)
        for pre in t.prem_tasks[:t.prem_task_n]:
            if pre and not fin.get(str(pre)):
                return 'conclua antes a quest %s' % (self.t[pre].name if pre in self.t else pre)
        for mx in t.mutex_tasks[:t.mutex_n]:
            if mx and self.node(p, mx):
                return 'incompativel com outra quest ativa'
        if t.occupations_n and p.cls not in t.occupations[:t.occupations_n]:
            return 'classe nao permitida'
        if t.deposit and p.money < t.deposit:
            return 'dinheiro insuficiente'
        for it in t.prem_items:
            if self.item_count(p, it) < it['count']:
                return 'faltam itens'
        tops = [n for n in self.active(p) if n['parent'] is None]
        used = sum(depth(self.t[n['id']]) for n in tops if n['id'] in self.t)
        if used + depth(t) > MAX_ENTRIES or len(tops) >= 20:
            return 'lista de quests cheia'
        return None

    # ---------- delivery [1.2.6: ATaskTempl::DeliverTask] ----------
    def deliver(self, p, t, parent=None, tags=None, now=None):
        now = int(now or time.time())
        tags = [] if tags is None else tags
        self.active(p).append({'id': t.id, 'parent': parent, 'state': ST_SUCCESS, 'time': now, 'kills': [0, 0, 0]})
        if parent is None:
            for it in t.given_items:                     # DeliverGivenItems
                self.give(p, it['item'], it['count'], it['common'])
        if t.children:
            if t.rand_one:                               # RandOneChild, the index goes to the client in sub_tags
                k = random.randrange(len(t.children))
                tags.append(k)
                self.deliver(p, t.children[k], t.id, tags, now)
            else:
                for c in t.children:
                    self.deliver(p, c, t.id, tags, now)
                    if t.exe_child_in_order:
                        break
        return tags

    def accept(self, p, tid):
        """NPC service 7 (task out)."""
        t = self.t.get(tid)
        if not t or t.parent is not None:
            return self.w.system_msg(p, 'quest desconhecida')
        err = self.check_deliver(p, t)
        if err:
            self.notify(p, SVR_ERROR, tid, struct.pack('<I', 1))
            return self.w.system_msg(p, err)
        if t.deposit:
            p.money -= t.deposit
        now = int(time.time())
        tags = self.deliver(p, t, now=now)
        # svr_new_task: u32 cur_time, u32 cap_task, task_sub_tags
        self.notify(p, SVR_NEW, tid, struct.pack('<II', now, 0) + sub_tags(0, tags))
        self.w.save(p)
        log.info('%s accepts quest %d %s', p.name, tid, t.name)

    # ---------- items ----------
    def item_count(self, p, it):
        inv = p.pack if it['common'] else p.task_pack
        return sum(s[1] for s in inv.slots if s and s[0] == it['item'])

    def give(self, p, tid, count, common):
        if common:
            self.w.give_item(p, tid, count)
        else:
            self.w.give_task_item(p, tid, count)

    def take(self, p, tid, count, common):
        self.w.take_item(p, p.pack if common else p.task_pack, tid, count)

    # ---------- progress ----------
    def leaves(self, p):
        return [n for n in self.active(p) if not self.children(p, n['id'])]

    def on_kill(self, p, monster_tid):
        """[1.2.6: ATaskTempl::CheckKillMonster] for every active quest step that wants this monster"""
        for n in list(self.leaves(p)):
            t = self.t.get(n['id'])
            if not t or t.method != METHOD_KILL:
                continue
            for i, m in enumerate(t.monsters[:3]):
                if m['monster'] != monster_tid:
                    continue
                if m['item']:                            # kill to collect a drop
                    have = self.item_count(p, {'item': m['item'], 'common': m['common']})
                    if have < m['item_count'] and random.random() < (m['prob'] or 1.0):
                        self.give(p, m['item'], 1, m['common'])
                elif n['kills'][i] < m['count']:
                    n['kills'][i] += 1
                    # svr_monster_killed: u32 monster, u16 count
                    self.notify(p, SVR_MONSTER_KILLED, t.id, struct.pack('<IH', monster_tid, n['kills'][i]))
            if t.finish_type == FINISH_DIRECT and self.done(p, n, t):
                self.complete(p, n, True)

    def done(self, p, n, t):
        if t.method == METHOD_KILL:
            for i, m in enumerate(t.monsters[:3]):
                if m['item']:
                    if self.item_count(p, {'item': m['item'], 'common': m['common']}) < m['item_count']:
                        return False
                elif n['kills'][i] < m['count']:
                    return False
            return True
        if t.method == METHOD_COLLECT:
            return all(self.item_count(p, it) >= it['count'] for it in t.items) and \
                (not t.gold_wanted or p.money >= t.gold_wanted)
        if t.method == METHOD_WAIT:
            return time.time() - n['time'] >= t.wait_time
        return True                                      # talk to NPC / reach site: the trigger is the check

    # ---------- completion [1.2.6: ATaskTempl::RecursiveAward + DeliverByAwardData] ----------
    def award(self, p, t, a, success):
        if not a:
            return
        if a['exp'] or a['sp']:
            self.w.gain_exp(p, a['exp'], a['sp'])
        if a['gold']:
            self.w.give_money(p, a['gold'])
        for c in a['cands']:
            items = c['items']
            if c['rand'] and items:
                k = random.choices(range(len(items)), [max(0.0, it['prob']) or 1.0 for it in items])[0]
                items = [items[k]]
            for it in items:
                self.give(p, it['item'], it['count'], it['common'])
        if a['new_task'] and a['new_task'] in self.t:
            nt = self.t[a['new_task']]
            if not self.check_deliver(p, nt):
                now = int(time.time())
                tags = self.deliver(p, nt, now=now)
                self.notify(p, SVR_NEW, nt.id, struct.pack('<II', now, 0) + sub_tags(0, tags))

    def remove(self, p, tid):
        for c in self.children(p, tid):
            self.remove(p, c['id'])
        st = self.state(p)
        st['active'] = [n for n in st['active'] if n['id'] != tid]

    def complete(self, p, n, success, notify=True):
        t = self.t[n['id']]
        if notify:
            n['state'] = ST_FINISHED | (ST_SUCCESS if success else 0)
            # svr_task_complete: u32 cur_time, task_sub_tags (state = the entry's new state)
            self.notify(p, SVR_COMPLETE, t.id, struct.pack('<I', int(time.time())) + sub_tags(n['state']))
        if t.method == METHOD_COLLECT and success:     # the wanted items are handed in
            for it in t.items:
                self.take(p, it['item'], it['count'], it['common'])
        self.award(p, t, t.award_s if success else t.award_f, success)
        parent = n['parent']
        self.remove(p, t.id)
        if parent is None or t.need_record:
            self.state(p)['finished'][str(t.id)] = bool(success)
        log.info('%s %s quest %d %s', p.name, 'completes' if success else 'fails', t.id, t.name)
        if parent is not None:
            pn = self.node(p, parent)
            pt = self.t.get(parent)
            if pn and pt:
                if not success:
                    if t.parent_also_fail:
                        self.complete(p, pn, False, notify=False)
                elif t.parent_also_succ or pt.choose_one or pt.rand_one:
                    self.complete(p, pn, True, notify=False)
                elif pt.exe_child_in_order:
                    k = pt.children.index(t) if t in pt.children else -1
                    if 0 <= k + 1 < len(pt.children):
                        self.deliver(p, pt.children[k + 1], parent)
                    else:
                        self.complete(p, pn, True, notify=False)
                elif not self.children(p, parent):
                    self.complete(p, pn, True, notify=False)
        self.w.save(p)

    # ---------- triggers ----------
    def hand_in(self, p, tid):
        """NPC service 8 (task in): finish a step at its award NPC."""
        n = self.node(p, tid)
        t = self.t.get(tid)
        if not n or not t:
            return self.w.system_msg(p, 'quest nao esta ativa')
        if not self.done(p, n, t):
            return self.w.system_msg(p, 'objetivo da quest ainda nao cumprido')
        self.complete(p, n, True)

    def give_up(self, p, tid):
        n = self.node(p, tid)
        t = self.t.get(tid)
        if not n or not t or (not t.can_give_up):
            return
        while n['parent'] is not None:                   # giving up a step gives up the whole quest
            n = self.node(p, n['parent'])
        self.remove(p, n['id'])
        self.notify(p, SVR_GIVE_UP, n['id'])
        self.w.save(p)
        log.info('%s gives up quest %d', p.name, n['id'])

    def on_client(self, p, data):
        """C2S 0x31 [1.2.6: OnClientNotify]"""
        if len(data) < 3:
            return
        reason, tid = struct.unpack_from('<BH', data)
        log.info('%s task notify reason %d task %d', p.name, reason, tid)
        n = self.node(p, tid)
        t = self.t.get(tid)
        if reason == CLT_GIVE_UP:
            return self.give_up(p, tid)
        if reason in (CLT_CHECK_FINISH, CLT_REACH_SITE) and n and t and self.done(p, n, t):
            return self.complete(p, n, True)
        if reason == CLT_AUTO_DELIVER and t and t.auto_deliver and t.parent is None and not self.check_deliver(p, t):
            return self.accept(p, tid)
