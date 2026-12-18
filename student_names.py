"""Where a student's name comes from. The site keeps Student IDs only; names are read from outside and held in memory.
Stage 1 is the skeleton: nothing is read yet, so no name is known and every label is the ID."""


def get() -> dict:
    """{Student ID: name} of the names read so far (none yet)"""
    return {}


def name(sid: str) -> str:
    """the name of a student, else the ID itself"""
    return get().get(sid) or sid


def ready() -> bool:
    """whether the names have been read"""
    return False


def join(model: dict) -> dict:
    """a shallow copy of a published model whose students are copies with `name` set from name(id); the model given is
    never changed (a published model is shared between requests)"""
    out = dict(model)
    out["students"] = [dict(s, name=name(s.get("id"))) for s in model.get("students") or []]
    return out
