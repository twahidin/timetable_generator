"""One PDF into lines and tables, in a process of its own: the PDF comes on stdin, one line of JSON goes to stdout. A PDF is
made by anybody and its reader is large, so plan/docread.py starts this with caps on memory and time and nothing of the app.
Answers dict(blocks, pictures) or dict(error): "bad", "password", "pages" (too many), "chars" (too long), "scan" (no words),
"codes" (its letters have no meaning but to the eye)."""
import io
import json
import re
import sys

NEAR = 3                                                       # points: two edges this close are one
CODE = re.compile(r"\(cid:\d+\)|[\ue000-\uf8ff\ufffd]")       # a letter whose font does not say which it is
DAY = re.compile(r"[\W\d]*(?:(?:mon|tues?|wed(?:nes)?|thu(?:rs?)?|fri|sat(?:ur)?|sun|january|february|march|april|june|july|august|september|october|november|december"
                 r"|jan|feb|mar|apr|may|jun|jul|aug|sept?|oct|nov|dec)(?:day)?(?![a-z])[\W\d]*)+", re.I)       # words that are only a part of a date
FEW = 10                                                       # a PDF is not read when more than one of its letters in so many is in a word of them


def _at(edges, v):
    """the index of the edge a value is at"""
    return min(range(len(edges)), key=lambda i: abs(edges[i] - v))


def _edges(values):
    out = []
    for v in sorted(values):
        if not out or v - out[-1] > NEAR:
            out.append(v)
    return out


def _tidy(text):
    return "\n".join(x for x in (" ".join(line.split()) for line in str(text or "").split("\n")) if x)


def _table(found, drawn):
    """(the rows, the left edges of the columns) of a table that was found: a merged cell is a wider or taller box, and the
    places it covers are None; a place without a box is blank. drawn: what _drawn says of the page"""
    boxes = _whole([(c, text) for row, texts in zip(found.rows, found.extract()) for c, text in zip(row.cells, texts) if c], drawn)
    xs, ys = _edges([b[0] for b, _ in boxes] + [b[2] for b, _ in boxes]), _edges([b[1] for b, _ in boxes] + [b[3] for b, _ in boxes])
    rows = [[dict(text="", across=1, down=1) for _ in xs[1:]] for _ in ys[1:]]
    for (x0, y0, x1, y1), text in boxes:
        c, r, c2, r2 = _at(xs, x0), _at(ys, y0), _at(xs, x1), _at(ys, y1)
        if c2 <= c or r2 <= r or rows[r][c] is None:
            continue
        for i in range(r, r2):
            for j in range(c, c2):
                rows[i][j] = None
        rows[r][c] = dict(text=_tidy(text), across=c2 - c, down=r2 - r)
    return rows, xs


def _once():
    """a filter that leaves out a letter printed again on itself: some programs make bold that way"""
    seen = {}

    def keep(o):
        if o["object_type"] != "char":
            return True
        x, y = o["x0"], o["top"]
        for i in (-1, 0, 1):
            for j in (-1, 0, 1):
                at = seen.get((o["text"], round(x) + i, round(y) + j))
                if at and abs(at[0] - x) < .7 and abs(at[1] - y) < .7:
                    return False
        seen[o["text"], round(x), round(y)] = x, y
        return True
    return keep


def _white_box(o):
    """a box painted white with no line around it, such as a cell's background: nobody sees its edges. A thin one may be a line"""
    if o["object_type"] != "rect" or not o.get("fill") or o.get("stroke") or min(o["width"], o["height"]) <= NEAR:
        return False
    c = o.get("non_stroking_color")
    c = c if isinstance(c, (tuple, list)) else (c,)
    if not c or not all(isinstance(x, (int, float)) for x in c):
        return False
    return max(c) <= .01 if len(c) == 4 else min(c) >= .99     # four numbers are inks: none is white


def _spans(objects):
    """{height: [(left, right)]} of the level edges of some lines and boxes, for _along"""
    out = {}
    for left, right, *heights in objects:
        for y in heights:
            out.setdefault(round(y), []).append((left, right))
    return out


def _along(spans, y):
    """the stretches that are drawn at a height, each (left, right): strokes that follow one another are one"""
    out = []
    for a, b in sorted(s for at in range(round(y) - NEAR, round(y) + NEAR + 1) for s in spans.get(at, ())):
        if out and a <= out[-1][1] + NEAR:
            out[-1] = out[-1][0], max(out[-1][1], b)
        else:
            out.append((a, b))
    return out


def _drawn(page):
    """(the level edges of a page that can be seen, those of its white boxes), or None when it has no white box"""
    white = [o for o in page.objects.get("rect", ()) if _white_box(o)]
    if not white:
        return None
    seen = page.filter(lambda o: not _white_box(o))
    return _spans((e["x0"], e["x1"], e["top"]) for e in seen.edges if e["orientation"] == "h"), _spans((o["x0"], o["x1"], o["top"], o["bottom"]) for o in white)


