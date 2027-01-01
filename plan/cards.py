"""The two cards of the planning chat that only a person's press carries out: a change of the exam settings, and Make. The AI asks for
a card (change_settings, offer_make) and the app shows it; the button under it, through docask.answer, does the rest. Nothing
here is done because of something the AI sent, whatever the person typed.

The exam settings are every exam's, so their step is never in the calendar's Undo: Take it back is at its line in the chat and puts
back each part that is still as the step left it."""
import secrets

from exams import settings as _settings
from exams import outcome as _outcome
from plan import facts as _facts
from plan import making as _making
from plan import steps as _steps
from plan import talk as T
from plan.steps import Refused

BUTTONS = dict(settings=("Change the settings", "Not now"), make=("Make seats and duties", "Not now"))
HEAD = ["What", "Now", "After"]
ASK = "Change the exam settings like this? They are for every exam, not only this one."
SHOWN = "The app shows the person what would change, with a button. Nothing is changed until they press it."
MAKE_SHOWN = "The app shows the person a button to make the seats and duties. Nothing is made until they press it."
KEPT, NOT_MADE_NOW = "The exam settings stay as they are.", "Seats and duties were not made."
SINCE = "The exam settings were changed since this was shown ({stamp}), so nothing was changed. Ask again to see it as it is now."
NOT_MADE = "No seats or duties are made yet."
NO_ROOM, NONE, GONE = "Not an exam room", "None", "No longer on the timetable"
LISTS = dict(chiefs="chiefs", backups="backups", left_out="never")                       # the AI's word -> the settings' own
LIST_WORDS = dict(chiefs="Chief invigilators", backups="Backup invigilators", never="Left out")
RULE_WORDS = dict(per_classroom="Invigilators per classroom", hall_per="Students for each hall invigilator", hall_chief="A chief invigilator in a hall",
                  arrive="Arrive before a paper, in minutes", stay="Stay after a paper, in minutes", max_per_day="Most duties a day", not_own_subject="Not their own subject")
ROOM_KEYS = ("name", "seats", "rows", "cols", "hall", "access")


# ---------------------------------------------------------------- what the AI asked for
def _list(v) -> list:
    if not isinstance(v, list) or not all(isinstance(x, str) and x.strip() for x in v) or len(v) > 300:
        raise Refused(_steps.WRONG)
    return [x.strip() for x in v]


def _wanted(args, pub) -> dict:
    """a change_settings input, every field of its kind -> dict(rooms {name: fields}, out [name], lists {key: (add, remove)}, rules)"""
    _steps._keys(args, ("rooms", "take_out_rooms", "chiefs", "backups", "left_out", "numbers"))
    names = [r["name"] for r in ((pub or {}).get("model") or {}).get("rooms") or []]
    room = lambda n: _steps._match(n, names) or n                       # an unknown one is refused by the settings' own check, by name
    rooms, lists = {}, {}
    given = args.get("rooms") or []
    if not isinstance(given, list):
        raise Refused(_steps.WRONG)
    for r in given:
        _steps._keys(r, ROOM_KEYS, ("name",))
        if not isinstance(r["name"], str):
            raise Refused(_steps.WRONG)
        rooms.setdefault(room(r["name"].strip()), {}).update({k: v for k, v in r.items() if k != "name" and v is not None})
    for word, key in LISTS.items():
        part = args.get(word)
        if part is not None:
            _steps._keys(part, ("add", "remove"))
            lists[key] = (_list(part.get("add") or []), _list(part.get("remove") or []))
    rules = args.get("numbers") or {}
    _steps._keys(rules, tuple(RULE_WORDS))
    rules = {k: None if k == "max_per_day" and v == 0 and not isinstance(v, bool) else v for k, v in rules.items() if v is not None}
    out = [room(x) for x in _list(args.get("take_out_rooms") or [])]
    if not (rooms or out or rules or any(a or b for a, b in lists.values())):
        raise Refused(_steps.NOTHING)
    return dict(rooms=rooms, out=out, lists=lists, rules=rules)


def _apply(s, want):
    """put what is wanted into the settings s, and nothing else"""
    for n, fields in want["rooms"].items():
        s["rooms"][n] = dict(s["rooms"].get(n) or dict(seats=None, rows=None, cols=None, hall=False, access=False, note=""), **fields)
    for n in want["out"]:
        if n not in s["rooms"]:
            raise Refused(f"{n} is not an exam room.")
        del s["rooms"][n]
    for key, (add, remove) in want["lists"].items():
        for n in remove:
            if n not in s[key]:
                raise Refused(f"{n} is not on that list.")
        s[key] = [n for n in s[key] if n not in remove] + [n for n in add if n not in s[key]]
    s["rules"].update(want["rules"])


