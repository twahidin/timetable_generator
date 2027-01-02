"""The practice stand-in for the AI of the chat beside the special timetable planner: no AI, the same every time. Its phrases:
  "<name>, <levels>, <start> to <end>" and then maybe ", <room>" or ", own classrooms": put_activities on the first date, or on "<YYYY-MM-DD>: <the same>";
  "dismissal, <levels>, <start>": the same way;
  "move <name> to <start>": read_planner, then change_activities;
  "take out <name>": read_planner, then remove_activities;
  "check": read_planner, and says the clashes;
  a document: each of its lines "<levels> | <start> to <end> | <name>" goes in on the first date.
Levels are joined by "and"; anything else gets HELP."""
import re

from plan.mock import _D, _T, _decode, _fold, _get, _say, _texts

HELP = ('In practice, say one of: "Hall talk, Sec 1 and Sec 2, 08:00 to 09:00, Hall"; "Class time, Sec 1, 09:00 to 10:00, own classrooms"; "dismissal, Sec 1, 13:00"; '
        '"move Hall talk to 09:00"; "take out Hall talk"; "check". Or give a programme.')
LINE = re.compile(r"(?m)^(\d+): (.+) \| (\d\d:\d\d) to (\d\d:\d\d) \| (.+)$")


def _words(r) -> str:
    """what the app said of a change, in sentences"""
    r = _decode(r)
    if not isinstance(r, dict):
        return str(r)
    n = len(r.get("done") or [])
    return " ".join([f"The app did {n} {'change' if n == 1 else 'changes'}."] * bool(n) + [*(r.get("not_done") or []), *(r.get("notes") or []), *[f"A clash: {x}" for x in r.get("clashes") or []]])


def mock_call(messages, stop=None, deadline=None):
    msgs = [m for m in messages or [] if isinstance(m, dict)]
    at = max((i for i, m in enumerate(msgs) if m.get("role") == "user" and _texts(m.get("content"))), default=None)
    if at is None:
        return _say(HELP)
    said = " ".join(_texts(msgs[at]["content"])).strip()
    uses, results, n = [], {}, 0
    for i, m in enumerate(msgs):
        for b in m.get("content") if isinstance(m.get("content"), list) else []:
            if _get(b, "type") == "tool_use":
                n += 1
                uses += [b] if i > at else []
            if _get(b, "type") == "tool_result":
                results[_get(b, "tool_use_id")] = _get(b, "content")
    done = [results.get(_get(b, "id")) for b in uses]

    def use(tool, **args):
        return dict(stop_reason="tool_use", content=[dict(type="tool_use", id=f"mock{n + 1}", name=tool, input=args)], usage={})
    day = re.match(_D + r": ", said)
    w = (said[day.end():] if day else said).rstrip(".")
    levels = lambda text: [x.strip() for x in re.split(r"\s+and\s+|,", text) if x.strip()]
    item = lambda date, name, who, start, end="", place="", kind="lesson", lines=(): dict(
        name=name.strip(), kind=kind, dates=[date], start=start, end=end, levels=levels(who), classes=[], places=[place.strip()] if place and _fold(place) != "own classrooms" else [],
        own_classrooms=_fold(place or "") == "own classrooms", class_parents=False, lines=list(lines))
    talk = re.fullmatch(r"([^,]+),\s*([^,]+),\s*" + _T + r" to " + _T + r"(?:,\s*(.+))?", w)
    home = re.fullmatch(r"dismissal,\s*([^,]+),\s*" + _T, w, re.I)
    move = re.fullmatch(r"move (.+) to " + _T, w, re.I)
    out = re.fullmatch(r"take out (.+)", w, re.I)
    doc = LINE.findall(said)
    if not (talk or home or move or out or doc or _fold(w) == "check"):
        return _say(HELP)
    if not done:
        return use("read_planner", dates=[])
    days = _decode(done[0])
    if not isinstance(days, dict):
        return _say(str(days))
    if _fold(w) == "check":
        return _say(" ".join(f"A clash: {x}" for x in days["clashes"]) or "The app found no clash.")
    if len(done) > 1:
        return _say(_words(done[1]))
    first = day.group(1) if day else days["dates"][0]["date"]
    if doc:
        return use("put_activities", items=[item(first, name, who, a, b, lines=[int(k)]) for k, who, a, b, name in doc])
    if talk:
        return use("put_activities", items=[item(first, *talk.groups())])
    if home:
        return use("put_activities", items=[item(first, "", home.group(1), home.group(2), kind="dismissal")])
    name = _fold((move or out).group(1))
    found = next((dict(date=d["date"], id=a["id"]) for d in days["dates"] for a in d["activities"] if _fold(a["name"]) == name), None)
    if not found:
        return _say(f"There is nothing called {(move or out).group(1)} on the days.")
    return use("change_activities", items=[dict(found, start=move.group(2))]) if move else use("remove_activities", items=[found])
