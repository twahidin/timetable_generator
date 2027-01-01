"""What was read of a document goes into an exam, as steps with Take it back: papers (one fixed at another time keeps it until
the person says yes), the report time and the usual start times, and the wishes. What was not used gets a line of its own.
plan/docask.py asks the questions and calls this; nothing here waits for an answer. All of it lives in the talk."""
import re

from exams import days as _days
from exams import papers as _papers
from exams import wishes as _wishes
from plan import ai as _ai
from plan import docgrid as _docgrid
from plan import listread as _listread
from plan import steps as _steps
from plan import talk as T
from plan.steps import Refused

MOST_SAID = 5                                       # papers named in one "Changed by the list" line, errors in one check line
CANNOT = "The app cannot keep to that by itself. You can move those papers by hand."


class End(Exception):
    """the job ends with this sentence as a sys line"""


def _n(n, one, many) -> str:
    return f"{n} {one if n == 1 else many}"


def _label(e) -> str:
    return " ".join(x for x in (e["level"], e["subject"], e["paper"]) if x)


def _sys(talk, text):
    with talk.lock:
        talk.add("sys", talk.names.back(text))


# ---------------------------------------------------------------- a step, and what the app says after it
def _did(talk, step) -> dict:
    """the step's line, with Take it back -> the step"""
    with talk.lock:
        T.keep(talk, step)
        talk.add("did", talk.names.back(step["text"]), step=step["id"], undo=bool(step.get("can_undo")))
    return step


def _step(talk, env, action, args, text=None):
    """one step with its line; None when that is how it is already"""
    try:
        step = _steps.run(env, talk, action, args)
    except Refused as e:
        if str(e) == _steps.SAME:
            return None
        raise
    if text is not None:
        step["text"] = text
    _did(talk, step)
    return step


def _when(p) -> str:
    m = p.get("minutes")
    length = f"{m} min" if isinstance(m, int) and not isinstance(m, bool) else "no length"
    return f"{_at(p.get('date'), p.get('start'))}, {length}"


def _at(date, start) -> str:
    return f"{start or 'no start'} on {_days.nice(date)}" if date else "no time"


def _changed(talk, step) -> str:
    """one sys line naming each paper already there whose date, start, length or Sits with the list's step changed (at most
    5) -> the same sentences for the AI's note, "" when none"""
    said = []
    for k, (b, a) in step["parts"].items():
        if not (k.startswith("paper:") and b is not None and a is not None):
            continue
        bits = [f"was {_when(b)}, now {_when(a)}"] if any(b.get(x) != a.get(x) for x in ("date", "start", "minutes")) else []
        if (b.get("together") or "") != (a.get("together") or ""):
            bits.append(f"sits with {a.get('together') or 'none'}, was {b.get('together') or 'none'}")
        if bits:
            said.append(f"{_papers.label(a)}: {'; '.join(bits)}.")
    if not said:
        return ""
    more = [f"and {len(said) - MOST_SAID} more: see the Papers tab."] if len(said) > MOST_SAID else []
    shown = said[:MOST_SAID] + more
    _sys(talk, "Changed by the list:\n" + "\n".join(shown))
    return "Changed by the list: " + " ".join(shown)


def _said_changed(talk, step) -> str:
    """_changed after the step is saved: a fault there is logged and nothing more is said, never an error"""
    try:
        return _changed(talk, step)
    except Exception as e:
        T._fault(e)
        return ""


def _after_put(talk, env, seen):
    """the app's own check lines after the papers' step, and its errors (the first 5) -> the checks, or None"""
    try:
        c = T._checks(talk, env, seen)
        errors = [e for e in (c or {}).get("errors") or [] if isinstance(e, str)]
        if errors:
            more = f"\nand {len(errors) - MOST_SAID} more: see the Papers tab." if len(errors) > MOST_SAID else ""
            with talk.lock:
                talk.add("sys", "The app's check says:\n" + re.sub(r"(?<![\w-])\d{4}-\d\d-\d\d(?![\w-])", lambda m: _days.nice(m.group(0)), "\n".join(errors[:MOST_SAID])) + more)
        return c
    except Exception as e:                                  # the step is done: a fault in its checks never hides that
        T._fault(e)
        return None