# ---------------------------------------------------------------- what it changes, in parts
def _parts(before, after) -> dict:
    """{(kind, name): (before, after)}: a room, a person on a list, a number"""
    out = {}
    for n in list(after["rooms"]) + [n for n in before["rooms"] if n not in after["rooms"]]:
        if before["rooms"].get(n) != after["rooms"].get(n):
            out["rooms", n] = (before["rooms"].get(n), after["rooms"].get(n))
    for key in LIST_WORDS:
        for n in dict.fromkeys(after[key] + before[key]):
            if (n in before[key]) != (n in after[key]):
                out[key, n] = (n in before[key], n in after[key])
    for k in RULE_WORDS:
        if before["rules"][k] != after["rules"][k]:
            out["rules", k] = (before["rules"][k], after["rules"][k])
    return out


def _now(s, part):
    kind, n = part
    return s["rooms"].get(n) if kind == "rooms" else s["rules"][n] if kind == "rules" else n in s[kind]


def _put(s, part, value):
    kind, n = part
    if kind == "rules":
        s["rules"][n] = value
    elif kind == "rooms":
        s["rooms"].pop(n, None) if value is None else s["rooms"].update({n: dict(value)})
    elif value:
        s[kind].append(n)
    else:
        s[kind] = [x for x in s[kind] if x != n]


def _room_words(r) -> str:
    if r is None:
        return NO_ROOM
    return ", ".join(x for x in (f"{r['seats']} exam {'seat' if r['seats'] == 1 else 'seats'}", f"{r['rows']} rows of {r['cols']}" if r.get("rows") and r.get("cols") else "",
                                 "a hall" if r.get("hall") else "", "for access arrangements" if r.get("access") else "") if x)


def _rule_words(k, v) -> str:
    return "No limit" if v is None else ("Yes" if v else "No") if isinstance(v, bool) else str(v)


def _rows(before, after, parts) -> list:
    """the card's rows [What, Now, After], with the people and rooms a save drops because the timetable no longer has them"""
    rows = [[n, _room_words(a), _room_words(b)] for (k, n), (a, b) in parts.items() if k == "rooms"]
    for key, word in LIST_WORDS.items():
        on, off = [n for (k, n), (_, b) in parts.items() if k == key and b], [n for (k, n), (_, b) in parts.items() if k == key and not b]
        if on or off:
            had = len(before[key])
            rows.append([word, NONE if not had else before[key][0] if had == 1 else f"{had} people", ". ".join(x for x in (f"{_steps._join(on)} added" if on else "", f"{_steps._join(off)} taken out" if off else "") if x)])
    rows += [[RULE_WORDS[n], _rule_words(n, a), _rule_words(n, b)] for (k, n), (a, b) in parts.items() if k == "rules"]
    gone = list(before.get("missing") or []) + list(before.get("missing_rooms") or [])
    return rows + ([[GONE, ", ".join(gone), "Taken out"]] if gone else [])


def _labels(parts) -> list:
    return list(dict.fromkeys(n if k == "rooms" else RULE_WORDS[n] if k == "rules" else LIST_WORDS[k] for k, n in parts))


def _what(parts) -> str:
    """what a step changed, in a few words: for its line and the history"""
    w = _labels(parts)
    return ", ".join(w[:5]) + (f" and {len(w) - 5} more" if len(w) > 5 else "")


# ---------------------------------------------------------------- the AI's tools
def change_settings(talk, env, args, seen):
    """the card of a change of the exam settings; nothing is changed"""
    from plan import docask
    pub = env.pub()
    want = _wanted(args, pub)
    before, after = _steps._checked(lambda: _settings.preview(lambda s: _apply(s, want), pub))
    docask._open(talk, "settings", ASK, table=dict(head=list(HEAD), rows=_rows(before, after, _parts(before, after))), buttons=BUTTONS["settings"], rec=dict(want=want, rev=before["rev"]))
    return dict(text=SHOWN)


