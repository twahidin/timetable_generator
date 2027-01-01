"""What was read of a document goes into the exam, and what is left is asked. plan/listjob.py reads; here the exam is started
when the document says what it is, its papers, start times and wishes go in as steps with Take it back, and then each
question gets a line of its own, in this order:

  words    "As written / Read as": words that were interpreted, or a cell over several levels (Yes, all / Not now)
  change   "In the exam / In the document": a fixed time that differs (Yes, change them / Leave them)
  lengths  the papers with no length, numbered (typed)
  dates    whether the document's dates are settled or may move (two buttons, or typed)

and last the lines that were not used, in their own words. Only the first two must be answered before another document is
given. No answer about the dates counts as settled. Everything here lives in the talk, in memory only."""
import secrets

from exams import days as _days
from plan import ai as _ai
from plan import listread as _listread
from plan import steps as _steps
from plan import talk as T
from plan.docput import End, _about, _at, _carry, _in, _label, _n, _not_used, _put, _step, _sys, _times, _wishes_in
from plan.steps import Refused

LIST_SAID = "The person has not said yes to the list in their own words."
NO_SUBJECTS = "Give the subjects the line stands for."
ALREADY = "The papers of the list were in the draft already."
NO_LENGTHS = "No paper is waiting for a length."
NO_DATES = "The app is not asking about the document's dates now."
LATER = "The papers that still wait will go in with times that may move."
SETTLED = "The dates of the {what} are settled: they stay as they are."
LEFT = "Those papers keep the time they have in the exam."
WORDS, CHANGE, DATES = ("Yes, all", "Not now"), ("Yes, change them", "Leave them"), ("They are settled", "They may move")
HEAD, CHANGE_HEAD = ["As written", "Read as", "Date", "Start"], ["Paper", "In the exam", "In the document"]
NEEDS = dict(name="its name", kind="whether it is an exam or a common test", levels="the levels", start="the first day", end="the last day")


# ---------------------------------------------------------------- a question, and its end
def _open(talk, q, text, kind="ask", table=None, buttons=(), rec=None) -> dict:
    """a question's line, with its id; one of the same kind that was open before it is over"""
    with talk.lock:
        for i in [i for i, a in talk.asks.items() if a["q"] == q]:
            _close(talk, i)
        line, id = talk.add(kind, text), secrets.token_hex(6)
        line.update(q=q, ask=id, table=table, buttons=list(buttons), list=id if kind == "list" else None, left=[])
        talk.asks[id] = dict(q=q, n=line["n"], rec=rec)
        return line


def _close(talk, id):
    """(under the talk's lock) the question waits no more: its buttons go"""
    a = talk.asks.pop(id, None)
    for l in talk.lines:
        if a is not None and l["n"] == a["n"]:
            l.update(buttons=[], ask=None, list=None)
    return a


def _asking(talk, q):
    """(the id, what it asks) of the open question of this kind, or (None, None)"""
    return next(((i, a) for i, a in talk.asks.items() if a["q"] == q), (None, None))


def clear(talk):
    """the exam is no more: its questions are over, and nothing waits for it"""
    with talk.lock:
        for i in list(talk.asks):
            _close(talk, i)
        talk.wait, talk.change, talk.wishes = [], [], []


# ---------------------------------------------------------------- the exam is started, or waits
def _whole(doc, model) -> dict:
    """what the document says the exam is: name, kind, levels as the timetable writes them, start and end; "" or [] when not"""
    a, published = doc["about"], [x for x in model.get("levels") or [] if isinstance(x, str)]
    levels = {lv for x in a.get("levels") or [] for lv in ([_listread._level(x, published)] if _listread._level(x, published) else _listread.levels_in(x, published))}
    return dict({k: a.get(k) or "" for k in ("name", "kind", "start", "end")}, levels=[x for x in published if x in levels])


