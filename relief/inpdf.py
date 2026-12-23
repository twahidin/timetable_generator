"""The report of scheduled hours that heads of department check and sign: an A4 PDF, each department starting on a new page,
one block for each teacher. Black on white, so it reads when printed in grey. No Flask, and nothing is read or saved: the rows
(relief.inweb) say what to print.

row = dict(name, depts, role, sent_at, sent_by, hours, waiting, lessons, changes, idle): waiting: these hours wait to be
confirmed, sent at sent_at by sent_by; else they are the confirmed ones, confirmed then by sent_by. lessons: the sentences of
the lessons left out. changes: [{day, was, now}] from the hours in force, None when the part is left out. idle: {date: why}
for the different dates that do nothing now."""
import datetime

from relief import inschool as _inschool

NO_DEPT = "No department"
INK, SUB, RULE = "000000", "333333", "999999"
MARGIN, HEAD = 40, 82             # HEAD: the room the head of a page takes


def _day(iso) -> str:
    d = datetime.date.fromisoformat(iso)
    return f"{d.day} {d:%b %Y}"


def _when(iso) -> str:
    d = datetime.datetime.fromisoformat(iso)
    return f"{d.day} {d:%b %Y}, {d:%H:%M}"


def _block(c, row, width):
    """one teacher's lines, in order: (height, draw(top), whether it must stay with the next one)"""
    from ttgen.export import _fonts, _hex, _wrap
    R, B = _fonts()
    out = []

    def text(value, font=R, size=10.5, x=0, colour=INK, keep=False, gap=0):
        for part in _wrap(value, font, size, width - x):
            def draw(top, part=part, gap=gap):
                c.setFont(font, size); c.setFillColor(_hex(colour)); c.drawString(MARGIN + x, top - gap - size, part)
            out.append((size + 4 + gap, draw, keep)); gap = 0

    def table(at, cells, font=R, keep=False):
        """one row of a table: each cell wrapped in its column, which starts at[i]; a line under the row"""
        ends = [*at[1:], width]
        parts = [_wrap(v, font, 10, ends[i] - at[i] - 8) for i, v in enumerate(cells)]
        high = max(len(p) for p in parts) * 13 + 4

        def draw(top):
            c.setFont(font, 10); c.setFillColor(_hex(INK))
            for x, lines in zip(at, parts):
                for k, line in enumerate(lines): c.drawString(MARGIN + x, top - 11 - 13 * k, line)
            c.setStrokeColor(_hex(RULE)); c.setLineWidth(0.5); c.line(MARGIN, top - high + 1, MARGIN + width, top - high + 1)
        out.append((high, draw, keep))

    def heading(value): text(value, B, 11, keep=True, gap=8)

    text(row["name"], B, 14, keep=True)
    if row["role"]: text(row["role"], size=10, colour=SUB, keep=True)
    by = f" Filled in by {row['sent_by']}." if row["sent_by"] != row["name"] else ""
    said = f"Waiting to be confirmed. Sent {_when(row['sent_at'])}.{by}" if row["waiting"] else f"Confirmed {_when(row['sent_at'])}, by {row['sent_by']}."
    text(said, keep=True)

    hours, slot = row["hours"], _inschool.slot_words
    odd, even = ([slot(hours["week"][f"{w} {d}" if hours["two"] else d]) for d in _inschool.WEEKDAYS] for w in ("Odd", "Even"))
    heading("The week")
    if odd != even:
        at = (0, 70, 280)
        table(at, ("Day", "Odd week", "Even week"), B, keep=True)
        for day, a, b in zip(_inschool.WEEKDAYS, odd, even): table(at, (day, a, b))
    else:
        at = (0, 70)
        table(at, ("Day", "In school (odd and even weeks alike)" if hours["two"] else "In school"), B, keep=True)
        for day, a in zip(_inschool.WEEKDAYS, odd): table(at, (day, a))

    if hours["dates"]:
        heading("Different dates")
        for iso, value in sorted(hours["dates"].items()):
            why = row["idle"].get(iso)
            table((0, 90), (_inschool._nice(datetime.date.fromisoformat(iso)), f"{slot(value)}. Does nothing now: {why}" if why else slot(value)))

    heading("Lessons these hours leave out")
    for line in row["lessons"] or ["None."]: text(line)

    if row["changes"] is not None:
        heading("What changes from the hours confirmed now")
        if not row["changes"]: text("Nothing changes.")
        else:
            at = (0, 110, 310)
            table(at, ("Day", "Confirmed now", "These hours"), B, keep=True)
            for x in row["changes"]: table(at, (x["day"], x["was"], x["now"]))

    def sign(top):
        c.setFont(B, 10.5); c.setFillColor(_hex(INK)); c.setStrokeColor(_hex(INK)); c.setLineWidth(0.7)
        y = top - 42
        for label, x, end in (("Verified by", 0, 220), ("Signature", 232, 400), ("Date", 412, width)):
            c.drawString(MARGIN + x, y, label)
            c.line(MARGIN + x + c.stringWidth(label, B, 10.5) + 5, y - 2, MARGIN + end, y - 2)
    out.append((52, sign, False))
    return out