def _whole(boxes, drawn):
    """the cells of a table, [(box, words)], with those that only a white box cut made one again: they stand under one another,
    the edge of a white box is between them, the line that runs there in other columns is not drawn in theirs, and only one of
    them has words, or their words make one date ("29 - Sept" over "(Tue)"); two dates are two cells"""
    if not drawn:
        return boxes
    left, right = min(b[0] for b, _ in boxes), max(b[2] for b, _ in boxes)
    heights = {}

    def joined(x0, x1, y):
        if y not in heights:
            heights[y] = [_along(spans, y) for spans in drawn]
        lines, white = heights[y]
        over = lambda some: sum(max(0, min(b, x1) - max(a, x0)) for a, b in some)
        beside = max([0] + [max(min(b, x0) - max(a, left), min(b, right) - max(a, x1)) for a, b in lines])
        return over(lines) < (x1 - x0) / 2 <= over(white) and beside > NEAR * 2
    runs = []
    for box, words in sorted(boxes, key=lambda b: (round(b[0][0]), b[0][1])):
        x0, y0, x1, _ = box
        at = runs[-1][-1][0] if runs else (0, 0, 0, 0)
        if abs(at[0] - x0) <= NEAR and abs(at[2] - x1) <= NEAR and abs(at[3] - y0) <= NEAR and joined(x0, x1, y0):
            runs[-1].append((box, words))
        else:
            runs.append([(box, words)])
    out = []
    for run in runs:
        said = [w for _, w in run if _tidy(w)]
        one = len(said) < 2 or (all(DAY.fullmatch(w) for w in said) and sum(1 for w in said if re.search(r"\d", w)) == 1)
        out += [((*run[0][0][:3], run[-1][0][3]), "\n".join(said))] if len(run) > 1 and one else run
    return out


def _uncoded(chars):
    """every letter that is only a code becomes "?": a name in codes is still a name to who can work them out -> (the letters of a
    page, how many of the codes stood side by side as in a word). One alone, or the same one again, is a bullet or a tick"""
    letters, in_words, word, last = 0, 0, [], None

    def over():
        return len(word) if len(set(word)) > 1 else 0
    for c in chars:
        beside = last is not None and abs(c["top"] - last["top"]) <= NEAR and -NEAR <= c["x0"] - last["x1"] <= NEAR
        if not beside or not CODE.search(c["text"]):
            in_words += over()
            word = []
        if CODE.search(c["text"]):
            word.append(c["text"])
            c["text"] = "?"
        letters += not c["text"].isspace()
        last = c
    return letters, in_words + over()


def _words_of(row):
    return [c and c["text"] for c in row]


def _page(page):
    """(blocks of a page in their order from the top, whether it holds only a picture); a table has its column edges in "x" """
    page = page.filter(_once())
    found = [f for f in page.find_tables() if f.cells]
    boxes, drawn = [f.bbox for f in found], _drawn(page) if found else None

    def outside(o):
        if o["object_type"] != "char":
            return True
        x, y = (o["x0"] + o["x1"]) / 2, (o["top"] + o["bottom"]) / 2
        return not any(b[0] <= x <= b[2] and b[1] <= y <= b[3] for b in boxes)
    out = []
    for line in page.filter(outside).extract_text_lines(return_chars=False):
        if _tidy(line["text"]):
            out.append((line["top"], dict(text=_tidy(line["text"]))))
    for f in found:
        rows, xs = _table(f, drawn)
        if not any(c and c["text"] for row in rows for c in row):
            continue
        if sum(1 for row in rows for c in row if c) == 1:      # a box drawn around some words
            only = next(c for row in rows for c in row if c)
            out += [(f.bbox[1], dict(text=t)) for t in only["text"].split("\n")]
        else:
            out.append((f.bbox[1], dict(rows=rows, x=xs)))
    out.sort(key=lambda b: b[0])
    return [b for _, b in out], not out and any(page.objects.get(k) for k in ("image", "rect", "curve", "line"))


def _join(blocks, new):
    """put a page's blocks after those before: a table that goes on over the page is one table, its repeated heading once"""
    last = next((b for b in reversed(blocks) if "rows" in b), None)
    first = next((b for b in new if "rows" in b), None)
    if last and first and len(last["x"]) == len(first["x"]) and all(abs(a - b) <= NEAR for a, b in zip(last["x"], first["x"])):
        rows, n = first["rows"], 0
        while n < min(3, len(rows), len(last["rows"])) and _words_of(rows[n]) == _words_of(last["rows"][n]):
            n += 1
        last["rows"] += rows[n:]
        new = [b for b in new if b is not first]
    blocks += new


def read(data, pages, chars):
    import pdfplumber
    from pdfminer.pdfdocument import PDFPasswordIncorrect
    from pdfminer.pdfpage import PDFPage
    try:
        pdf = pdfplumber.open(io.BytesIO(data), pages=list(range(1, pages + 1)))
        for n, _ in enumerate(PDFPage.create_pages(pdf.doc), start=1):
            if n > pages:
                return dict(error="pages")
        if not pdf.pages:
            return dict(error="bad")
    except Exception as e:
        locked = isinstance(e, PDFPasswordIncorrect) or any(isinstance(a, PDFPasswordIncorrect) for a in e.args)
        return dict(error="password" if locked else "bad")
    blocks, pictures, size, letters, codes = [], [], 0, 0, 0
    for page in pdf.pages:
        if size + sum(1 for c in page.chars if not c["text"].isspace()) > 2 * chars:       # (twice: some letters are printed twice)
            return dict(error="chars")
        some, in_words = _uncoded(page.chars)
        letters, codes = letters + some, codes + in_words
        new, picture = _page(page)
        if picture:
            pictures.append(page.page_number)
        size += sum(len(b["text"]) if "text" in b else sum(len(c["text"]) for row in b["rows"] for c in row if c) for b in new)
        if size > chars:
            return dict(error="chars")
        _join(blocks, new)
        page.close()
    if codes * FEW > letters:
        return dict(error="codes")
    if not blocks:
        return dict(error="scan")
    return dict(blocks=[dict(text=b["text"]) if "text" in b else dict(rows=b["rows"]) for b in blocks], pictures=pictures)


if __name__ == "__main__":
    try:
        answer = read(sys.stdin.buffer.read(), int(sys.argv[1]), int(sys.argv[2]))
    except MemoryError:
        sys.exit(4)
    except Exception:
        answer = dict(error="bad")
    sys.stdout.write(json.dumps(answer))
