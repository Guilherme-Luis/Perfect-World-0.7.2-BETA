"""Server-side inventory that mirrors the client's placement rule (stack into the first stack of the same
item with room, in slot order, otherwise the first empty slot) so S2C pickup indexes match."""


class Inventory:
    def __init__(self, size, data=None):
        self.slots = [None] * size                  # [tid, count] / [tid, count, attrs] (equipment) or None
        for e in (data or []):
            slot, tid, count = e[:3]
            if 0 <= slot < size:
                self.slots[slot] = [tid, count] + list(e[3:4])

    def dump(self):
        return [[i] + list(s) for i, s in enumerate(self.slots) if s]

    def attrs(self, slot):
        s = self.slots[slot] if 0 <= slot < len(self.slots) else None
        return s[2] if s and len(s) > 2 else None

    def add(self, tid, count, pile):
        """Returns [(slot, added, slot_total)] in the order the client will place them."""
        out = []
        for i, s in enumerate(self.slots):
            if count <= 0:
                break
            if s and s[0] == tid and s[1] < pile:
                n = min(count, pile - s[1])
                s[1] += n
                count -= n
                out.append((i, n, s[1]))
        for i, s in enumerate(self.slots):
            if count <= 0:
                break
            if s is None:
                n = min(count, pile)
                self.slots[i] = [tid, n]
                count -= n
                out.append((i, n, n))
        return out

    def remove(self, slot, count):
        s = self.slots[slot]
        if not s:
            return 0
        n = min(count, s[1])
        s[1] -= n
        if s[1] <= 0:
            self.slots[slot] = None
        return n

    def swap(self, a, b):
        self.slots[a], self.slots[b] = self.slots[b], self.slots[a]
