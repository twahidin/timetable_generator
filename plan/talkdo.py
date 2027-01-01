"""The actions of the chat that are more than one plain step (plan/talk.py hands them over): wishes, the usual start times, a draft,
and the answers to what a document left to ask. Each answers the AI with what the app did, or raises Refused with its sentence."""
from exams import drafting as _drafting
from exams import papers as _papers
from exams import wishes as _wishes
from plan import ai as _ai
from plan import docask as _docask
from plan import docput as _docput
from plan import draftjob as _draftjob
from plan import steps as _steps
from plan import talk as T
from plan.steps import Refused

ASK_DRAFT = "Ask the person whether to draft now."
ASK_DATES = "Ask the person whether the document's dates are settled or may move."
HIDDEN = "There is a reason the app does not show you."


def _args(args, *keys) -> list:
    """the values of exactly these fields; Refused for one missing or one more"""
    _steps._keys(args, keys, keys)
    return [args[k] for k in keys]


def _flag(v) -> bool:
    if not isinstance(v, bool):
        raise Refused(_steps.WRONG)
    return v


def _flat(w) -> dict:
    """one wish of set_wishes, its fields of the right kinds; Refused for any other, and for what the app has no wish for"""
    if not isinstance(w, dict) or set(w) != set(_ai.CHAT_WISH) or not _ai.is_wish(w):
        raise Refused(_steps.WRONG)
    if w["kind"] == "other":
        raise Refused(_docput.CANNOT)
    return w


def set_wishes(talk, env, args, seen):
    """every wish is looked at before the first change, so that one the app cannot keep leaves the exam as it was"""
    add, remove = _args(args, "add", "remove")
    if not isinstance(add, list) or not isinstance(remove, list):
        raise Refused(_steps.WRONG)
    s, flat = T._need_exam(talk, env), [_flat(w) for w in add]
    wishes, groups = [], []
    for w in flat:
        if w["kind"] == "together":
            groups += _docput.pair(s, w["who"], w["other"])
            continue
        try:
            x = _wishes.shape(_ai.wish_of(w))
        except ValueError as e:
            raise Refused(str(e)) from None
        if not all(_wishes.matches(x[k], s) for k in ("who", "other") if k in x):
            raise Refused(_steps.NO_MATCH)
        wishes.append(x)
    said, checks = [], None
    if wishes or remove or not groups:
        said.append(_docput._did(talk, _steps.run(env, talk, "wishes", dict(add=wishes, remove=remove)))["text"])
    for ids in groups:
        said.append(_docput._did(talk, _steps.run(env, talk, "together", dict(ids=ids)))["text"])
    if groups:
        checks = T._checks(talk, env, seen)
    return dict(dict(text=". ".join(said)), **(dict(checks=T._for_ai(checks)) if checks else {}))


def set_start_times(talk, env, args, seen):
    starts, = _args(args, "starts")
    was = (T._need_exam(talk, env).get("times") or {}).get("starts") or []
    return dict(text=_docput._did(talk, _steps.run(env, talk, "starts", dict(starts=starts, was=was)))["text"])


def draft_times(talk, env, args, seen):
    """a draft, only on the person's own words -> its sentence and the papers that still have no time, each with its reason"""
    another, said = _args(args, "another", "said")
    another = _flag(another)
    T._need_exam(talk, env)
    if not _steps._said_ok(talk, said):
        raise Refused(ASK_DRAFT)
    got = _draftjob.run(talk, env, another)
    return dict(text=got["text"], no_time=_no_time(T._need_exam(talk, env), env))


def _no_time(s, env) -> list:
    """the papers with no time and why, worked out as if nobody had extra time: who has it is never told to the AI"""
    left = [p for p in s["papers"] if not (p.get("date") and p.get("start"))]
    why = _drafting.reasons(dict(s, access=[]), env.pub(), env.cal(), env.settings()) if left else {}
    out = []
    for p in left:
        w = why.get(p["id"]) or dict(why=HIDDEN, help="")
        out.append(dict(id=p["id"], paper=_papers.label(p), why=" ".join(x for x in (w["why"], w["help"]) if x)))
    return out


def dates_may_move(talk, env, args, seen):
    move, said = _args(args, "move", "said")
    move = _flag(move)
    if not _docask.asks_dates(talk):
        raise Refused(_docask.NO_DATES)
    if not _steps._said_ok(talk, said):
        raise Refused(ASK_DATES)
    return dict(text=_docask.may_move(talk, env, move))


def give_lengths(talk, env, args, seen):
    items, = _args(args, "items")
    got = _docask.give_lengths(talk, env, items, seen)
    out = dict(text=got["text"])
    if got["changed"]:
        out["changed"] = got["changed"]
    return dict(out, checks=T._for_ai(got["checks"])) if got["checks"] is not None else out


DO = dict(set_wishes=set_wishes, set_start_times=set_start_times, draft_times=draft_times, dates_may_move=dates_may_move, give_lengths=give_lengths)
