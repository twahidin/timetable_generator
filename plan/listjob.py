"""A rough exam document or an agreed list of papers, read inside a talk. The person pastes it or gives a file; a job of its own
(a thread, at most 5 minutes, one answer of the hour) reads it: by itself when the file is in the app's own layout, else in
pieces through the AI reader, three at a time, with names made codes first. Nothing is put in before every piece is read.
With an exam in the talk, plan/docask.py then puts it in and asks what is left to ask. With none, the exam is started when the
document says what it is; else what was read waits in the talk (held) until the person has said the rest.

The raw file lives only in the job's own variables: it is never a line, never in the talk's messages, never logged. Of what was
not used, the person is shown the words and the AI is told how many lines. The talk's working, its slot and its lock are
kept as plan/talk.py keeps them for an answer: working ends and the slot is given back whatever happens."""
import logging
import queue
import re
import threading
import time

from plan import ai as _ai
from plan import docask as _docask
from plan import docgrid as _docgrid
from plan import docchild as _docchild
from plan import docread as _docread
from plan import listread as _listread
from plan import talk as T
from plan.docput import End, _n
from plan.steps import Refused

AT_ONCE, JOIN = 3, 5.0                              # pieces read at the same time; seconds to wait for them to end after a stop
STOPPED = "Stopped. Nothing of the {what} was put in."
TOO_LONG = "Reading the {what} took too long, so it stopped. Nothing of it was put in."
ASIDE = "The document before this one was still waiting for its exam, so it was not put in. Give it again if you need it."
log = logging.getLogger("plan_read")                # how long each piece took and how many lines it had: nothing else of it


def _shown(filename) -> str:
    name = str(filename or "").replace("\\", "/").rsplit("/", 1)[-1].strip()
    return name[:120] or "with no name"


def _mended(names, blocks) -> list:
    """the blocks of a document with the words of names that a narrow column cut whole again, and every letter that is only a
    font's code as "?": no name can be found in such letters, and who reads them could work it out"""
    fix = lambda x: dict(x, text=names.mend(_docchild.CODE.sub("?", x["text"])))
    return [dict(b, rows=[[c and fix(c) for c in row] for row in b["rows"]]) if "rows" in b else dict(b, text=_docchild.CODE.sub("?", b["text"])) for b in blocks]


def _hidden(names, lines) -> list:
    """the lines as they may be sent: names made codes before a line gets its number or is cut into pieces, for a name can be
    broken over two of them"""
    said, last = [], ""
    for x in lines:
        said += [x["heading"]] if x["heading"] and x["heading"] != last else []
        said.append(x["text"])
        last = x["heading"]
    safe, last, out = iter(names.across(said)), "", []
    heading = ""
    for x in lines:
        if x["heading"] != last:
            heading, last = next(safe) if x["heading"] else "", x["heading"]
        out.append(dict(x, text=next(safe), heading=heading))
    return out


def _pasted(text) -> list:
    return [dict(text=l) for l in text.split("\n")]


# ---------------------------------------------------------------- the person gives a document
def _free(talk):
    """(under the talk's lock) Refused unless a document may start now"""
    if talk.closed:
        raise Refused(T.LOST)
    if talk.working or talk.busy:
        raise Refused(T.READING if talk.reading else T.WORKING)
    if talk.blocked():
        raise Refused(talk.blocked())
    if sum(l["kind"] == "me" for l in talk.lines) >= T.LIMITS["messages"]:
        raise Refused(T.LONG)