def offer_make(talk, env, args, seen):
    """the card of a Make, or what stands in its way, as the AI may see it; nothing is made"""
    from plan import docask
    _steps._keys(args, ())
    s = T._need_exam(talk, env)
    stops = _making.missing(env, s)
    if stops:
        out = dict(missing=[m["text"] for m in stops if m.get("kind") != "times"])
        if len(out["missing"]) < len(stops):                        # a point with the times: some are there only because of extra time
            out["checks"] = T._for_ai(T._checks(talk, env, seen) or {})
        return out if out["missing"] else dict(checks=out["checks"])
    timed = [p for p in s["papers"] if p.get("date") and p.get("start")]
    none = len(s["papers"]) - len(timed)
    text = f"Make seats and duties for {s['name']} now? " + ("1 paper has" if len(timed) == 1 else f"{len(timed)} papers have") + " a date and a time."
    if none:
        text += f" {none} {'has' if none == 1 else 'have'} none yet and {'gets' if none == 1 else 'get'} no seats."
    if s.get("made"):
        text += " What was made before is made again; what was chosen by hand stays."
    docask._open(talk, "make", text, buttons=BUTTONS["make"])
    return dict(text=MAKE_SHOWN)


def read_made(talk, env, args, seen):
    """what came out of the last Make, without anything that tells of extra time, readers or own rooms"""
    _steps._keys(args, ())
    s = T._need_exam(talk, env)
    return _outcome.for_ai(_outcome.of(env.pub(), env.cal(), s, env.settings())) if s.get("made") else NOT_MADE


DO = dict(change_settings=change_settings, offer_make=offer_make, read_made=read_made)


# ---------------------------------------------------------------- the person's press
def press(talk, env, ask, yes) -> str:
    """the button under one of the two cards, which is over whatever came of it -> the note for the AI"""
    from plan import docask
    with talk.lock:
        a = docask._close(talk, ask)
    return (_change if a["q"] == "settings" else _make)(talk, env, a["rec"], yes)


def _say(talk, text, kind="sys", **more):
    with talk.lock:
        talk.add(kind, text, **{k: v for k, v in more.items() if k in ("step", "undo")}).update({k: v for k, v in more.items() if k not in ("step", "undo")})


def _change(talk, env, rec, yes) -> str:
    if not yes:
        _say(talk, KEPT)
        return "The person said Not now to the change of the exam settings: they stay as they were."
    def fn(s):
        if s["rev"] != rec["rev"]:
            raise Refused(SINCE.format(stamp=_steps._stamp(s)))
        _apply(s, rec["want"])
    try:
        before, after = env.change_settings(fn, lambda b, a: f"Exam settings: {_what(_parts(b, a))} changed")
    except Refused as e:
        _say(talk, str(e))
        return "The person agreed to the change of the exam settings, and the app could not make it. The person was told why."   # the reason may name someone who has no code any more
    parts = _parts(before, after)
    text = f"Changed the exam settings: {_what(parts)}"
    step = dict(id=secrets.token_hex(8), action="settings", exam=None, text=text, parts=parts, can_undo=True, undone=False)
    with talk.lock:
        talk.steps[step["id"]] = step                       # not talk.keep: the settings are no change of this exam for the calendar's Undo
        talk.add("did", text, step=step["id"], undo=True).update(link=_facts.SETTINGS)
    return f"The person pressed the button and the app changed the exam settings: {_what(parts)}."


def _make(talk, env, rec, yes) -> str:
    if not yes:
        _say(talk, NOT_MADE_NOW)
        return "The person said Not now: seats and duties were not made."
    try:
        o = _making.make(env, talk.exam)
    except Refused as e:
        _say(talk, str(e))                                  # the whole sentence for the person; the AI asks again and is told its part
        return "The person pressed the button and the app could not make the seats and duties. Ask for the button again to see what is missing."
    _say(talk, "\n".join(["Seats and duties made."] + _outcome.lines(o)), kind="did", link=_making._link(dict(id=talk.exam), "schedule"))
    T.tell(talk.owner, talk.exam, _making.WORDS, but=talk)
    return "The person pressed the button and the app made the seats and duties. Read what came out before you say how it went."


def back(env, step) -> dict:
    """take a change of the settings back, part by part; what was changed since stays -> dict(text)"""
    if step["undone"]:
        raise Refused(_steps.TAKEN)
    parts, got = step["parts"], {}

    def fn(s):
        same = [k for k, (_, b) in parts.items() if _now(s, k) == b]
        stay = [k for k in parts if k not in same]
        why = f"{_steps._join(_labels(stay))} changed since ({_steps._stamp(s)})" if stay else ""
        if not same:
            raise Refused(f"Nothing was taken back: {why}.")
        for k in same:
            _put(s, k, parts[k][0])
        got.update(stay=stay, text=_steps.undo_text(step) + (f". {why}, so {'it stays as it is' if len(_labels(stay)) == 1 else 'they stay as they are'}" if stay else ""))
    env.change_settings(fn, lambda b, a: f"Exam settings: {got['text']}")
    step["parts"] = {k: v for k, v in parts.items() if k in got["stay"]}
    step["undone"] = not got["stay"]
    return dict(text=got["text"])
