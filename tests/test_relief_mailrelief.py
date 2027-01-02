"""Plain-assert tests for the emails to relief teachers (relief/mailrelief.py): .venv/bin/python tests/test_relief_mailrelief.py. The made-up
school and the hub played there are test_relief_mail.py's; nothing here reaches a network, and no email is sent."""
import os
_f = os.path.join(os.path.dirname(os.path.abspath(__file__)), "test_relief_mail.py")
_src = open(_f, encoding="utf-8").read()
exec(compile(_src[:_src.index("\n@t\n")], _f, "exec"))
from relief import mailrelief as MR, report as RP  # noqa: E402

AP.update(lambda d: d["people"].update({SAM: dict(hub="hub-sam"), UMA: dict(ro=HAL, hub="hub-uma")}))
_t = t
def t(f):
    if os.path.exists(MR.PATH): os.remove(MR.PATH)
    if hasattr(MR, "_down"): MR._down[0] = None
    return _t(f)
def switch(on=True, **k): return M.save(dict(dict(on=False, at="08:00", ros=False, reliefs=on), **k), TIM, "https://app.example")
def give(r, i=0, who=SAM, by=TIM):
    k = r["lessons"][i]["key"]; CO.change(r["id"], k, who, by, PUB, RS.load(PUB)); CO.send_out(r["id"], k, who, by, PUB, RS.load(PUB)); return k
def rows(): return [r for r in ok(as_(TIM).get(f"/api/relief/today?date={TUE13}"))["rows"] if r["pick"]]
def mail(): return rows()[0]["mail"]
def press(r, k): return ok(as_(TIM).post("/api/relief/today/remind", json=dict(date=TUE13, covers=[dict(id=r["id"], ckey=k)])))
def to(who): return [x for x in SENT if x[3] == who]
def sams(): return to("hub-sam")
def bot(*who):
    os.environ["TELEGRAM_BOT_TOKEN"] = "practice"; tgdb.set_state("bot", dict(username="b", base="https://app.example", at="2026-10-12T06:00:00+08:00", key=LK.key()))
    for i, n in enumerate(who): LK.link(n, 70 + i, None)
def no_bot():
    os.environ.pop("TELEGRAM_BOT_TOKEN", None); [LK.unlink(n) for n in (SAM, UMA, TIM)]; tgdb.set_state("bot", None)

# ---- who gets one, and what it says
@t
def a_relief_sent_out_is_emailed_once_to_its_teacher():
    switch(); r = ask(); r["lessons"][0]["work"] = dict(text="Typed by hand", link="", files=[]); AB._save(r); give(r); M.tick(); M.tick(); assert len(SENT) == 1, SENT
    key, subject, text, to = SENT[0]; assert to == "hub-sam" and subject == "You have a relief to acknowledge" and SAM not in subject
    assert text == """Relief for you · Tue 13 Oct
1A Science · P1 · 08:00–08:30
Room R1
For Eve Teacher
The work is in the app.
If you cannot take this relief, contact the relief team directly.

Open the app and press Acknowledge, in Reliefs I'm covering: https://app.example/relief#covering

""" + MR.WHY_YOU, text
    for no in (WHY, NOTE, "Typed by hand", QUIN, "Other"): assert no not in text, no
    kept = open(MR.PATH).read(); assert not any(w in kept for w in (WHY, NOTE, "Typed by hand", "@", "Room")), kept

@t
def off_nothing_goes_and_no_row_speaks_of_it():
    give(ask()); M.tick(); assert not CALLS and mail() is None; d = ok(as_(TIM).get(f"/api/relief/today?date={TUE13}")); assert d["email"] is False

@t
def switched_on_later_those_still_to_acknowledge_are_emailed():
    r = ask(); give(r); k = give(r, 1); CO.acknowledge(r["id"], k, SAM); switch(); M.tick(); assert len(sams()) == 1 and "P1 " in sams()[0][2], SENT