# ---------------------------------------------------------------- papers go in
def _put(talk, env, entries, said, seen=None, over=False) -> dict:
    """these entries go in as one step -> dict(n, changed, checks, moved: the ids whose time it set). A paper fixed at another
    time keeps it and joins talk.change; over: the person said yes to those. What the document set is kept with it (rec), and
    when they said its times may move, a time goes in as one that may. said(n) gives the step's words"""
    if not entries:
        return dict(n=0, changed="", checks=None, moved=[])
    s = T._exam_of(env, talk.exam)
    if s is None:
        raise Refused(T.GONE)
    go, ask = (entries, []) if over else _listread.fixed_first(entries, s)
    rows = [dict(r, move=True) if e["date"] and e["rec"]["settle"] == "move" else r for r, e in zip(_listread.to_papers(go), go)]
    step = _steps_put(talk, env, rows, said)
    moved = [] if step is None else _set_by(step, go, T._exam_of(env, talk.exam) or {})
    with talk.lock:
        new = {_steps._key3(e) for e in ask}
        talk.change = [e for e in talk.change if _steps._key3(e) not in new] + ask
    if step is None:
        return dict(n=len(entries), changed="", checks=None, moved=[])
    return dict(n=_papers_in(step), changed=_said_changed(talk, step), checks=_after_put(talk, env, {} if seen is None else seen), moved=moved)


def _steps_put(talk, env, rows, said):
    try:
        step = _steps.run(env, talk, "put_list", dict(papers=rows))
    except Refused as e:
        if str(e) == _steps.SAME:
            return None
        raise
    step["text"] = said(_papers_in(step))
    _did(talk, step)
    return step


OF_ONE = ("paper", "suggested", "given", "rough")     # the parts of a step that are about one paper


def _papers_in(step) -> int:
    """how many papers the step put in or changed, one that is only fixed now too"""
    return len({k.split(":", 1)[1] for k in step["parts"] if k.split(":", 1)[0] in OF_ONE})


def _set_by(step, go, s) -> list:
    """the ids of the papers (of s, the exam after it) whose time the step set, or fixed where it was; each goes, with that time,
    into what its document set"""
    have, parts, out = _steps._finder(s.get("papers") or []), step["parts"], []
    for e in go:
        id = (have(e) or {}).get("id")
        b, a = parts.get(f"paper:{id}") or ({}, {})
        moved = (b or {}).get("date") != (a or {}).get("date") or (b or {}).get("start") != (a or {}).get("start")
        if id and e["date"] and (moved or f"suggested:{id}" in parts or f"given:{id}" in parts):
            out.append(id)
            e["rec"]["set"][id] = [e["date"], e["start"]]
    return out


def _in(n) -> str:
    return f"Put {n} papers in the draft: their words are the timetable's own" if n != 1 else "Put 1 paper in the draft: its words are the timetable's own"


# ---------------------------------------------------------------- its times, and what an earlier document left
def _about(talk, env, doc, a) -> str:
    """what the document says the exam is (a: its name, levels and dates) where the exam says something else: a line for the
    person, for the exam stays as it is -> the same for the AI's note, "" when they agree"""
    s, mine, now = T._exam_of(env, talk.exam) or {}, [], []
    if a["name"] and _steps._fold(a["name"]) != _steps._fold(s.get("name") or ""):
        mine.append(a["name"])
        now.append(s.get("name") or "")
    if (a["start"] or s.get("start")) != s.get("start") or (a["end"] or s.get("end")) != s.get("end"):
        for to, x in ((mine, a), (now, s)):
            to.append(" ".join(f"{w} {_days.nice(x[k])}" for w, k in (("from", "start"), ("to", "end")) if x.get(k)))
    more = [x for x in a["levels"] if x not in (s.get("levels") or [])]
    if more:
        mine.append("for " + _steps._join(a["levels"]))
        now.append("for " + _steps._join(s.get("levels") or []))
    if not mine:
        return ""
    text = f"The {doc['what']} says the exam is {', '.join(mine)}. In the app it is still {', '.join(now)}. Change that under All details if the {doc['what']} is right."
    _sys(talk, text)
    return talk.names.out(text, "list")


def _times(talk, env, about, what) -> str:
    """the report time and the usual start times the document gives -> what the AI is told of one the app does not take, as the
    person is"""
    said = []
    s = T._exam_of(env, talk.exam)
    for action, args in (("day_times", dict(report=about.get("report"))), ("starts", dict(starts=about.get("starts"), was=(s.get("times") or {}).get("starts") or []))):
        if about.get("report" if action == "day_times" else "starts"):
            try:
                _step(talk, env, action, args)
            except Refused as e:
                said.append(f"The {'start times' if action == 'starts' else 'report time'} in the {what} {'were' if action == 'starts' else 'was'} not used: {e}")
                _sys(talk, said[-1])
    return " ".join(said)