def paste(talk, env, text=None, filename=None, data=None, call=None):
    """a pasted text, or a file (filename, data) -> the job starts on its own thread and paste returns at once. Checked in
    this order: the right, the exam when there is one, the talk is free, no table waits, the text's or the file's limits. A
    PDF is opened by the job (it can take a while); what is wrong with any other file is said here"""
    env.may()
    if talk.exam and T._exam_of(env, talk.exam) is None:
        raise Refused(T.GONE)
    with talk.lock:
        _free(talk)
    given = dict(what="list" if data is None and filename is None else "document", blocks=None, rows=None, file=None)
    if given["what"] == "document":
        if _docread.check(filename, data) == "pdf":
            given["file"] = (filename, data)
        else:
            given["blocks"] = _docread.read(filename, data)["blocks"]       # its own sentences: too big, too long
            if _docgrid.lines(given["blocks"], []):
                given["rows"] = _listread.own_layout(filename, data)        # the app's own layout: read here, no AI and no slot of it
        said = f"Gave the file {_shown(filename)}."
    else:
        if not isinstance(text, str) or not text.strip():
            raise Refused(T.EMPTY_LIST)
        if len(text) > T.LIMITS["list"]:
            raise Refused(_listread.LONG_LIST)
        given["blocks"] = _pasted(text)
        said = f"Pasted a list of {_n(sum(1 for l in text.split(chr(10)) if l.strip()), 'line', 'lines')}."
    if given["file"] is None and not _docgrid.lines(given["blocks"], []):
        raise Refused(T.EMPTY_LIST)
    with talk.lock:
        _free(talk)                                         # again: another tab may have started something meanwhile
        stamp = T._take() if given["rows"] is None else None
        halt = threading.Event()
        talk.working, talk.reading, talk.halt = True, True, halt
        talk.progress = f"Opening the {given['what']}"
        deadline = time.monotonic() + T.LIMITS["list_job"]
        try:
            talk.thread = threading.Thread(target=_job, args=(talk, env, halt, deadline, stamp, given, call), daemon=True)
            talk.thread.start()
        except BaseException:
            talk.working, talk.reading, talk.progress = False, False, ""
            if stamp is not None:
                T._give(stamp, used=False)
            raise
        talk.add("me", said)                                # the document's own text is never this line
        talk.used = T._now()


# ---------------------------------------------------------------- the job
def _job(talk, env, halt, deadline, stamp, given, call):
    """the thread of one document: open, read, put in; working ends and the slot is given back whatever happens"""
    state, what = dict(used=False, put=None), given["what"]
    try:
        try:
            _run(talk, env, halt, deadline, given, call, state)
        except (End, Refused) as e:
            with talk.lock:
                talk.add("sys", str(e))
                talk.notes.append(f"The person gave a {what} of papers. {str(e)}")
        except Exception as e:
            T._fault(e)
            n = state["put"]
            with talk.lock:
                if n is None:
                    talk.add("sys", _failed(what))
                    return
                are = "1 paper is in" if n == 1 else f"{n} papers are in"
                talk.add("sys", f"The rest of the {what} could not be finished. {are}; the other lines were not put in: give them again.")
                talk.notes.append(f"The person gave a {what} of papers. {_n(n, 'paper', 'papers')} in the timetable's own words "
                                  f"went in at once, with Take it back. The rest of the {what} could not be finished, so its other "
                                  "lines were not put in.")
    finally:
        given.clear()                                       # the raw file and its rows are gone with the job
        try:
            if stamp is not None:
                T._give(stamp, state["used"])
        finally:
            with talk.lock:
                talk.working, talk.reading, talk.progress, talk.used = False, False, "", T._now()


def _failed(what) -> str:
    return _ai.READ_FAILED.replace("list", what)


def _over(halt, deadline, what):
    if halt.is_set():
        raise End(STOPPED.format(what=what))
    if time.monotonic() >= deadline:
        raise End(TOO_LONG.format(what=what))