@t
def not_before_it_is_sent_out_nor_at_night():
    switch(); r = ask(); k = r["lessons"][0]["key"]; CO.change(r["id"], k, SAM, TIM, PUB, RS.load(PUB)); M.tick(); assert not SENT, "approved, not sent out"
    at("2026-10-12T21:00"); CO.send_out(r["id"], k, SAM, TIM, PUB, RS.load(PUB)); M.tick(); assert not SENT, "at night"
    at("2026-10-13T07:00"); M.tick(); assert len(SENT) == 1

@t
def who_is_on_telegram_is_not_emailed():
    bot(SAM)
    try:
        switch(); r = ask(); give(r); M.tick(); assert not SENT and mail() is None and rows()[0]["linked"]
        give(r, 1, UMA); M.tick(); assert [x[3] for x in SENT] == ["hub-uma"]
        TE.sweep()
        with tgdb.db() as c: c.execute("UPDATE outbox SET state='sent'")
        LK.unlink(SAM); M.tick(); assert len(SENT) == 1, "told on Telegram before they left it"; assert rows()[0]["mail"]["state"] == "telegram"
    finally: no_bot()

@t
def an_old_page_leaves_the_switch_as_it_is():
    switch(); s = M.save(dict(on=False, at="08:00", ros=False), TIM, ""); assert s["reliefs"] is True; refused(lambda: switch("yes"), M.WRONG)

# ---- what comes after
@t
def a_relief_taken_away_or_moved_is_said_to_who_was_emailed():
    switch(); r = ask(); k = give(r); M.tick(); CO.change(r["id"], k, UMA, TIM, PUB, RS.load(PUB)); CO.send_out(r["id"], k, UMA, TIM, PUB, RS.load(PUB)); M.tick(); M.tick()
    assert [(x[3], x[1]) for x in SENT[1:]] == [("hub-sam", MR.KINDS["moved"]), ("hub-uma", MR.KINDS["relief"])], SENT
    AB.cancel(r["id"], WHY, EVE); M.tick(); assert (SENT[-1][3], SENT[-1][1]) == ("hub-uma", MR.KINDS["gone"]) and WHY not in SENT[-1][2] and len(SENT) == 4

@t
def after_a_lost_answer_one_taken_away_is_said_all_the_same():
    switch(); r = ask(); k = give(r); real = M._post
    def lost(path, body, timeout): real(path, body, timeout); raise SN.Problem(SN.UNREACHABLE)
    M._post = lost
    try: M.tick()
    finally: M._post = real
    assert mail()["state"] == "trying"; AB.cancel(r["id"], WHY, EVE); at("2026-10-12T07:06"); M.tick(); assert [x[1] for x in SENT] == [MR.KINDS["relief"], MR.KINDS["gone"]], SENT

@t
def acknowledged_nothing_more_but_the_repeats():
    switch(); r = ask(); k = give(r); M.tick(); CO.acknowledge(r["id"], k, SAM); M.tick(); assert len(sams()) == 1
    at("2026-10-13T06:50"); M.tick(); M.tick(); assert len(sams()) == 2 and sams()[1][1] == MR.KINDS["repeat"] and "press Acknowledge" not in sams()[1][2], SENT

@t
def not_acknowledged_the_repeat_asks_again():
    switch(); give(ask()); M.tick(); at("2026-10-13T06:50"); M.tick(); assert len(SENT) == 2 and "press Acknowledge" in SENT[1][2], SENT

# ---- Remind
@t
def remind_emails_them_again():
    switch(); r = ask(); k = give(r); M.tick(); assert mail()["state"] == "sent"; got = press(r, k); assert not got["sent"] and "wait a few minutes" in got["skipped"][0]["why"], got
    at("2026-10-12T07:10"); assert press(r, k)["sent"] == 1; assert mail()["state"] == "queued"; assert press(r, k)["sent"] == 0, "pressed twice"
    M.tick(); M.tick(); assert len(SENT) == 2 and SENT[0][0] != SENT[1][0] and "press Acknowledge" in SENT[1][2] and mail()["state"] == "sent" and not MR.load()["asked"]

