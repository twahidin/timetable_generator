"""The practice stand-ins for the AI of the planning chat, chosen by TYPED_REQUEST_MODEL=mock: a reader of a list (read) and a
talk (mock_call). No AI, no network, and the same answer every time. plan/ai.py gives both out under its own name."""
import json, re


def _get(x, key, default=None):
    return x.get(key, default) if isinstance(x, dict) else getattr(x, key, default)


# ---------------------------------------------------------------- one piece of a list
def _fold(s) -> str:
    return " ".join(str(s).lower().split())


def read(text, facts) -> dict:
    """the practice reader: each numbered line "level, subject, paper, minutes, date, start" (commas, or " | " between cells) is a row"""
    subjects = (facts or {}).get("subjects") or {}
    rows = []
    for n, line in re.findall(r"(?m)^(\d+): (.*)$", text):
        f = [x.strip() for x in re.split(r" \| ?|,", line)]
        if not 4 <= len(f) <= 6 or _fold(f[0]) == "level":
            continue
        f += [""] * (6 - len(f))
        level, subject = f[0], f[1]
        named = next((v for k, v in subjects.items() if _fold(k) == _fold(level)), []) or []
        meant = [s for s in named if str(s).lower().startswith("math")] if _fold(subject) == "maths" else []
        rows.append(dict(line=int(n), level=level, subject=subject, paper=f[2], minutes=int(f[3]) if f[3].isdigit() else None,
                         date=f[4] or None, start=f[5] or None, end=None, all=False, subjects=meant))
    return dict(rows=rows)


# ---------------------------------------------------------------- the practice stand-in
PHRASES = ("plan an exam", "plan a common test", "<name>, <levels>, <first day> to <last day>", "whole day", "part of a day",
           "add <level>, <subject>, <paper>, <minutes>", "suggest <paper>", "<date> at <time>", "put <paper> on <date> at <time>",
           "keep as last time", "check")
MOCK_HELP = ('This is the practice helper. It understands: "plan an exam" or "plan a common test"; '
             '"<name>, <levels>, <first day> to <last day>"; "whole day"; "add <level>, <subject>, <paper>, <minutes>"; '
             '"suggest <paper>", then a time it offers; "put <paper> on <date> at <time>"; "keep as last time"; "check".')
ASK_WHAT = "Say its name, its levels and its first and last day, for example: Mid-Year 2027, Sec 3 and Sec 4, 2026-10-05 to 2026-10-09."
ASK_DAYS = "Does each level sit whole days, or only part of some days?"
WHOLE, PART = "Whole days", "Part of a day"
PART_HERE = 'In practice, part of a day is set on the exam page. Say "whole day" to go on.'
NEXT = 'Add a paper with "add <level>, <subject>, <paper>, <minutes>", or ask "suggest <paper>" for a time.'
NO_START = 'Start the exam first: say "plan an exam".'
_D, _T = r"(\d{4}-\d{2}-\d{2})", r"(\d{1,2}:\d{2})"


def _say(text):
    return dict(stop_reason="end_turn", content=[dict(type="text", text=text)], usage={})


def _texts(content) -> list:
    if isinstance(content, str):
        return [content]
    return [_get(b, "text") for b in content or [] if _get(b, "type") == "text" and isinstance(_get(b, "text"), str)]


def _decode(r):
    try:
        return json.loads(r)
    except (TypeError, ValueError):
        return r


def _then(*said) -> str:
    """sentences one after another: a full stop and a space between the app's words and the next"""
    out = ""
    for x in (str(x).strip() for x in said if x and str(x).strip()):
        out = (out + ("" if out[-1:] in (".", "!", "?", ":") else ".") + " " + x) if out else x
    return out


def _refused(r) -> bool:
    """a result that is the app's plain sentence (a refusal, or nothing to show), not what a step did"""
    return isinstance(_decode(r), str)