def start(talk, env, doc) -> bool:
    """the exam is started from the document (True), or the document waits in the talk until the person has said the rest"""
    what, model = doc["what"], ((env.pub() or {}).get("model") or {})
    a = _whole(doc, model)
    need, why = [NEEDS[k] for k in NEEDS if not a[k]], ""
    if not need:
        try:
            _step(talk, env, "start", dict(a, classes=[]))
            return True
        except Refused as e:
            why = str(e)
    dates = sorted({r["date"] for r in doc["rows"] if isinstance(r, dict) and isinstance(r.get("date"), str) and r["date"]})
    with talk.lock:
        talk.held = doc
        talk.add("sys", f"The exam could not be started from the {what}. {why} Type its first and last day here." if why else
                 f"To start, the app still needs {_steps._join(need)}. Type {'it' if len(need) == 1 else 'them'} here.")
        gave = [f"{k} {', '.join(a[k]) if isinstance(a[k], list) else talk.names.out(a[k], 'list')}" for k in NEEDS if a[k]]
        talk.notes.append(" ".join(x for x in (
            f"The person gave a {what} and the app read {_n(len(doc['rows']), 'paper', 'papers')} in it. No exam is started yet, so they wait in the app.",
            f"The {what} says of the exam: {'; '.join(gave)}." if gave else "",
            f"Its papers are dated from {dates[0]} to {dates[-1]}." if dates else "",
            f"The app could not start the exam with that: {why}" if why else f"Still missing: {_steps._join(need)}. The app has asked the person for it.",
            "When you know all of it from the person or from here, use start_exam: the app then puts in what it read.") if x))
    return False


def fill_held(talk, env) -> str:
    """the exam was just started in the chat: the document that waited goes in -> what the AI is told"""
    with talk.lock:
        doc, talk.held = talk.held, None
    try:
        return fill(talk, env, doc, {})
    except (End, Refused) as e:
        _sys(talk, str(e))
        return f"The document that waited was not put in: {e}"
    except Exception as e:
        T._fault(e)
        text = f"The rest of the {doc['what']} could not be finished. Give it again."
        _sys(talk, text)
        return text


# ---------------------------------------------------------------- what was read goes in
def fill(talk, env, doc, state) -> str:
    """a document that was read goes into the talk's exam, then its questions are asked -> the note for the AI"""
    s = T._exam_of(env, talk.exam)
    if s is None:
        raise End(T.GONE)
    with talk.lock:
        talk.progress = T.FILLING
    what, lines, model = doc["what"], doc["lines"], ((env.pub() or {}).get("model") or {})
    levels = [x for x in s.get("levels") or [] if isinstance(x, str)]
    m = _listread.match(doc["rows"], model, levels, {x["n"]: x["levels"] for x in lines if x["levels"]})
    rec = dict(what=what, settle=None, set={})
    entries = sorted([dict(e, sure=True) for e in m["plain"]] + [dict(e, sure=False) for e in m["other"]] + [dict(e, sure=e["plain"]) for e in m["lengths"]], key=lambda e: e["line"])
    have = _steps._finder(s.get("papers") or [])
    for e in entries:                                       # a paper of the exam keeps its length when the document gives none
        very = have(dict(e, paper=e.pop("wrote", e["paper"])))
        if very is not None:                                # the exam's own name of it: one that has "2" and "Paper 2" keeps them apart
            e["paper"] = very.get("paper") or ""
        e.update(rec=rec, no=None, minutes=e["minutes"] or (have(e) or {}).get("minutes"))
    dated = sum(1 for e in entries if e["date"])
    told = [_about(talk, env, doc, _whole(doc, model)), _times(talk, env, doc["about"], what)]
    kept = _carry(talk.wait, entries)
    try:
        got = _put(talk, env, [e for e in entries if e["sure"] and e["minutes"]], _in)
    except Refused as e:
        raise End(str(e)) from None
    state["put"] = got["n"]
    with talk.lock:
        talk.wait = kept + [e for e in entries if not (e["sure"] and e["minutes"])]
        talk.wishes += [dict(w) for w in doc["wishes"]]
    cannot = _wishes_in(talk, env, what)
    groups = _groups(talk.wait)
    text = _summary(got["n"], _lines(groups), sum(1 for u in m["unmatched"] if not u.get("again")))
    if groups:
        _open(talk, "words", text, kind="list", table=_table(groups), buttons=WORDS)
    else:
        with talk.lock:
            talk.add("list", text).update(list=None, left=[])
    _ask_change(talk)
    _ask_lengths(talk)
    if dated and (rec["set"] or any(e["rec"] is rec and e["date"] for e in talk.wait + talk.change)):
        _open(talk, "dates", f"The {what} has dates for {dated} of the {_n(len(entries), 'paper', 'papers')}. Are those settled, or may they move?", buttons=DATES, rec=rec)
    left = _not_used(talk, doc, m["unmatched"], {e["line"] for e in entries}, model)
    return " ".join(x for x in (_note(talk, what, got["n"], groups, cannot, left), got["changed"], *told) if x)


# ---------------------------------------------------------------- the words of the questions
def _groups(entries) -> list:
    """[(key, [entries])] of the entries that wait for a yes, one per paper as written: key = (line, level, words as written,
    paper words), so a line that gives two papers is two groups, each with its own date and start. In order"""
    out = {}
    for e in entries:
        if not e["sure"]:
            out.setdefault(_key(e), []).append(e)
    return list(out.items())