@t
def a_reminder_no_longer_true_is_dropped():
    switch(); r = ask(); k = give(r); M.tick(); at("2026-10-12T07:10"); press(r, k); CO.acknowledge(r["id"], k, SAM); M.tick(); assert len(sams()) == 1 and not MR.load()["asked"]

@t
def nobody_to_remind_without_an_address():
    switch(); HUB["none"] = {"hub-sam"}; r = ask(); k = give(r); M.tick(); assert mail()["state"] == "no_address"; assert press(r, k)["skipped"][0]["why"] == RP.NO_ADDRESS
    HUB["none"] = set(); at("2026-10-12T08:01"); M.tick(); assert len(SENT) == 1 and mail()["state"] == "sent", "once they have one"

@t
def one_with_no_hub_link_is_said():
    switch(); give(ask(), 0, NIC); M.tick(); assert not SENT and mail()["state"] == "no_link"

@t
def with_no_bot_and_no_emails_remind_is_refused_as_before():
    r = ask(); k = give(r); assert as_(TIM).post("/api/relief/today/remind", json=dict(date=TUE13, covers=[dict(id=r["id"], ckey=k)])).status_code == 409

# ---- when it fails
@t
def one_that_fails_is_tried_again_then_said():
    bot(TIM)
    try:
        switch(); HUB["up"] = False; give(ask()); M.tick(); M.tick(); assert len(CALLS) == 1 and mail()["state"] == "trying"
        for m in (5, 10, 15, 20, 25): at(f"2026-10-12T07:{m:02d}"); M.tick()
        assert mail()["state"] == "failed"; HUB["up"] = True; M.tick(); assert not SENT
        with tgdb.db() as c: said = [x["text"] for x in c.execute("SELECT text FROM outbox WHERE kind='mailfail'")]
        assert said == [f"{SAM} is not on Telegram, and an email to them about a relief could not be sent. Please tell them yourself."], said
    finally: no_bot()

@t
def a_lost_answer_makes_no_second_copy_with_another_key():
    switch(); HUB["fail"] = {"hub-sam"}; give(ask()); M.tick(); HUB["fail"] = set(); at("2026-10-12T07:05"); M.tick(); keys = [b["key"] for p, b in CALLS if p.endswith("/email")]; assert len(keys) == 2 and len(set(keys)) == 1

@t
def a_spoiled_file_is_as_if_empty():
    for bad in ("x", "[]", json.dumps(dict(told=dict(a=1), trying=[], asked=dict(b=dict(name=1))))):
        with open(MR.PATH, "w") as f: f.write(bad)
        assert MR.load() == dict(told={}, trying={}, asked={})

@t
def only_the_team_sees_who_was_emailed():
    switch(); give(ask()); M.tick(); d = ok(as_(LEE).get(f"/api/relief/today?date={TUE13}")); assert d["email"] is False and all(r["mail"] is None for r in d["rows"])

# ---- what the review found: lost answers, and linking Telegram partway
def lose():
    real = M._post
    def lost(path, body, timeout): real(path, body, timeout); raise SN.Problem(SN.UNREACHABLE)
    M._post = lost
    try: M.tick()
    finally: M._post = real
def queued():
    with tgdb.db() as c: return [(x["name"], x["kind"]) for x in c.execute("SELECT name, kind FROM outbox WHERE kind IN ('relief','repeat','gone','moved','stopped','again','kept')")]
def covered():
    with tgdb.db() as c: return [(x["name"], x["kind"]) for x in c.execute("SELECT name, kind FROM outbox WHERE kind='covered'")]
def clean():
    with tgdb.db() as c: c.execute("DELETE FROM outbox")

