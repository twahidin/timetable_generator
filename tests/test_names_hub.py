"""Plain-assert tests of how student names are read from the hub (student_names.fetch and the copy it fills):
.venv/bin/python tests/test_names_hub.py
No test talks to the hub: student_names._ask is replaced. Made-up names only."""
import contextlib, io, json, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
for k in ("HUB_API_URL", "HUB_API_KEY"): os.environ.pop(k, None)
import student_names as N  # noqa: E402

HUB, KEY = "https://hub-zyxw.invalid", "Key-Zyxwvqponm-Zyxwvqponm-1"
ASK = N._ask
COUNT = 0
def t(f):
    global COUNT
    os.environ.update(HUB_API_URL=HUB + "/", HUB_API_KEY=KEY); N._reset(); N._ask = ASK
    f(); COUNT += 1
    return f

def answers(code, body):
    """the hub answers every call with this; the calls made are kept"""
    calls = []
    def ask(url, k): calls.append((url, k)); return code, body if isinstance(body, bytes) else json.dumps(body).encode()
    N._ask = ask
    return calls

def problem():
    try: N.fetch()
    except N.Problem as p: return str(p)
    raise AssertionError("no Problem")

@t
def the_hub_is_asked_once_with_the_key_at_the_names_address():
    calls = answers(200, {"students": [{"id": "ct260001", "name": "Kim Zyx"}, {"id": "ct260002", "name": "Ann Bee"}, "junk", {"name": "No Id"}]})
    assert N.fetch() == [["Student ID", "Name"], ["ct260001", "Kim Zyx"], ["ct260002", "Ann Bee"], ["", "No Id"]]
    assert calls == [(HUB + "/timetable-app/student-names", KEY)], calls

@t
def a_username_in_small_letters_names_a_student_id_in_capitals():
    answers(200, {"students": [{"id": "ct260001", "name": "Kim Zyx"}, {"id": "CT 260001", "name": "The Same Again"}, {"id": "ct260002", "name": "Ann Bee"}]})
    st = N.refresh()
    assert st["names"] == 2 and st["twice"] == 1 and st["error"] is None, st
    names = N.get()
    assert names.get("CT260001") == "Kim Zyx" and names["ct 260001"] == "Kim Zyx" and "Ct260002" in names and names.get("CT260009") is None
    assert names.get(None) is None and None not in names
    assert N.name("CT260001") == "Kim Zyx" and N.name("CT260009") == "CT260009"
    assert N.as_dict(["CT260001", "CT260009"]) == {"CT260001": "Kim Zyx"}                       # keyed as the site wrote the ID
    assert N.join({"students": [{"id": "CT260002"}, {"id": "X1"}]})["students"] == [{"id": "CT260002", "name": "Ann Bee"}, {"id": "X1", "name": "X1"}]
    assert N.status(["CT260001", " ct260002", "X1"])["missing"] == 1
    try: names["CT260001"] = "x"
    except TypeError: pass
    else: raise AssertionError("the copy can be changed")

@t
def each_refusal_is_a_fixed_sentence_and_never_the_key_or_the_address():
    for code, say in ((401, N.KEY_REFUSED), (403, N.KEY_REFUSED), (503, N.NOT_CONNECTED), (404, N.NOT_FOUND), (500, N.UNREACHABLE), (302, N.UNREACHABLE)):
        answers(code, b""); assert problem() == say, (code, problem())
    for body in (b"<html>" + KEY.encode(), {"students": "x"}, {"other": []}, b"x" * (N.MOST + 1)):
        answers(200, body); assert problem() == N.BAD_ANSWER, body[:20]
    def down(url, k): raise OSError(KEY + HUB)
    N._ask = down; assert problem() == N.UNREACHABLE
    with contextlib.redirect_stderr(io.StringIO()) as err: st = N.refresh()
    assert st["error"] == N.UNREACHABLE and st["names"] == 0 and KEY not in json.dumps(st) + err.getvalue() and HUB not in json.dumps(st) + err.getvalue()

@t
def without_the_address_or_a_long_enough_key_nothing_is_asked():
    def never(url, k): raise AssertionError("asked")
    for env in (dict(HUB_API_URL="", HUB_API_KEY=KEY), dict(HUB_API_URL=HUB, HUB_API_KEY=""), dict(HUB_API_URL=HUB, HUB_API_KEY="short"), dict(HUB_API_URL="hub.invalid", HUB_API_KEY=KEY)):
        os.environ.update(env); N._reset(); N._ask = never
        assert N.get() == {} and not N.ready() and N.refresh()["set_up"] is False and N.name("S1") == "S1", env

@t
def a_redirect_is_not_followed():
    assert N._Stay().redirect_request(None, None, 302, "Found", {}, "https://elsewhere.invalid/") is None

for k in ("HUB_API_URL", "HUB_API_KEY"): os.environ.pop(k, None)
print(f"{COUNT} names-from-the-hub tests passed")
