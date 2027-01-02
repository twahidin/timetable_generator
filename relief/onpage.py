"""The reliefs of some dates, each tied to the lessons of a published timetable, for that timetable's page.

Only what has reached the relief teacher (cover.reached), and self-study. Never told: why somebody is away, remarks, the work set, a pick or
a request to change. A file that cannot be read stops the rows (Unread), as a damaged lesson does: the caller says reliefs could not be loaded
rather than show some of them. A damaged approval or sent-out mark does not: that relief counts as not sent out (cover.reached), so it is not shown."""
import datetime

from relief import absences as _absences, cover as _cover, lessons as _lessons, report as _report, words as _words
from relief.calendar import school_day


class Unread(ValueError):
    """absence files that cannot be read: ids, their names without .json (random letters, no name of a person)"""
    def __init__(self, ids):
        self.ids = sorted(ids)
        super().__init__("absence " + ", ".join(self.ids))


def _where(lessons, d, day, absent, x):
    """the indexes of the lessons on day index d that are the absent teacher's lesson x: none when the timetable, published again since,
    no longer has it as it was (its key), so that no other lesson is marked"""
    return [i for i, L in enumerate(lessons) if L.get("d") == d and absent in (L.get("teachers") or []) and x["key"] == _lessons._key(
        x["date"], day, int(L["p"]), int(L.get("n") or 1), L.get("classes") or [], L.get("subject") or "", L.get("group") or "")]


def _joins_none(links, x, c):
    """cover c is combined with a lesson that an exam or event stops (cover.stopped): there is no class to join, and the relief no longer holds"""
    return bool(c.get("combined")) and bool(_cover.stopped(links, dict(c["combined"], date=x["date"])))


def _told(r, x, settings, pub, now, links):
    """(cover, kind, relief teacher) of each thing to say of lesson x: that the class works on its own, or a relief a part"""
    if _absences.self_study(x): return [(x, "self", "")]
    return [(c, "relief", c["relief"]) for c in _cover.covers(x) if _cover.reached(r, x, c, now, settings, pub) and not _joins_none(links, x, c)]


def rows(pub, shown, settings, start, end, now, links=None) -> list:
    """one dict a relief or self-study lesson dated start..end (datetime.date), by date, period and absent teacher; rows are the indexes
    into shown["model"]["lessons"] it belongs to. pub: the timetables; shown: the one the page draws; links as for cover.stopped"""
    model, out = shown["model"], []
    days = model.get("days") or []
    records, unread = _report._records()
    if unread: raise Unread(unread)
    for r in records:
        if r.get("cancelled"): continue
        for x in r["lessons"]:
            date = datetime.date.fromisoformat(x["date"])
            if not start <= date <= end: continue          # before links: it works out a day's exams the first time it is asked
            day = school_day(settings["calendar"], days, date)
            if day is None or _cover.stopped(links, x): continue
            told = _told(r, x, settings, pub, now, links)
            if not told: continue
            d = days.index(day)
            where = _where(model.get("lessons") or [], d, day, r["teacher"], x)
            for c, kind, who in told:
                first, last = _words.times(pub, x, c)
                out.append(dict(date=x["date"], d=d, p=int(c["p"]), n=int(c.get("n") or 1), start=first, end=last, rows=where, kind=kind, absent=r["teacher"], relief=who,
                                lesson=_words.class_group(x), room=(_cover.own_room(x) if kind == "self" else _cover.room(x, c)) or "", combined=_cover.with_whom(c)))
    return sorted(out, key=lambda v: (v["date"], v["p"], v["absent"]))
