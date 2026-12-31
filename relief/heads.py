"""Who may ask for relief for somebody else, and who assigns it. A head asks only for the people whose reporting officer they are
(the accounts: people.officers). The one or two heads chosen for a department in Relief settings assign the relief of its people:
on a request, never on a backup of an exam or event, before the lesson's own day, and never for themselves (the other head does).
The relief team does both for anyone, on any day. Every route and page asks Who, built once a request: the right relief.plan alone
says nothing of whom. The lead's design of 30 December 2026 (docs/superpowers/specs/2026-12-30-relief-ro-and-two-heads-design.md)"""
from accounts import people as _accounts
from relief import absences as _absences, cover as _cover

NOT_RO = "You can submit relief only for staff you are the reporting officer of."
BACKUP = "Only the relief team assigns the relief of an exam or event."
NOT_HEAD = "Only the two heads of {name}'s department and the relief team assign this relief."


class Who:
    """what me may do for whom; team: me is on the relief team. Reads the accounts once"""
    def __init__(self, pub, settings, me, team=False):
        data = _accounts.load()
        self.me, self.team, self.heads = me, bool(team), settings.get("heads") or {}
        self._heads_at = settings.get("heads_at") or {}
        self._officers, self._depts = _accounts.officers(pub, data), _accounts.departments(pub, data)
        self._off = {n for n, ro in self._officers.items() if ro == me and _accounts.record(data, n)["off"]}

    @property
    def reports(self) -> list:
        """the people whose reporting officer me is, by name, without those who have left"""
        return sorted(n for n, ro in self._officers.items() if ro == self.me and n not in self._off)

    @property
    def departments(self) -> list:
        """the departments me is one of the two heads of"""
        return sorted(d for d, names in self.heads.items() if self.me in names)

    def officer(self, name):
        """name's reporting officer, or None"""
        return self._officers.get(name)

    def may_submit_for(self, absent) -> bool:
        return self.team or absent == self.me or (absent is not None and self._officers.get(absent) == self.me)

    def may_read(self, r) -> bool:
        """me may read why record r's teacher is away, and its remarks: the relief team, that teacher, who entered it, and their reporting
        officer, the one on the request or the one set for them now; not the other heads (the lead, 31 December 2026). What an exam
        or event gives as its reason is a duty, nothing private"""
        return self.team or bool(r.get("exams")) or self.me in (r.get("teacher"), r.get("by"), r.get("reporting_officer")) or self._officers.get(r.get("teacher")) == self.me

    def heads_for(self, absent) -> list:
        """who assigns the relief of absent: the heads of each of their departments, never absent themselves"""
        return [n for n in dict.fromkeys(n for d in self._depts.get(absent, []) for n in self.heads.get(d, [])) if n != absent]

    def chosen_at(self, absent, name):
        """since when name is a head of absent's: the first, of their departments, that its heads were last changed; None: not known"""
        return min((self._heads_at[d] for d in self._depts.get(absent, []) if name in self.heads.get(d, []) and isinstance(self._heads_at.get(d), str)), default=None)

    def may_assign_for(self, absent) -> bool:
        return self.team or self.me in self.heads_for(absent)

    def refused(self, r) -> str:
        """why me may not assign the relief of record r on any day, or "" """
        if self.team: return ""
        if r.get("exams"): return BACKUP
        return "" if self.may_assign_for(r["teacher"]) else NOT_HEAD.format(name=r["teacher"])

    def may_assign(self, r, x) -> bool:
        """me may choose, or leave to the relief team, lesson x of record r, as far as who they are and the day go"""
        return self.team or (_absences.before_its_day(r, x) and not self.refused(r))

    def may_undo(self, r, x) -> bool:
        """me may take self-study off lesson x: as may_assign, and it is a head's own mark, not the relief team's"""
        return self.team or (self.may_assign(r, x) and (x.get("not_needed") or {}).get("by") in self.heads_for(r["teacher"]))


def unsettled(r, x, links=None) -> bool:
    """lesson x of record r is still for its heads to deal with: it needs relief, is happening, is not left to the relief team
    (NTL), and nobody is approved for it, or for a part of it (a waiting pick is nobody yet)"""
    if r.get("cancelled") or not x.get("needed") or x.get("ntl") or _cover.stopped(links, x): return False
    return any(_cover.state(r, x, c) in ("open", "waiting") for c in _cover.covers(x))