def _run(talk, env, halt, deadline, given, call, state):
    what, s = given["what"], None
    T.renew(talk, env)                                      # a person added since the last message is hidden too
    if talk.exam:
        s = T._exam_of(env, talk.exam)
        if s is None:
            raise End(T.GONE)
    if given["file"]:
        try:
            got = _docread.read(*given["file"], stop=halt)
        except Refused:
            _over(halt, deadline, what)
            raise
        given["file"], given["blocks"] = None, got["blocks"]
        for x in got["notes"]:
            with talk.lock:
                talk.add("sys", x)
    model = (env.pub() or {}).get("model")
    model = model if isinstance(model, dict) else {}
    published = [x for x in model.get("levels") or [] if isinstance(x, str)]
    doc = dict(what=what, rows=given["rows"], about={}, wishes=[], lines=[])
    if doc["rows"] is None:
        doc["lines"] = _docgrid.lines(_mended(talk.names, given["blocks"]), published)
        given["blocks"] = None
        if not doc["lines"]:
            raise End(T.EMPTY_LIST)
        levels = published if s is None else [x for x in s.get("levels") or [] if isinstance(x, str)]
        year = str(s.get("start") or "")[:4] if s else ""
        facts = dict(levels=levels, subjects={lv: sorted(_listread._subjects(model, lv)) for lv in levels},
                     year=int(year) if year.isdigit() else _docgrid.year_of(doc["lines"], env.today()))
        doc.update(_read(talk, env, halt, deadline, doc["lines"], facts, call, what, state))
        sure = _docgrid.level_of_rows(doc["lines"], published, [] if s is None else levels)
        for r in doc["rows"]:                               # a level written once at the top, or the exam's only one, holds for the rows under it
            if r["level"].strip() == "":
                r["level"] = sure.get(r["line"], "")
    _over(halt, deadline, what)
    if s is None:
        with talk.lock:
            aside, talk.held = talk.held is not None, None
            if aside:
                talk.add("sys", ASIDE)
        if not _docask.start(talk, env, doc):
            return
    note = _docask.fill(talk, env, doc, state)
    with talk.lock:
        talk.notes.append(note)


def _read(talk, env, halt, deadline, lines, facts, call, what, state) -> dict:
    """dict(rows, about, wishes) of every piece, names back; at most three pieces are read at once, and when one fails, or the
    person stops, no other is sent and the rest are ended. Nothing is put in here"""
    names, total = talk.names, _n(len(lines), "line", "lines")
    facts = names.scrub(facts, "app")
    todo = list(enumerate(_docgrid.pieces(_hidden(names, lines))))
    numbers = [{int(n) for n in re.findall(r"(?m)^(\d+): ", piece)} for _, piece in todo]
    got, done, running, threads = {}, queue.Queue(), 0, []
    quit_, count = threading.Event(), sum(1 for x in lines if x["why"])

    def one(k, text):
        began = time.monotonic()
        try:
            r = _ai.read_piece(text, facts, call=call, stop=quit_, deadline=deadline)
            log.warning("read %s in %.1f s", _n(len(numbers[k]), "line", "lines"), time.monotonic() - began)
        except Exception as e:                              # ReadFailed, whose text is a plain sentence
            r = e
        done.put((k, r))

    def say():
        with talk.lock:
            talk.progress = f"Reading the {what}: {count} of {total}"
    say()
    try:
        while todo or running:
            _over(halt, deadline, what)
            while todo and running < AT_ONCE:
                env.may()                                   # a right that ended sends nothing more
                k, piece = todo.pop(0)
                state["used"] = True
                threads.append(threading.Thread(target=one, args=(k, names.out(piece, "list")), daemon=True))
                threads[-1].start()
                running += 1
            try:
                k, r = done.get(timeout=.1)
            except queue.Empty:
                continue
            running -= 1
            if isinstance(r, Exception):
                _over(halt, deadline, what)
                raise End(_failed(what)) from None
            got[k] = r
            count += len(numbers[k])
            say()
    finally:
        quit_.set()
        end = time.monotonic() + JOIN
        for th in threads:
            th.join(max(0, end - time.monotonic()))
    out = dict(rows=[], about={}, wishes=[])
    for k in sorted(got):
        r = T._back(names, got[k])
        for part in ("rows", "wishes"):                     # a line the piece did not have was made up: its own line is then "not used"
            out[part] += [x for x in r[part] if x["line"] in numbers[k]]
        about = dict(r["about"], lines=[n for n in r["about"]["lines"] if n in numbers[k]])
        for key, v in about.items():
            if isinstance(v, list):
                out["about"][key] = list(dict.fromkeys((out["about"].get(key) or []) + v))
            else:
                out["about"][key] = out["about"].get(key) or v
    return out
