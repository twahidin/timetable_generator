"""What came out of Make, in figures and plain sentences: who has a seat, which duties are short and why nobody else could take them.
Reasons are counts by kind: never a name, and never why a person is away. lines() is what a person reads; for_ai() is all of it
that the planning chat's AI may see."""
from exams import days as _days
from exams import invigilate as _inv
from exams import make as _make
from exams import papers as _papers
from exams import schedules as _schedules
from exams import seating as _seat

STALE = "The exam changed since Make: press Make again."
FILLED = "Every duty has enough invigilators."
WHY = dict(duty="on another duty then", other_exam="on another exam or event then", relief="covering relief then", away="away", unavailable="not available then",
           left_out="left out in the exam settings", most="at the most duties a day", subject="teaching that subject",
           lesson="a backup invigilator with a lesson that runs", could="free to take it now")
SHOWN = 6                                   # the duties that are short said one by one; the rest are counted


def _n(n, one, many) -> str:
    return f"{n} {one if n == 1 else many}"


def of(pub, cal, sched, xset, elsewhere=None) -> dict:
    """elsewhere: the other schedules' duties and relief (None: read them)"""
    papers, made = [p for p in sched.get("papers") or [] if isinstance(p, dict)], sched.get("made")
    out = dict(state="none", made_at=None, seated=0, unseated=0, duties=0, short=0, backup=0, not_free=0, over=[], gaps=[], left=[],
               untimed=sum(1 for p in papers if not (p.get("date") and p.get("start"))))
    if not made:
        return out
    if elsewhere is None:
        elsewhere = _schedules.elsewhere(sched.get("id"), pub["model"], own=sched)
    rooms, duties = xset.get("rooms") or {}, made.get("duties") or []
    by_id = {p["id"]: p for p in papers}
    label = {s["key"]: [_papers.label(by_id[i]) for i in s["papers"] if i in by_id] for s in _seat.sittings(sched)}
    seats = {(k, r): len(x) for k, rs in (made.get("seats") or {}).items() for r, x in rs.items()}
    left = {k: len(x) for k, x in (made.get("unseated") or {}).items() if x}
    why = _inv.short_of(pub, cal, sched, xset, elsewhere)
    out.update(
        state=_make.state(sched, xset, pub["model"]), made_at=made.get("made_at"), seated=sum(seats.values()), unseated=sum(left.values()),
        duties=len(duties), short=sum(d["short"] for d in duties), backup=sum(len(d.get("backup") or {}) for d in duties),
        not_free=sum(len(d.get("not_free") or {}) for d in duties),
        over=[dict(nice=_days.nice(k[:10]), start=k[11:], room=r, more=n - rooms[r]["seats"], access=bool(rooms[r].get("access"))) for (k, r), n in sorted(seats.items()) if r in rooms and n > rooms[r]["seats"]],
        gaps=[dict(date=d["date"], nice=_days.nice(d["date"]), start=_days.hhmm(d["start"]), end=_days.hhmm(d["end"]), room=d["room"], papers=label.get(d["key"], []),
                   short=d["short"], access=bool((rooms.get(d["room"]) or {}).get("access")),
                   why=sorted(([k, n] for k, n in why.get((d["key"], d["room"]), {}).items()), key=lambda x: (-x[1], x[0]))) for d in duties if d["short"]],
        left=[dict(date=k[:10], nice=_days.nice(k[:10]), start=k[11:], papers=label.get(k, []), count=n) for k, n in sorted(left.items())])
    return out


def reasons(why) -> str:
    return ", ".join(f"{n} {WHY[k]}" for k, n in why)


def lines(o) -> list:
    """what came out, one sentence a line, the good news first; [] before the first Make"""
    if o["state"] == "none":
        return []
    out = [STALE] if o["state"] == "stale" else []
    out.append(f"{_n(o['seated'], 'seat', 'seats')} given, {_n(o['duties'], 'duty', 'duties')} made." + ("" if o["unseated"] else " Everyone has a seat."))
    for x in o["left"]:
        out.append(f"{_n(x['count'], 'student has', 'students have')} no seat on {x['nice']} at {x['start']} ({', '.join(x['papers'])}). Add exam rooms or seats, then press Make again.")
    for x in o["over"]:
        out.append(f"{x['room']} has {x['more']} more than its exam seats on {x['nice']} at {x['start']}.")
    if not o["gaps"]:
        out.append(FILLED)
    for g in o["gaps"][:SHOWN]:
        out.append(f"{g['room']} on {g['nice']}, {g['start']} to {g['end']}, is short of {_n(g['short'], 'invigilator', 'invigilators')}." + (f" Of the others: {reasons(g['why'])}." if g["why"] else ""))
    if len(o["gaps"]) > SHOWN:
        out.append(f"{_n(len(o['gaps']) - SHOWN, 'more duty is', 'more duties are')} short. They are under Invigilators on the exam page.")
    if o["backup"]:
        out.append(f"{_n(o['backup'], 'invigilator has', 'invigilators have')} a lesson then, so the lesson needs relief.")
    if o["not_free"]:
        out.append(f"{_n(o['not_free'], 'invigilator chosen by hand is', 'invigilators chosen by hand are')} not free then.")
    if o["untimed"]:
        out.append(f"{_n(o['untimed'], 'paper has', 'papers have')} no time yet, so nobody has a seat for {'it' if o['untimed'] == 1 else 'them'}.")
    return out


def for_ai(o) -> dict:
    """the figures with nothing that tells of extra time, a reader, a scribe or an own room: a duty's end follows the student who
    sits longest, and the places in an access room its readers, so neither is given; hidden: something was left out. Changed since Make,
    it is not known any more which duties were an access room's, so no duty and no room is told of"""
    if o["state"] == "stale":
        return dict(state="stale", seated=o["seated"], no_seat=o["unseated"], papers_with_no_time=o["untimed"], hidden=True)
    seen = [g for g in o["gaps"] if not g["access"]]
    return dict(state=o["state"], seated=o["seated"], no_seat=o["unseated"], short=sum(g["short"] for g in seen), lessons_to_cover=o["backup"], papers_with_no_time=o["untimed"],
                sittings_with_no_seat=[dict(day=x["nice"], papers=x["papers"], count=x["count"]) for x in o["left"]],
                rooms_too_full=[dict(day=x["nice"], room=x["room"], more=x["more"]) for x in o["over"] if not x["access"]],
                gaps=[dict(day=g["nice"], room=g["room"], papers=g["papers"], short=g["short"], why=[f"{n} {WHY[k]}" for k, n in g["why"]]) for g in seen],
                hidden=len(seen) < len(o["gaps"]) or any(x["access"] for x in o["over"]))
