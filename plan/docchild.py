"""One PDF into lines and tables, in a process of its own: the PDF comes on stdin, one line of JSON goes to stdout. A PDF is
made by anybody and its reader is large, so plan/docread.py starts this with caps on memory and time and nothing of the app.
Answers dict(blocks, pictures) or dict(error): "bad", "password", "pages" (too many), "chars" (too long), "scan" (no words)."""
import io
import json
import sys

NEAR = 3                                                       # points: two edges this close are one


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


def _table(found):
    """(the rows, the left edges of the columns) of a table that was found: a merged cell is a wider or taller box, and the
    places it covers are None; a place without a box is blank"""
    boxes = [(c, text) for row, texts in zip(found.rows, found.extract()) for c, text in zip(row.cells, texts) if c]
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


def _words_of(row):
    return [c and c["text"] for c in row]


def _page(page):
    """(blocks of a page in their order from the top, whether it holds only a picture); a table has its column edges in "x" """
    page = page.filter(_once())
    found = [f for f in page.find_tables() if f.cells]
    boxes = [f.bbox for f in found]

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
        rows, xs = _table(f)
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
    blocks, pictures, size = [], [], 0
    for page in pdf.pages:
        if size + sum(1 for c in page.chars if not c["text"].isspace()) > 2 * chars:       # (twice: some letters are printed twice)
            return dict(error="chars")
        new, picture = _page(page)
        if picture:
            pictures.append(page.page_number)
        size += sum(len(b["text"]) if "text" in b else sum(len(c["text"]) for row in b["rows"] for c in row if c) for b in new)
        if size > chars:
            return dict(error="chars")
        _join(blocks, new)
        page.close()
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