def _key(e) -> tuple:
    return e["line"], e["level"], e["written"], _steps._fold(e["paper"])


def _lines(groups) -> int:
    """how many lines the groups come from"""
    return len({k[0] for k, _ in groups})


def _read_as(es) -> str:
    return ", ".join(dict.fromkeys(e["subject"] for e in es))


def _written(e) -> str:
    return " ".join(x for x in (e["level"], e["written"], e["paper"]) if x)


def _table(groups):
    return dict(head=list(HEAD), rows=[[_written(es[0]), _read_as(es), _days.nice(es[0]["date"]) if es[0]["date"] else "", es[0]["start"] or ""] for _, es in groups])


def _summary(a, b, c) -> str:
    parts = [x for x in (a and ("1 paper is in." if a == 1 else f"{a} papers are in."),
                         b and ("1 line needs a yes." if b == 1 else f"{b} lines need a yes."),
                         c and ("1 line was not put in." if c == 1 else f"{c} lines were not put in.")) if x]
    return " ".join(parts) or "No paper was found in the list."


def _ask_change(talk):
    if talk.change:
        _open(talk, "change", "These papers are fixed at another time in the exam. Change them?", buttons=CHANGE,
              table=dict(head=list(CHANGE_HEAD), rows=[[_label(e), _at(*e["over"]), _at(e["date"], e["start"])] for e in talk.change]))


def _numbered(talk) -> dict:
    """number -> the entries of a paper that waits for its length; one seen for the first time gets the next number"""
    out, by = {}, {}
    for e in talk.wait:
        if not e["minutes"]:
            if e["no"] is None:
                if _key(e) not in by:
                    talk.count += 1
                    by[_key(e)] = talk.count
                e["no"] = by[_key(e)]
            out.setdefault(e["no"], []).append(e)
    return dict(sorted(out.items()))


def _ask_lengths(talk):
    """the question about the papers that still have no length, in place of the one before"""
    with talk.lock:
        some = [f"{no}. {_written(es[0])}" for no, es in _numbered(talk).items()]
        if not some and _asking(talk, "lengths")[0]:
            _close(talk, _asking(talk, "lengths")[0])
    if some:
        _open(talk, "lengths", f"This paper has no length: {some[0]}. How long is it?" if len(some) == 1 else
              f"These {len(some)} papers have no length:\n" + "\n".join(some) + "\nHow long is each?")


def _note(talk, what, a, groups, cannot, left) -> str:
    """what the AI is told: what went in and what is asked, never a line that was not used"""
    safe = lambda t: talk.names.out(t, "list")
    out = [f"The person gave a {what} of papers and the app read it."]
    if a:
        out.append(f"{_n(a, 'paper', 'papers')} in the timetable's own words went in at once, with Take it back.")
    if groups:
        out.append("These lines wait for the person's Yes, all or Not now in a table: " + "; ".join(
            f'line {k[0]} "{safe(_written(es[0]))}" read as {_read_as(es)}' for k, es in groups) + ".")
    if talk.change:
        out.append("These papers are fixed at another time in the exam, and wait for the person's Yes, change them or Leave them: " + "; ".join(
            f"{_label(e)}, now {_at(*e['over'])}, in the {what} {_at(e['date'], e['start'])}" for e in talk.change) + ".")
    some = _numbered(talk)
    if some:
        out.append("These papers have no length and wait for it, by number: " + "; ".join(f"{no} {safe(_written(es[0]))}" for no, es in some.items()) + ".")
    if _asking(talk, "dates")[0]:
        out.append(f"The app has asked the person whether the dates of the {what} are settled or may move.")
    if cannot:
        out.append(f"{_n(cannot, 'request', 'requests')} of the {what} the app cannot keep to by itself; the person was told.")
    if left:
        out.append(f"{_n(left, 'line was', 'lines were')} not used; the person is shown which.")
    return " ".join(out)


# ---------------------------------------------------------------- the answers
def _yes_words(talk, env, seen=None) -> tuple:
    """the lines that wait are read right: those with a length go in as one step -> (what was done, the checks or None, what it
    changed for the AI); Refused (and they still wait) when the step is refused"""
    with talk.lock:
        id, _ = _asking(talk, "words")
        if id is None:
            raise Refused(T.NO_LIST)
        mine = [e for e in talk.wait if not e["sure"]]
    ready = [e for e in mine if e["minutes"]]
    text = [""]
    def said(n):
        text[0] = f"Put {n} papers in the draft, as read above" if n != 1 else "Put 1 paper in the draft, as read above"
        return text[0]
    got = _put(talk, env, ready, said, seen)
    with talk.lock:
        _close(talk, id)
        for e in mine:
            e["sure"] = True
        talk.wait = [e for e in talk.wait if not e["minutes"]]
        if not text[0]:
            text[0] = ALREADY if ready else "Those papers go in when they have a length."
            talk.add("sys", text[0])
    _wishes_in(talk, env, "document")
    _ask_change(talk) if got["n"] else None
    return text[0], got["checks"], got["changed"]


