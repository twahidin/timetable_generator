"""What the check of paper times (papers.findings) asks of one paper's place, for a draft and for the reasons on the page. Pure."""
from collections import defaultdict

from exams import days as _days
from exams import papers as _papers
from exams import settings as _settings
from exams import wishes as _wishes


def rules_of(xset) -> tuple:
    r = (xset or {}).get("rules") or _settings.defaults()["rules"]
    return r.get("arrive") or 0, r.get("stay") or 0


# ---------------------------------------------------------------- the rules of one exam
class Item:
    """papers placed as one: a paper, or all of one "sits with" that have no time of their own. at: the time of a member that
    has one, which they must follow; never: why they can have no time at all; rough: what a document gave them, [(date, start)]"""
    def __init__(self, papers, at=None, never=""):
        self.papers, self.at, self.never, self.rough = papers, at, never, []
        self.who, self.places = {}, []                          # {student: minutes the paper takes them}; [(day index, start)]


class Board:
    """the days, starts, students and wishes of an exam, and what stands where so far (place, clear)"""
    def __init__(self, sched, pub, cal, xset, sits=None):
        self.sched, self.model = sched, pub["model"]
        self.bnds = _days.bounds(self.model)
        self.arrive, self.stay = rules_of(xset)
        times = sched.get("times") or {}
        self.min_break, self.most = times.get("min_break", 20), times.get("max_papers", 2)
        self.days = [d for d in _days.dates(sched, cal, self.model) if d["day"] is not None]
        self.index = {d["date"]: k for k, d in enumerate(self.days)}
        self.school, self.starts = [d["date"] for d in self.days], _days.usual_starts(sched)
        access = {a["student"]: a for a in sched.get("access") or [] if a.get("student")}
        self.sits = sits or {p["id"]: frozenset(_papers.who_sits(p, self.model)) for p in sched["papers"]}
        self.takes = {p["id"]: {s: _papers.ends(dict(p, start="00:00"), s, access) for s in self.sits[p["id"]]} for p in sched["papers"]}
        self.wishes = [w for w in sched.get("wishes") or [] if w["kind"] != "apart"]
        self.apart = defaultdict(list)                          # paper id -> [(wish, the other paper's id)]
        for w in sched.get("wishes") or []:
            if w["kind"] == "apart":
                for p, q in _wishes.pairs(w, sched, lambda x: self.sits[x["id"]]):
                    self.apart[p["id"]].append((w, q["id"]))
                    self.apart[q["id"]].append((w, p["id"]))
        self.busy = defaultdict(lambda: defaultdict(list))      # date -> student -> [(start, end)]
        self.date = {}                                          # paper id -> date, of the papers that stand

    def stand(self, p, date, start):
        self.date[p["id"]] = date
        for s, n in self.takes[p["id"]].items():
            self.busy[date][s].append((start, start + n))

    def place(self, item, place):
        for p in item.papers:
            self.stand(p, self.days[place[0]]["date"], place[1])

    def allowed(self, item, place, must=True) -> list:
        """the wishes of one paper alone that a place breaks: those that must hold, or those if possible"""
        k, start = place
        return [w for w in self.wishes if w["must"] == must for p in item.papers
                if _wishes.is_for(w["who"], p) and not _wishes.allows(w, self.days[k]["date"], start, self.school)]

    def why_not(self, item, place):
        """None when the item can be there beside all that stands, else (what is in the way, the wish or None)"""
        k, start = place
        day = self.days[k]
        first, last = day["start"], day["end"]
        for p in item.papers:
            end = start + p["minutes"]
            if start < first or end > last or (first > self.bnds[0][0] and start - first < self.arrive):
                return "time", None
            if last < self.bnds[-1][1] and last - end < self.stay:
                return "time", None
            if last < self.bnds[-1][1] and start + max(self.takes[p["id"]].values(), default=0) > last:
                return "extra", None                            # the paper fits; somebody's extra time does not
        broken = self.allowed(item, place)
        if broken:
            return "wish", broken[0]
        for p in item.papers:
            for w, q in self.apart[p["id"]]:
                if w["must"] and (q in self.date and _wishes.near(w, day["date"], self.date[q]) or any(x["id"] == q for x in item.papers)):
                    return "wish", w
        found = None
        busy = self.busy[day["date"]]
        for s, n in item.who.items():
            there = busy.get(s, ())
            for a, b in there:
                if start < b and a < start + n:
                    return "clash", None
                if 0 <= a - start - n < self.min_break or 0 <= start - b < self.min_break:
                    found = "break"
            if len(there) + 1 > self.most and found is None:
                found = "many"
        return (found, None) if found else None

    def ready(self, item):
        """fill in who sits the item and the places it could be: every day its levels sit, at the starts the day has and the one a
        document gave it there, or only the date or start the person gave, or the time of the member it must follow"""
        for p in item.papers:
            item.who.update(self.takes[p["id"]])
        if len(item.who) < sum(len(self.takes[p["id"]]) for p in item.papers):
            item.never = item.never or "Some of its students also sit a paper it sits with."
        if item.never:
            return item
        dates, starts = set(), set()
        for p in item.papers:
            g = (self.sched.get("given") or {}).get(p["id"]) or (p if not (p.get("date") and p.get("start")) else {})
            dates |= {g["date"]} if g.get("date") else set()
            starts |= {_days.minutes(g["start"])} if g.get("start") else set()
        if item.at:
            dates |= {item.at[0]}
            starts |= {item.at[1]}
        if len(dates) > 1 or len(starts) > 1:
            item.never = "It was given another date or time than a paper it sits with." if item.at else "The papers it sits with were given different dates or times."
            return item
        rough = self.sched.get("rough") or {}
        item.rough = [(g.get("date"), _days.minutes(g["start"]) if g.get("start") else None) for g in (rough.get(p["id"]) for p in item.papers) if g]
        for k, d in enumerate(self.days):
            if all(p["level"] in d["levels"] for p in item.papers) and (not dates or d["date"] in dates):
                own = {s for date, s in item.rough if s is not None and date in (None, d["date"])}
                item.places += [(k, s) for s in sorted(starts or own | set(_days.day_starts(d, self.starts, self.bnds, self.arrive)))]
        return item

    def as_written(self, item, place) -> int:
        """how near a place is to what a document gave the item's papers: for each 2 at its date and start (or at the only one
        of them it gave), 1 on its date at another start"""
        k, start = place
        day = self.days[k]["date"]
        return sum(2 if date in (None, day) and s in (None, start) else 1 if date == day else 0 for date, s in item.rough)


def timed(p) -> bool:
    return bool(p.get("date") and p.get("start"))


def items_of(board, free) -> list:
    """the papers in free as items, each with the times of the papers it sits with that are not in free"""
    groups, out = {}, []
    for p in board.sched["papers"]:
        if p["id"] in free:
            groups.setdefault(str(p.get("together") or "").strip() or (p["id"],), []).append(p)
    for name, ps in groups.items():
        at = {(q["date"], _days.minutes(q["start"])) for q in board.sched["papers"]
              if isinstance(name, str) and str(q.get("together") or "").strip() == name and timed(q) and q["id"] not in free}
        out.append(board.ready(Item(ps, at=min(at) if at else None, never="The papers it sits with are at different times." if len(at) > 1 else "")))
    return out


def free_of(sched, sits) -> set:
    """the papers a draft may place: with no full time, or a suggested one; never a make-up, never one nobody sits"""
    marks = set(sched.get("suggested") or [])
    return {p["id"] for p in sched["papers"] if p.get("who") != "students" and sits[p["id"]] and (not timed(p) or p["id"] in marks)}