@t
def emailed_and_acknowledged_then_on_telegram_they_are_told_there_of_what_comes_after():
    bot(); clean()
    try:
        switch(); r = ask(); k = give(r); M.tick(); CO.acknowledge(r["id"], k, SAM); LK.link(SAM, 70, None); TE.sweep(); assert queued() == [], queued()
        at("2026-10-13T06:50"); TE.sweep(); assert queued() == [(SAM, "repeat")], queued()
        AB.cancel(r["id"], WHY, EVE); TE.sweep(); assert (SAM, "gone") in queued(), queued()
    finally: no_bot(); clean()

@t
def emailed_and_not_acknowledged_then_on_telegram_they_get_its_buttons_there_once():
    bot(); clean()
    try:
        switch(); r = ask(); k = give(r); M.tick(); LK.link(SAM, 70, None); TE.sweep(); TE.sweep(); assert queued() == [(SAM, "relief")], queued()
    finally: no_bot(); clean()

@t
def a_message_that_it_is_gone_is_tried_again_after_a_lost_answer():
    switch(); r = ask(); give(r); lose(); AB.cancel(r["id"], WHY, EVE); HUB["up"] = False; at("2026-10-12T07:06"); M.tick(); HUB["up"] = True; at("2026-10-12T07:12"); M.tick(); M.tick()
    assert [x[1] for x in SENT] == [MR.KINDS["relief"], MR.KINDS["gone"]], SENT

@t
def after_a_lost_answer_one_acknowledged_has_its_repeat():
    switch(); r = ask(); k = give(r); lose(); CO.acknowledge(r["id"], k, SAM); at("2026-10-13T06:50"); M.tick(); assert [x[1] for x in sams()] == [MR.KINDS["relief"], MR.KINDS["repeat"]], SENT

@t
def one_given_up_and_then_cancelled_is_said_to_be_gone():
    switch(); r = ask(); give(r); lose(); HUB["up"] = False
    for m in (6, 12, 18, 24): at(f"2026-10-12T07:{m:02d}"); M.tick()
    assert mail()["state"] == "failed"; HUB["up"] = True; AB.cancel(r["id"], WHY, EVE); M.tick(); assert SENT[-1][1] == MR.KINDS["gone"], SENT

@t
def remind_on_one_being_tried_tries_it_now_and_never_after_an_answer():
    switch(); HUB["up"] = False; r = ask(); k = give(r); M.tick(); n = len(CALLS); assert press(r, k)["sent"] == 1; assert mail()["state"] == "trying" and not MR.load()["asked"]; M.tick(); assert len(CALLS) == n + 1
    press(r, k); CO.acknowledge(r["id"], k, SAM); HUB["up"] = True; M.tick(); assert not sams(), SENT

@t
def a_spoiled_reminder_stops_nobody():
    switch(); r = ask(); give(r); MR._keep(lambda s: s["asked"].update(x=dict(name=SAM, at="2026-10-12T07:00:00+08:00", ref=dict(id=r["id"], absent=EVE, who=SAM)))); M.tick(); assert len(SENT) == 1 and not MR.load()["asked"]

@t
def the_bot_away_for_a_moment_makes_no_email():
    bot(SAM); clean()
    try:
        switch(); give(ask()); M.tick(); TE.sweep(); was = tgdb.get_state("bot"); tgdb.set_state("bot", None); M.tick(); assert not SENT; at("2026-10-12T07:05"); M.tick(); assert not SENT
        at("2026-10-12T07:11"); M.tick(); assert len(SENT) == 1, "away for long: by email"
    finally: no_bot(); clean()