def _no_words(talk) -> str:
    with talk.lock:
        _close(talk, _asking(talk, "words")[0])
        k = _lines(_groups(talk.wait))
        talk.wait = [e for e in talk.wait if e["sure"]]
        talk.add("sys", f"Left out: {_n(k, 'line', 'lines')} of the list.")
    _ask_lengths(talk) if _asking(talk, "lengths")[0] else None
    return f"The person said Not now to the list's table: its {_n(k, 'line was', 'lines were')} not put in."


def _change(talk, env, yes) -> str:
    with talk.lock:
        mine = list(talk.change)
    if not yes:
        _sys(talk, LEFT)
        said = "The person said Leave them: the fixed times stay as they are."
    else:
        got = _put(talk, env, mine, lambda n: f"Changed the time of {_n(n, 'paper', 'papers')}, as in the document", over=True)
        now = _steps._finder((T._exam_of(env, talk.exam) or {}).get("papers") or [])
        kept = [_label(e) for e in mine if (now(e) or {}).get("id") not in got["moved"]]
        said = " ".join(x for x in ("The person said Yes, change them.", got["changed"]) if x)
        if kept:
            text = f"Changed since you were asked, so {'it keeps its' if len(kept) == 1 else 'they keep their'} time: {'; '.join(kept)}."
            _sys(talk, text)
            said += " " + text
    with talk.lock:
        talk.change = []
        _close(talk, _asking(talk, "change")[0])
    return said


def asks_dates(talk) -> bool:
    with talk.lock:
        return _asking(talk, "dates")[0] is not None


def may_move(talk, env, move) -> str:
    """the answer about the document's dates, for the papers already in and for those that go in later -> what was done"""
    with talk.lock:
        id, a = _asking(talk, "dates")
    if id is None:
        raise Refused(NO_DATES)
    rec = a["rec"]
    if not move:
        text = SETTLED.format(what=rec["what"])
        _sys(talk, text)
    elif rec["set"]:
        try:
            text = _step(talk, env, "loosen", dict(items=rec["set"]))["text"]
        except Refused as e:
            if str(e) != _steps.MOVED_SINCE:
                raise
            text = str(e)
            _sys(talk, text)
    else:
        text = LATER
        _sys(talk, text)
    with talk.lock:
        rec["settle"] = "move" if move else "stay"
        _close(talk, id)
    return text


def give_lengths(talk, env, items, seen=None) -> dict:
    """items [{number, minutes}]: papers that wait get their length; those that need no yes go in as one step -> dict(text,
    checks or None)"""
    with talk.lock:
        waiting = _numbered(talk)
    if not waiting:
        raise Refused(NO_LENGTHS)
    whole = lambda v: isinstance(v, int) and not isinstance(v, bool)
    if not isinstance(items, list) or not items or not all(isinstance(d, dict) and set(d) == {"number", "minutes"} and whole(d["number"]) for d in items):
        raise Refused(_steps.WRONG)
    if len({d["number"] for d in items}) < len(items):
        raise Refused(_steps.ONCE)
    new = {}
    for d in items:
        if d["number"] not in waiting:
            raise Refused(f"No paper with the number {d['number']} is waiting for a length.")
        if not whole(d["minutes"]) or not 1 <= d["minutes"] <= 1440:
            raise Refused(f"Give {_written(waiting[d['number']][0])} a length in minutes.")
        for e in waiting[d["number"]]:
            new[id(e)] = d["minutes"]
    ready = [dict(e, minutes=new[id(e)]) for e in talk.wait if id(e) in new and e["sure"]]
    got = _put(talk, env, ready, lambda n: f"Put {_n(n, 'paper', 'papers')} in the draft, with the length you gave", seen)
    with talk.lock:
        for e in talk.wait:
            if id(e) in new:
                e["minutes"] = new[id(e)]
        talk.wait = [e for e in talk.wait if not (e["sure"] and e["minutes"])]
    _wishes_in(talk, env, "document")
    _ask_change(talk) if got["n"] else None
    _ask_lengths(talk)
    late = len(items) - len({e["no"] for e in ready})
    text = " ".join(x for x in (f"{_n(got['n'], 'paper', 'papers')} went in." if got["n"] else "", f"{_n(late, 'paper has its length and waits', 'papers have their length and wait')} for the yes to the table above." if late else "") if x)
    return dict(text=text, checks=got["checks"], changed=got["changed"])


