"""Give the papers of an exam their times. Pure: reads and writes no file, and never changes the exam it is given."""
import copy

from exams import schedules as _schedules


def put(sched, got) -> None:
    """edit in place: what a draft found, got: dict(times {id: (date, start)}, out [ids], given {id: dict(date, start)}). The
    papers in times get them as suggested; those in out go back to what the person gave them, a date or a start or nothing"""
    given = dict(sched.get("given") or {})
    marks = [i for i in sched.get("suggested") or [] if i not in got["out"]]
    for p in sched["papers"]:
        if p["id"] in got["times"]:
            p["date"], p["start"] = got["times"][p["id"]]
            if p["id"] not in marks:
                marks.append(p["id"])
        elif p["id"] in got["out"]:
            was = given.get(p["id"]) or {}
            p.update(date=was.get("date"), start=was.get("start"))
    sched["suggested"], sched["given"] = marks, dict(given, **copy.deepcopy(got["given"]))
    _schedules.clean_suggested(sched)


def applied(sched, got) -> dict:
    """a copy of the exam with a draft's result in it, as the step that saves it leaves it"""
    out = copy.deepcopy(sched)
    put(out, got)
    return out
