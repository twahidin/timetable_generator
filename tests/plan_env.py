"""What the tests of plan/ share: a stand-in for a talk and for the app's Env. Import it after DATA_DIR is set."""
import datetime as _dt, os

from exams import fake as F, schedules as XS, settings as XSET
from plan import steps as ST
from plan.steps import Refused

OPEN = "Only the exams committee and the timetable committee can open exams."
CAL = F.CAL


class Talk:
    def __init__(self, exam=None):
        self.exam, self.words, self.offered, self.last_rev = exam, [], {}, None

class FakeEnv:
    """the Env of the tests: schedules kept by the real exams.schedules on the test's DATA_DIR; the rules of create, change
    and remove are plan.steps' own, as the app's Env uses them"""
    hand = False                                               # True: a change by hand, not the chat's
    def __init__(self, pub=None, name="Ms Ivy Teo", today=_dt.date(2026, 9, 1)):
        self.name, self._pub, self._today, self.right, self.history = name, pub or F.sample_pub(), today, True, []
    def pub(self): return self._pub
    def cal(self): return CAL
    def settings(self): return XSET.load(self._pub) if os.path.exists(XSET.PATH) else XSET.defaults()
    def people(self): return getattr(self, "staff", [])        # a test sets env.staff for its made-up teachers
    def all_saved(self): return XS.all_saved()
    def today(self): return self._today
    def may(self):
        if not self.right: raise Refused(OPEN)
    def load(self, id): return XS.load(id)
    def create(self, kind, name, levels, classes, start, end, words):
        return ST.do_create(self, kind, name, levels, classes, start, end, words, self.history.append)
    def change(self, id, fn, words, what="edit"): return ST.do_change(self, id, fn, words, self.history.append)
    def remove(self, id, rev, words): return ST.do_remove(self, id, rev, words, self.history.append)
    def change_settings(self, fn, words): return ST.do_settings(self, fn, words, self.history.append)
    def by_hand(self, id, who="Mr Page Person", edit=None, **fields):
        """the exam page saves in between"""
        with XS.editing():
            s = XS.load(id); s.update(fields)
            if edit: edit(s)
            return XS.save(s, self._pub, CAL, who)