@t
def kept_as_it_is_is_said_once_whatever_they_are_on():
    def asked_and_kept(r, k): at("2026-10-12T07:05"); CO.ask_change(r["id"], k, "Busy then", SAM); at("2026-10-12T07:06"); CO.keep(r["id"], k, TIM)
    try:
        bot(); clean(); switch(); r = ask(); k = give(r); M.tick(); asked_and_kept(r, k); M.tick(); assert SENT[-1][1] == MR.KINDS["kept"] and "Busy then" not in SENT[-1][2], SENT
        LK.link(SAM, 70, None); TE.sweep(); assert (SAM, "kept") not in queued(), queued()
        at("2026-10-12T07:00"); n = len(SENT); k = give(r, 1); TE.sweep(); asked_and_kept(r, k); TE.sweep(); assert (SAM, "kept") in queued()
        with tgdb.db() as c: c.execute("UPDATE outbox SET state='sent'")
        LK.unlink(SAM); at("2026-10-12T07:08"); M.tick(); assert len(SENT) == n, SENT[n:]
    finally: no_bot(); clean()

@t
def a_relief_that_cannot_be_read_again_is_not_emailed_with_what_was_typed():
    item = dict(kind="relief", ref=dict(id="x", ckey="x", who=SAM), text="Typed by hand"); assert MR._text(item, [], RS.load(PUB), "https://app.example") is None

@t
def the_rows_say_what_is_so():
    r = ask(); k = give(r); at("2026-10-12T21:00"); switch(); M.tick(); assert mail()["state"] == "later", mail()
    at("2026-10-13T07:00"); M.tick(); at("2026-10-13T07:10"); HUB["up"] = False; press(r, k); M.tick(); assert mail()["state"] == "trying", mail()
    HUB["up"] = True; HUB["none"] = {"hub-sam"}; at("2026-10-13T07:16"); M.tick(); assert mail()["state"] == "no_address", mail()
    HUB["none"] = set(); at("2026-10-13T07:30"); assert press(r, k)["skipped"][0]["why"] == RP.NO_ADDRESS

@t
def a_save_wakes_the_emails_only_while_they_are_on():
    M._wake.clear(); M.soon(); assert not M._wake.is_set(); switch(); M.soon(); assert M._wake.is_set(); M._wake.clear(); from relief import web as W; W._tell_soon(); assert M._wake.is_set(), "a save"; M._wake.clear()

# ---- who covers you, to the teacher who is away
def eves(): return to("hub-eve")
def sent_to_sam(who=SAM, on=True):
    """the emails on and a minute gone by, then Eve's first lesson sent out to who -> (the request, its lesson's key)"""
    switch(on); M.tick(); at("2026-10-12T07:05"); r = ask(); k = give(r, 0, who); M.tick(); return r, k
def takes(r, k, who=SAM, when="2026-10-12T07:06"): at(when); CO.acknowledge(r["id"], k, who); M.tick(); M.tick()

@t
def acknowledged_the_absent_teacher_is_emailed_once():
    r, k = sent_to_sam(); assert not eves(); takes(r, k); assert len(eves()) == 1, SENT
    _, subject, text, _ = eves()[0]; assert subject == "Your lesson is covered" and text == """✅ Covered · Tue 13 Oct
1A Science · P1 (08:00)
Sam Teacher has acknowledged. You can reach them if you need to.

Open in the app: https://app.example/relief#mine

""" + MR.WHY_YOU, text
    for no in (WHY, NOTE): assert no not in text, no
    at("2026-10-12T07:30"); M.tick(); assert len(eves()) == 1, "never again"

@t
def with_no_address_of_the_app_no_link_is_made():
    item = dict(kind="covered", ref={}, text="Covered")
    assert MR._text(item, [], RS.load(PUB), "") == "Covered\n\nOpen in the app.\n\n" + MR.WHY_YOU

@t
def on_telegram_no_covered_email():
    bot(EVE); clean()
    try:
        r, k = sent_to_sam(); takes(r, k); assert sams() and not eves(), SENT
    finally: LK.unlink(EVE); no_bot(); clean()

@t
def not_acknowledged_none():
    r, k = sent_to_sam(); at("2026-10-12T12:00"); M.tick(); assert sams() and not eves(), SENT
    takes(r, k, when="2026-10-12T12:01"); assert len(eves()) == 1