def _carry(wait, entries) -> list:
    """papers of an earlier document that still wait for a length: when this one names them again, they take its length and
    it takes their date -> those it does not name"""
    old = {_steps._key3(e): e for e in wait}
    for e in entries:
        o = old.pop(_steps._key3(e), None)
        if o is not None:
            e["no"] = o["no"]
            e["together"] = e["together"] or o["together"]
            if not e["date"] and o["date"]:
                e.update(date=o["date"], start=o["start"], rec=o["rec"])
    return list(old.values())


def _not_used(talk, doc, unmatched, used, model) -> int:
    """the line of what was not used: those that look like a paper first and open, each with its reason; the rest folded. Rows
    that only say again what another row said (a paper in several rooms is a row for each) are counted in the fold. -> how many
    were not used, without those"""
    again = {u["line"] for u in unmatched if u.get("again")}
    unmatched = [u for u in unmatched if not u.get("again")]
    lines = {x["n"]: x for x in doc["lines"]}
    used = used | again | set(doc["about"].get("lines") or []) | {w["line"] for w in doc["wishes"]}
    left = {n: dict(line=n, text=x["text"], why=x["why"], open=bool(x["why"]) or _docgrid.likely(x, model)) for n, x in lines.items() if n not in used}
    odd = []
    for u in unmatched:
        x = lines.get(u["line"])
        have = left.get(u["line"]) if x else None
        if have is None:
            have = dict(line=u["line"], text=x["text"] if x else _label(u), why="", open=True)
            if x:
                left[u["line"]] = have
            else:
                odd.append(have)
        have.update(why=" ".join(y for y in (have["why"], u["why"]) if y), open=True)
    out = sorted(list(left.values()) + odd, key=lambda u: (not u["open"], u["line"] or 0))
    rooms = f"{_n(len(again), 'more row says', 'more rows say')} a paper again that is already read, such as for another room or group." if again else ""
    if out or rooms:
        with talk.lock:
            line = talk.add("unused", f"Not used ({_n(len(out), 'line', 'lines')})" if out else rooms)
            line.update(left=out + ([dict(line=None, text=rooms, why="", open=False)] if out and rooms else []), list=None)
    return len(out)


# ---------------------------------------------------------------- its wishes
def pair(s, who, other) -> list:
    """the papers two sets of words say sit together, as lists of ids: those of the same name pair up, and one with one; Refused
    with the papers to choose from"""
    left = _wishes.matches(who, s)
    right = [q for q in _wishes.matches(other, s) if q not in left]
    if len(left) == len(right) == 1:
        return [[left[0]["id"], right[0]["id"]]]
    named = {}
    for p in right:
        named.setdefault(_papers.paper_key(p.get("paper")), []).append(p)
    out = [[p["id"]] + [q["id"] for q in named.get(_papers.paper_key(p.get("paper")), [])] for p in left]
    out = [ids for ids in out if len(ids) > 1]
    if not out:
        raise Refused("Say which papers sit together. " + (f"The app has {_steps._join([_papers.label(p) for p in (left + right)[:12]])}." if left + right else _steps.NO_MATCH))
    return out


def _wishes_in(talk, env, what) -> int:
    """the wishes whose papers are in the exam go in as one step, each with the words it came from; one whose papers still wait
    waits with them; the rest are told -> how many the app cannot keep"""
    s, add, later, cannot = T._exam_of(env, talk.exam), [], [], []
    for w in talk.wishes:
        whos = [w["who"]] + ([w["other"]] if w["kind"] in ("apart", "together") else [])
        if w["kind"] == "other" or not all(any(x.values()) for x in whos):
            cannot.append(w)
        elif not all(_wishes.matches(x, s) for x in whos):
            (later if all(_wishes.matches(x, s) or any(_wishes.is_for(x, e) for e in talk.wait) for x in whos) else cannot).append(w)
        elif w["kind"] == "together":
            try:
                for ids in pair(s, *whos):
                    _step(talk, env, "together", dict(ids=ids))
            except Refused:
                cannot.append(w)
        else:
            try:
                add.append((w, _wishes.shape(_ai.wish_of(w))))
            except ValueError:
                cannot.append(w)
    with talk.lock:
        talk.wishes = later
    if add:
        told = "\n".join(f"\"{w['words']}\": {_wishes.text(x)}" for w, x in add)
        try:
            _step(talk, env, "wishes", dict(add=[x for _, x in add]), f"Added {_n(len(add), 'wish', 'wishes')} from the {what}:\n{told}")
        except Refused:
            cannot += [w for w, _ in add]
    if cannot:
        _sys(talk, "\n".join(f"\"{w['words']}\"" for w in cannot[:12]) + (f"\nand {len(cannot) - 12} more" if len(cannot) > 12 else "") + "\n" + CANNOT)
    return len(cannot)