def report(school: str, term: dict, rows: list, made_at: str, out):
    """writes the PDF of rows to out: departments in alphabetical order with "No department" last, teachers by name in each, a
    teacher of two departments in both. A block that does not fit what is left of a page starts the next one; one longer than
    a page runs on, under the teacher's name"""
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    from ttgen.export import _fit, _fonts, _hex
    R, B = _fonts()
    W, H = A4
    c = canvas.Canvas(out, pagesize=A4)
    c.setTitle(f"{school} scheduled hours, {term['name']}")
    width, top, bottom = W - 2 * MARGIN, H - MARGIN - HEAD, MARGIN
    page = 0

    def head(dept):
        nonlocal page
        page += 1
        y = H - MARGIN
        for value, font, size in ((school, B, 14), (f"Scheduled hours · {term['name']}, {_day(term['start'])} to {_day(term['end'])}", R, 11),
                                  (f"Department: {dept}", B, 12), (f"Made {_when(made_at)} · Page {page}", R, 9)):
            y -= size + 4
            value, fitted = _fit(value, font, size, width)           # a long name is set smaller, not cut after its first line
            c.setFont(font, fitted); c.setFillColor(_hex(INK)); c.drawString(MARGIN, y, value)
        c.setStrokeColor(_hex(INK)); c.setLineWidth(1.2); c.line(MARGIN, top + 8, W - MARGIN, top + 8)
        return top

    groups = {}
    for row in rows:
        for dept in row["depts"] or [NO_DEPT]: groups.setdefault(dept, []).append(row)
    for dept in sorted(groups, key=lambda d: (d == NO_DEPT, d.casefold())):
        y = head(dept)
        for row in sorted(groups[dept], key=lambda r: r["name"].casefold()):
            block = _block(c, row, width)
            high = sum(h for h, _, _ in block)
            if y < top:                                  # another teacher is above on this page
                if high + 22 > y - bottom and high <= top - bottom: c.showPage(); y = head(dept)
                else:
                    y -= 10; c.setStrokeColor(_hex(RULE)); c.setLineWidth(1); c.line(MARGIN, y, W - MARGIN, y); y -= 12
            for i, (h, draw, _) in enumerate(block):
                need, k = h, i
                while block[k][2]: k += 1; need += block[k][0]       # what stays together with it
                if y - need < bottom and y < top:
                    c.showPage(); y = head(dept)
                    if i:
                        again, fitted = _fit(f"{row['name']} (continued)", B, 12, width)
                        c.setFont(B, fitted); c.setFillColor(_hex(INK)); c.drawString(MARGIN, y - 12, again)
                        y -= 22
                draw(y); y -= h
        c.showPage()
    c.save()
    return out