def answer(talk, env, ask, said):
    """the button pressed under a question: "yes" the first one, "no" the second"""
    from plan import cards
    env.may()
    with talk.lock:
        if talk.closed:
            raise Refused(T.LOST)
        if talk.working or talk.busy:
            raise Refused(T.READING if talk.reading else T.WORKING)
        q = talk.asks[ask]["q"] if isinstance(ask, str) and ask in talk.asks else None
        if q not in ("words", "change", "dates", "settings", "make") or said not in ("yes", "no"):
            raise Refused(T.NOT_WAITING)
        talk.busy = True
    try:
        if q == "words" and said == "yes":
            text, _, changed = _yes_words(talk, env)
            note = " ".join(x for x in (f"The person said Yes, all to the list's table: {text.rstrip('.')}.", changed) if x)
        elif q == "words":
            note = _no_words(talk)
        elif q == "change":
            note = _change(talk, env, said == "yes")
        elif q in ("settings", "make"):
            note = cards.press(talk, env, ask, said == "yes")
        else:
            note = f"The person was asked whether the document's dates are settled, and pressed {DATES[said == 'no']}. {may_move(talk, env, said == 'no')}"
        with talk.lock:
            talk.notes.append(note)
            talk.used = T._now()
    finally:
        with talk.lock:
            talk.busy = False


# ---------------------------------------------------------------- the AI's tools for the table "As written / Read as"
def accept(talk, env, args, seen):
    """accept_list {said}: what Yes, all does, when the person said yes in their own words"""
    _, _, said = _ai.args_of("accept_list", args)
    if talk.waiting is None:
        return T.NO_LIST
    if not _steps._said_ok(talk, said):
        raise Refused(LIST_SAID)
    text, c, changed = _yes_words(talk, env, seen)
    out = dict(text=text, changed=changed) if changed else dict(text=text)
    return dict(out, checks=T._for_ai(c)) if c is not None else out


def correct(talk, env, args):
    """correct_list {line, subjects}: what a waiting line (and every waiting line of the same level and words) is read as"""
    line, subjects = (args.get("line"), args.get("subjects")) if isinstance(args, dict) else (None, None)
    if not isinstance(line, int) or isinstance(line, bool) or not isinstance(subjects, list) \
            or not all(isinstance(x, str) for x in subjects):
        raise Refused(_steps.WRONG)
    subjects = [talk.names.back(x).strip() for x in subjects]
    model = (env.pub() or {}).get("model")
    model = model if isinstance(model, dict) else {}
    with talk.lock:
        id, a = _asking(talk, "words")
        if id is None:
            return T.NO_LIST
        groups = _groups(talk.wait)
        words = {(k[1], _steps._fold(k[2])) for k, _ in groups if k[0] == line}     # every group of the line: its level and words
        if not words:
            raise Refused(f"Line {line} is not waiting for a yes.")
        if not subjects:
            raise Refused(NO_SUBJECTS)
        meant = {}                                          # level -> the subjects as that level publishes them
        for level in sorted({lv for lv, _ in words}):
            by_fold = {_steps._fold(x): x for x in _listread._subjects(model, level)}
            meant[level] = []
            for x in subjects:
                if _steps._fold(x) not in by_fold:
                    raise Refused(f"{level} has no subject called {_steps._short(x)}.")
                if by_fold[_steps._fold(x)] not in meant[level]:
                    meant[level].append(by_fold[_steps._fold(x)])
        out, changed = [e for e in talk.wait if e["sure"]], []
        for k, es in groups:
            if (k[1], _steps._fold(k[2])) not in words:
                out += es
                continue
            if str(k[0]) not in changed:
                changed.append(str(k[0]))
            mine = meant[k[1]]
            label = _written(es[0])[:_steps.LONGEST].strip() if len(mine) > 1 else ""
            out += [dict(es[0], subject=x, together=label) for x in mine]   # each paper from its own entry: none is lost
        talk.wait = out
        for l in talk.lines:
            if l["n"] == a["n"]:
                l["table"] = _table(_groups(out))
    which = f"Line {changed[0]} is" if len(changed) == 1 else f"Lines {_steps._join(changed)} are"
    return f"{which} now read as {', '.join(next(iter(meant.values())))}."
