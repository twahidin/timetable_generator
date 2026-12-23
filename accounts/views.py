"""My views: the timetable views a person keeps, as `views` on their record. Nothing here writes: rename changes the data of
a people.update it is called inside. people.py reads this module, so this one never reads people.py"""
import hashlib, json, re

MOST = 4
NAMES = ("teachers", "added")              # the lists that hold teachers' names
LISTS = NAMES + ("levels", "classes")
KEYS = ("name", "dept", "rows", "week") + LISTS
FOUR = f"You can keep {MOST} views."
NAME = "Give the view a name of 1 to 30 characters."
UNREADABLE = "That view could not be read."
CHANGED = "Your views were changed somewhere else."
HALF = re.compile("[\ud800-\udfff]")     # half an emoji: a file cannot hold it

class Changed(Exception):
    """raised inside a people.update to write nothing: the list to be saved over is not the one that was read"""

def stamp(who, kept):
    """what a page sends back with a save, so that it is saved only over the list it was read from: a part for the person, the
    same whatever they keep, "-", and a part for the person and their views. who: a text that stands for the person, not their name"""
    return "-".join(hashlib.sha256(json.dumps(x).encode()).hexdigest()[:32] for x in ([who], [who, kept]))

def _text(v, most=300):
    return isinstance(v, str) and len(v) <= most and not HALF.search(v)

def _why(v):
    """why one view is refused, None when it is not. An unknown key is no reason"""
    if not (isinstance(v, dict) and all(k in v for k in KEYS) and _text(v["name"]) and _text(v["dept"]) and _text(v["week"], 80)
            and v["rows"] in ("teacher", "class") and all(isinstance(v[k], list) and len(v[k]) <= 300 and all(map(_text, v[k])) for k in LISTS)):
        return UNREADABLE
    return None if 1 <= len(v["name"].strip()) <= 30 else NAME

def check(got):
    """why a sent list of views is refused, None when it may be kept (as clean gives it)"""
    if not isinstance(got, list): return UNREADABLE
    if len(got) > MOST: return FOUR
    return next((why for why in map(_why, got) if why), None)

def clean(got):
    """the readable views of a sent or stored list, at most MOST, each with exactly the known keys and its name trimmed"""
    return [{k: v[k].strip() if k == "name" else list(v[k]) if k in LISTS else v[k] for k in KEYS}
            for v in (got if isinstance(got, list) else []) if _why(v) is None][:MOST]

def rename(data, moves):
    """inside a people.update: each old teacher name in anyone's views becomes the new one (moves: {old: new}), no name twice
    in a view -> how many records changed. A record that holds none of the old names is left as it is stored, and so is a name
    whose new one a view cannot hold"""
    n, moves = 0, {old: new for old, new in moves.items() if _text(new)}
    for r in data["people"].values():
        if not isinstance(r, dict): continue
        kept = clean(r.get("views"))
        hit = [v for v in kept if any(x in moves for k in NAMES for x in v[k])]
        for v in hit:
            ticked, added = (list(dict.fromkeys(moves.get(x, x) for x in v[k])) for k in NAMES)
            v.update(teachers=ticked, added=[x for x in added if x not in ticked])
        if hit: r["views"] = kept; n += 1
    return n