@t
def not_after_six_in_the_evening():
    r, k = sent_to_sam(); takes(r, k, when="2026-10-12T18:30"); assert not eves(), SENT
    at("2026-10-13T06:45"); M.tick(); M.tick(); assert len(eves()) == 1, SENT

@t
def moved_and_acknowledged_anew_is_told_anew():
    r, k = sent_to_sam(); takes(r, k); at("2026-10-12T07:10"); CO.change(r["id"], k, UMA, TIM, PUB, RS.load(PUB)); CO.send_out(r["id"], k, UMA, TIM, PUB, RS.load(PUB))
    M.tick(); assert len(eves()) == 1, "not before Uma acknowledges"; takes(r, k, UMA, "2026-10-12T07:11")
    assert len(eves()) == 2 and f"{UMA} has acknowledged" in eves()[1][2] and SAM not in eves()[1][2] and eves()[0][0] != eves()[1][0], SENT

@t
def one_given_up_tells_nobody():
    bot(TIM); clean()
    try:
        r, k = sent_to_sam(); HUB["fail"] = {"hub-eve"}; takes(r, k)
        for m in (11, 16, 21, 26, 31): at(f"2026-10-12T07:{m:02d}"); M.tick()
        assert [b["to"] for p, b in CALLS if b.get("subject") == "Your lesson is covered"] == [["hub-eve"]] * 5, CALLS
        assert [v["state"] for k, v in MR.load()["told"].items() if k.startswith("covered:")] == ["failed"] and not MR.load()["trying"], MR.load()
        with tgdb.db() as c: assert not list(c.execute("SELECT text FROM outbox WHERE kind='mailfail'"))
        HUB["fail"] = set(); at("2026-10-12T07:40"); M.tick(); assert not eves(), "given up"
    finally: no_bot(); clean()

@t
def off_none():
    r, k = sent_to_sam(on=False); takes(r, k); assert not CALLS, CALLS
    at("2026-10-12T07:10"); switch(); M.tick(); assert not eves(), "acknowledged before they were switched on"

@t
def acknowledged_before_this_was_deployed_with_the_emails_on_none():
    switch(); r = ask(); k = give(r); at("2026-10-12T07:01"); CO.acknowledge(r["id"], k, SAM); assert not os.path.exists(MR.PATH), "as the app before this left it: on, and nothing of covered"
    k2 = give(r, 1); at("2026-10-12T07:05"); M.tick(); assert not eves(), SENT
    at("2026-10-12T07:06"); CO.acknowledge(r["id"], k2, SAM); M.tick(); assert len(eves()) == 1 and "P3" in eves()[0][2], SENT
    at("2026-10-12T07:20"); M.tick(); assert len(eves()) == 1 and MR.load()["covered_since"] == "2026-10-12T07:05:00+08:00", "kept over a restart"

@t
def a_time_written_by_hand_without_its_zone_stops_no_email():
    """covered_since is read as the school's time: the reliefs' emails go, and the covered one of an acknowledgement after it"""
    switch(); M.tick(); MR._keep(lambda s: s.update(covered_since="2026-10-12T07:03:00"))
    at("2026-10-12T07:05"); r = ask(); k, k2 = give(r), give(r, 1); at("2026-10-12T07:01"); CO.acknowledge(r["id"], k2, SAM); at("2026-10-12T07:05"); M.tick(); assert sams() and not eves(), SENT
    takes(r, k); assert len(eves()) == 1 and "P1" in eves()[0][2], SENT

@t
def emailed_then_on_telegram_they_are_not_told_there_again():
    bot(); clean()
    try:
        r, k = sent_to_sam(); takes(r, k); assert len(eves()) == 1
        LK.link(EVE, 75, None); TE.sweep(); assert (EVE, "covered") not in covered(), covered()
    finally: LK.unlink(EVE); no_bot(); clean()

print(COUNT, "relief teachers' emails tests passed")
