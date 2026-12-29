"""Make a data folder as the site before this change (main 097e89e) left it, with the sentinel word as students' names:
.venv/bin/python tests/make_old_data.py <checkout of main> <out folder>

Run with the checkout as the working directory: it drives that checkout's own app through its test client (save, add,
rename, edit, delete, a refused op, a restore point, a draft upload, a saved version, an option, publish, a student change
that follows onto the published timetable, a code look-up), so the files are the ones main's code writes. Used by
tests/test_names_clean.py; the folder is made at test time and never kept."""
import contextlib, copy, os, secrets, sys, tempfile

SENT = "Zyxwvqponm"


def main(checkout, out):
    checkout, out = os.path.abspath(checkout), os.path.abspath(out)
    sys.path[:] = [checkout] + [p for p in sys.path if os.path.abspath(p or ".") != os.path.dirname(os.path.dirname(os.path.abspath(__file__)))]
    code, heads = secrets.token_hex(4), secrets.token_hex(4)
    os.environ.update(DATA_DIR=out, SECRET_KEY=secrets.token_hex(16), AI_PROVIDER="anthropic", AI_API_KEY="", COMMITTEE_CODE=code, HEADS_CODE=heads,
                      TEACHER_CODE=secrets.token_hex(4), STUDENT_CODE=secrets.token_hex(4))
    import openpyxl
    import app as A, store, students
    assert os.path.dirname(os.path.abspath(A.__file__)) == checkout, A.__file__   # main's app, not this branch's
    from ttgen.template import write_template
    students.FILES_WAIT = 10 ** 6   # the files are not made again: main's own files stay as main made them
    store.POINT_EVERY = 0           # a restore point at every change

    c = A.app.test_client()
    assert c.post("/login", data={"as": "committee", "code": code}).status_code == 302

    sp = A.sample("primary")
    cls = [x["class"] for x in sp["classes"] if x["level"] == sp["classes"][0]["level"]][:2]
    lv = sp["classes"][0]["level"]
    def stu(i, name, k=0): return {"id": i, "name": name, "class": cls[k], "level": lv, "groups": []}
    sp["students"] = [stu("S001", SENT), stu("S002", "Pat Two")]
    r = c.put("/api/setup", json=sp); assert r.status_code == 200, r.get_data(as_text=True)   # a save

    def spec(): return c.get("/api/setup").get_json()
    def post(ops, cl=c):
        r = cl.post("/api/setup/changes", json=dict(client="t1", since=spec()["v"], ops=ops)); assert r.status_code == 200, r.get_data(as_text=True); return r.get_json()
    def rid(sid): return next(s["_id"] for s in spec()["spec"]["students"] if s.get("id") == sid)

    post([["add", "students", {"_id": "oldstu0003", "id": "S003", "name": SENT + " Three", "class": cls[0], "level": lv, "groups": []}, ""]])   # an add
    post([["set", "students", rid("S002"), "name", SENT + " Two"]])                                    # a rename: was and now are names
    post([["set", "students", rid("S001"), "class", cls[1]]])                                          # a field: the name is the label in the text
    post([["del", "students", rid("S003")]])                                                           # a delete
    h = A.app.test_client()                                                                            # a refused op: the shared heads' code may not change a student
    assert h.post("/login", data={"as": "head", "code": heads}).status_code == 302
    got = post([["set", "students", rid("S001"), "level", lv]], h); assert got.get("refused"), got
    store.restore_point("a restore point")

    # the draft: a setup workbook and a Lessons workbook with one lesson
    d = tempfile.mkdtemp(); sf, lf = os.path.join(d, "setup.xlsx"), os.path.join(d, "timetable.xlsx")
    cur = spec()["spec"]; write_template(cur, sf)
    day = list(cur["day_structure"][lv])[0]; p1 = cur["day_structure"][lv][day].index("L")
    wb = openpyxl.Workbook(); ws = wb.active; ws.title = "Lessons"
    ws.append(["Lesson ID", "Day", "Start period", "End period", "Periods", "Starts", "Ends", "Level", "Block", "Classes", "Subject", "Group", "Teachers", "Room", "After school", "Rain room"])
    ws.append([1, day, p1, p1, 1, "", "", lv, "", cls[0], cur["subjects"][0]["subject"], "Entire Class", cur["teachers"][0]["name"], "", "", ""])
    wb.save(lf)
    from ttgen.export import model_from_files, write_excel   # the timetable workbook is the one the exporter makes, with the Students grid, titles and contents links
    write_excel(model_from_files(sf, lf), lf, log=lambda *a: None)
    def files():
        st = contextlib.ExitStack(); return st, dict(setup=(st.enter_context(open(sf, "rb")), "setup.xlsx"), timetable=(st.enter_context(open(lf, "rb")), "timetable.xlsx"))
    st, data = files()
    with st: r = c.post("/api/draft", data=dict(data, replace="1"), content_type="multipart/form-data")
    assert r.status_code == 200, r.get_data(as_text=True)
    assert r.get_json()["critical"] == 0, r.get_json()
    r = c.post("/api/draft/versions", json=dict(name="Kept")); assert r.status_code == 200, r.get_data(as_text=True)   # a saved version
    st, data = files()
    with st: r = c.post("/api/options", data=dict(data, name="An option"), content_type="multipart/form-data")
    assert r.status_code == 200, r.get_data(as_text=True)                                                 # an option
    r = c.post("/api/draft/publish"); assert r.status_code == 200, r.get_data(as_text=True)              # publish
    assert any(s["name"] == SENT for s in store.published()["model"]["students"])
    got = post([["set", "students", rid("S001"), "class", cls[0]]])                                     # follows onto the published timetable
    assert got.get("students"), got
    from accounts import passwords as PW, people as P                                                    # a code look-up, by a teacher signed in by name
    pw = secrets.token_hex(8)
    P.update(lambda d: d["people"].setdefault("Mr Made Up", {}).update(group="teacher", username="made.up", pw=PW.hash_pw(pw), must_change=False, off=False, extras={}))
    t = A.app.test_client(); assert t.post("/login/password", data=dict(username="made.up", password=pw)).status_code == 302
    r = t.post("/student-codes", data=dict(id="S001")); assert r.status_code == 200, r.status_code
    print("ok")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
