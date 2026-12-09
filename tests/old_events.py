"""For the older event tests only: the app answers 410 to a new event now (it is made as a special timetable), so these tests put
back the route that made one, as it was in 91b2599 (an old event still opens, changes and deletes, and its tests still start one)."""

def install(A):
    @A.need("committee", "timetable")
    def events_create():
        pub, who, _, every, err = A._event_gate()
        if err: return err
        if not A._exam_cal(pub).get("terms"): return {"error": A.exams_schedules.NO_CALENDAR}, 409
        b = A._exam_json()
        in_charge = b.get("in_charge")
        if every:
            try: A._may_be_in_charge(pub, in_charge)
            except ValueError as e: return {"error": str(e)}, 400
        else: in_charge = who
        try: sched = A.exams_schedules.new_event(b["name"], b["levels"], b.get("classes") or [], b["start"], b["end"], who, in_charge, runs=b.get("runs", "block"))
        except ValueError as e: return {"error": str(e)}, 400
        except A.BAD_INPUT: return {"error": A.exams_schedules.EVENT_WRONG}, 400
        with A.exams_schedules.editing():
            saved, bad = A._save_exam(sched, pub, who, "create", "created", event=True)
        return bad or A.jsonify(saved)
    A.app.view_functions["events_create"] = events_create