def _words(r, none="The app has done that.") -> str:
    """what the app said in a tool result: the result's own text, or the text of its lines"""
    r, found = _decode(r), []

    def walk(x):
        if isinstance(x, dict):
            for k, v in x.items():
                found.append(v) if k == "text" and isinstance(v, str) else walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    if isinstance(r, str):
        return r
    walk(r)
    return _then(*found)[:600] or none


def _dicts_in(x) -> list:
    out = []
    if isinstance(x, dict):
        out.append(x)
        for v in x.values():
            out += _dicts_in(v)
    elif isinstance(x, list):
        for v in x:
            out += _dicts_in(v)
    return out


def _paper_id(result, label):
    """the id of the paper of a read_exam result whose label (or level, subject and paper) is the label given"""
    for d in _dicts_in(_decode(result)):
        own = d.get("label") or " ".join(str(d.get(k) or "").strip() for k in ("level", "subject", "paper") if d.get(k))
        if isinstance(d.get("id"), str) and _fold(own) == _fold(label):
            return d["id"]
    return None


def _weekdays(start, end) -> list:
    import datetime
    try:
        a, b = datetime.date.fromisoformat(start), datetime.date.fromisoformat(end)
    except (TypeError, ValueError):
        return []
    out = [a + datetime.timedelta(n) for n in range(min((b - a).days + 1, 31))]
    return [d.isoformat() for d in out if d.weekday() < 5]


