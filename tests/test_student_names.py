"""Plain-assert tests for the names source (Stage 1: it knows no names): .venv/bin/python tests/test_student_names.py"""
import copy, os, secrets, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ.update(DATA_DIR=tempfile.mkdtemp(), SECRET_KEY=secrets.token_hex(16))
sys.path.insert(0, ROOT)
import student_names as N  # noqa: E402
from exams import seating  # noqa: E402

assert N.get() == {} and N.ready() is False
assert N.name("S001") == "S001"

model = dict(school={"name": "Sample"}, students=[dict(id="S001", name="Old", cls="1A"), dict(id="S002", cls="1A")])
before = copy.deepcopy(model)
out = N.join(model)
assert model == before, "join changed the model it was given"
assert [s["name"] for s in out["students"]] == ["S001", "S002"] and out["school"] is model["school"]
assert out["students"][0] is not model["students"][0] and out is not model
assert N.join({}) == {"students": []}

assert seating.NO_NAMES == "Seat by name needs the student names from the Google Sheet. Pick another order."
print("4 student_names tests passed")