def mock_call(messages, stop=None, deadline=None):
    """The practice stand-in: a call like any other, with no AI. It reads only messages (the person's last text and the tool
    results after it) and is the same every time. Its phrases:
      "plan an exam" or "plan a common test": asks for the name, levels and dates;
      "<name>, <levels>, <first day> to <last day>" (levels joined by "and"; days as YYYY-MM-DD): start_exam, then
        offer_answers ("Whole days", "Part of a day") and the question;
      "whole day" (or "whole days"): set_days, every weekday of the exam a whole day;
      "part of a day": says it is set on the exam page in practice;
      "add <level>, <subject>, <paper>, <minutes>": set_papers;
      "suggest <paper>": read_exam, offer_slots, then offer_answers with the offers as "<date> at <time>" and says them;
      "<date> at <time>" (a pressed offer): pick_suggested for the paper last offered;
      "put <paper> on <date> at <time>": read_exam, then set_times with said = the person's own text;
      "keep as last time": keep_last;
      "check": read_checks, and says what came back.
    Anything else gets MOCK_HELP. After an action it says the app's own words, a full stop between them and its next
    sentence; after a refused one only the app's sentence; it never calls an exam clear."""
    msgs = [m for m in messages or [] if isinstance(m, dict)]
    at = max((i for i, m in enumerate(msgs) if m.get("role") == "user" and _texts(m.get("content"))), default=None)
    if at is None:
        return _say(MOCK_HELP)
    said = " ".join(_texts(msgs[at]["content"])).strip()
    w = _fold(said).rstrip(".")
    uses, results, n = [], {}, 0
    for i, m in enumerate(msgs):
        for b in m.get("content") if isinstance(m.get("content"), list) else []:
            if _get(b, "type") == "tool_use":
                n += 1
                if i > at:
                    uses.append(b)
            if _get(b, "type") == "tool_result":
                results[_get(b, "tool_use_id")] = _get(b, "content")
    done = [(_get(b, "name"), _get(b, "input"), results.get(_get(b, "id"))) for b in uses]
    names = [d[0] for d in done]

    def use(tool, **args):
        return dict(stop_reason="tool_use", content=[dict(type="tool_use", id=f"mock{n + 1}", name=tool, input=args)], usage={})

    def act(tool, then=None, **args):
        """one action, then its words (and then, unless the app refused it)"""
        if not done:
            return use(tool, **args)
        return _say(_words(done[0][2]) if _refused(done[0][2]) else _then(_words(done[0][2]), then))

    def earlier(name):
        return [_get(b, "input") for m in msgs for b in (m.get("content") if isinstance(m.get("content"), list) else [])
                if _get(b, "type") == "tool_use" and _get(b, "name") == name and isinstance(_get(b, "input"), dict)]

    if w in ("plan an exam", "plan a common test"):
        return _say(ASK_WHAT)
    m = re.fullmatch(r"(.+?),\s*(.+?),\s*" + _D + r"\s+to\s+" + _D, said.strip().rstrip("."))
    if m:
        if not done:
            test = any(_fold(t).rstrip(".") == "plan a common test" for x in msgs if x.get("role") == "user" for t in _texts(x.get("content")))
            levels = [x for x in re.split(r"\s+and\s+|\s*/\s*", m.group(2).strip()) if x]
            return use("start_exam", kind="test" if test else "exam", name=m.group(1).strip(), levels=levels, classes=[],
                       start=m.group(3), end=m.group(4))
        if _refused(done[0][2]):
            return _say(_words(done[0][2]))
        if names == ["start_exam"]:
            return use("offer_answers", answers=[WHOLE, PART])
        return _say(_then(_words(done[0][2]), ASK_DAYS))
    if w in ("whole day", "whole days"):
        dates = [(x.get("start"), x.get("end")) for x in earlier("start_exam") + earlier("set_basics") if x.get("start") and x.get("end")]
        if not dates:
            return _say(NO_START)
        days = [dict(date=d, levels=None, whole=True, start=None, end=None) for d in _weekdays(*dates[-1])]
        return act("set_days", NEXT, days=days)
    if w == "part of a day":
        return _say(PART_HERE)
    m = re.fullmatch(r"add\s+([^,]+),\s*([^,]+),\s*([^,]*),\s*(\d+)(?:\s*minutes)?", said.strip().rstrip("."), re.I)
    if m:
        return act("set_papers", NEXT, add=[dict(level=m.group(1).strip(), subject=m.group(2).strip(), paper=m.group(3).strip() or None,
                                                 minutes=int(m.group(4)), who=None, together=None)], change=[], remove=[])
    m = re.fullmatch(r"suggest\s+(.+)", said.strip().rstrip("."), re.I)
    if m:
        label = m.group(1).strip()
        if not done:
            return use("read_exam")
        pid = _paper_id(done[0][2], label)
        if pid is None:
            return _say(f"There is no paper called {label} in this exam.")
        if names == ["read_exam"]:
            return use("offer_slots", paper=pid)
        offers = [f"{d['date']} at {d['start']}" for d in _dicts_in(_decode(done[1][2]))
                  if isinstance(d.get("date"), str) and isinstance(d.get("start"), str)][:4]
        if not offers:
            return _say(f"The app offers no time for {label} just now.")
        if names == ["read_exam", "offer_slots"]:
            return use("offer_answers", answers=offers)
        return _say(f"The app offers {', '.join(offers)} for {label}. Press one to use it.")
    m = re.fullmatch(_D + r"\s+at\s+" + _T, w)
    if m:
        offered = earlier("offer_slots")
        if not offered:
            return _say('Ask "suggest <paper>" first.')
        return act("pick_suggested", None, id=offered[-1].get("paper"), date=m.group(1), start=m.group(2))
    m = re.fullmatch(r"put\s+(.+?)\s+on\s+" + _D + r"\s+at\s+" + _T, said.strip().rstrip("."), re.I)
    if m:
        if not done:
            return use("read_exam")
        pid = _paper_id(done[0][2], m.group(1))
        if pid is None:
            return _say(f"There is no paper called {m.group(1)} in this exam.")
        if names == ["read_exam"]:
            return use("set_times", items=[dict(id=pid, date=m.group(2), start=m.group(3))], said=said)
        return _say(_words(done[1][2]))
    if w == "keep as last time":
        return act("keep_last")
    if w == "check":
        if not done:
            return use("read_checks")
        said = _words(done[0][2], none="")
        return _say("The app's checks say: " + said if said else "The app's check found nothing to fix.")
    return _say(MOCK_HELP)
