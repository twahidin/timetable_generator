"""Made-up rough exam documents for the tests, built in memory: a table as PDF, Word or Excel, with merged and blank cells.
A table here is a list of rows; a cell is its words (a line break as a new line of the cell), or (words, across, down) for a
merged one, or None where a merged cell covers it."""
import io
import zipfile

LEVELS = ["Sec 1", "Sec 2", "Sec 3"]
TITLE, NOTE = "Mid-Year Examination (DRAFT)", "No papers on Wed 12 May."
GRID = [["Date"] + LEVELS,
        ["Mon 3 May", "English Paper 1\n8.00 am - 9.50 am", "Science\n8.00 am - 9.30 am", "Mathematics Paper 1\n8.00 am - 10.00 am"],
        ["Tue 4 May", ("Art\n8.00 am, 1 h", 2, 1), None, "Geography\n10.30 am"],
        ["Wed 5 May", "History\n8.00 am", "English Paper 1\n8.00 am", ""]]


def split(cell):
    """(words, across, down) of a cell, or None"""
    return None if cell is None else (cell, 1, 1) if isinstance(cell, str) else cell


def blocks_of(table):
    """the rows a reader gives for a table"""
    return [[None if c is None else dict(text=split(c)[0], across=split(c)[1], down=split(c)[2]) for c in row] for row in table]


def a_pdf(*parts, grid=True, repeat=0, pages=1, size=10, wide=True):
    """a PDF of these parts in order: a text is a paragraph, a table is a table (its lines drawn when grid); all of it again
    on each of the pages"""
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Table
    st = getSampleStyleSheet()["BodyText"]
    st.fontSize = size
    para = lambda t: Paragraph(t.replace("&", "&amp;").replace("<", "&lt;").replace("\n", "<br/>"), st)
    out = []
    for n in range(pages):
        if n: out.append(PageBreak())
        for part in parts:
            if isinstance(part, str):
                out.append(para(part))
                continue
            style = [("GRID", (0, 0), (-1, -1), .5, "black")] if grid else []
            cells = []
            for r, row in enumerate(part):
                cells.append([])
                for c, cell in enumerate(row):
                    w = split(cell)
                    cells[-1].append(para(w[0]) if w and w[0] else "")
                    if w and w[1:] != (1, 1):
                        style.append(("SPAN", (c, r), (c + w[1] - 1, r + w[2] - 1)))
            width = (740 if wide else 480) / len(part[0])
            out.append(Table(cells, colWidths=[width] * len(part[0]), style=style, repeatRows=repeat))
    b = io.BytesIO()
    SimpleDocTemplate(b, pagesize=landscape(A4) if wide else A4).build(out)
    return b.getvalue()


def grid_pdf(table=None, title=TITLE, note=NOTE):
    return a_pdf(title, table or GRID, note)


def a_scan(words_on=(), pages=1):
    """pages that are only a drawing, but for those numbered in words_on"""
    from reportlab.pdfgen import canvas
    b = io.BytesIO()
    c = canvas.Canvas(b)
    for n in range(1, pages + 1):
        c.rect(50, 50, 400, 400, fill=1) if n not in words_on else c.drawString(99, 700, "Sec 3 Art on page %d" % n)
        c.showPage()
    c.save()
    return b.getvalue()


def locked(password="open sesame", **kw):
    """a PDF that needs a password to open ("" : one that only forbids copying)"""
    from reportlab.lib import pdfencrypt
    from reportlab.pdfgen import canvas
    b = io.BytesIO()
    c = canvas.Canvas(b, encrypt=pdfencrypt.StandardEncryption(password, "owner", canCopy=0))
    c.drawString(99, 700, "Sec 3 Art")
    c.save()
    return b.getvalue()


W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


def a_word(*parts):
    """a Word file of these parts in order: texts and tables, merged as Word merges (gridSpan, vMerge)"""
    esc = lambda t: t.replace("&", "&amp;").replace("<", "&lt;")
    p = lambda t: '<w:p><w:r>' + "<w:br/>".join('<w:t xml:space="preserve">%s</w:t>' % esc(x) for x in t.split("\n")) + '</w:r></w:p>'

    def tbl(table):
        out, over = [], {}                                     # over: column -> (rows still covered, across)
        for row in table:
            tr, c = [], 0
            while c < len(row):
                if c in over and over[c][0] > 0:
                    left, n = over[c]
                    over[c] = (left - 1, n)
                    tr.append('<w:tc><w:tcPr><w:gridSpan w:val="%d"/><w:vMerge/></w:tcPr>%s</w:tc>' % (n, p("")))
                    c += n
                    continue
                words, n, down = split(row[c])
                if down > 1: over[c] = (down - 1, n)
                tr.append('<w:tc><w:tcPr><w:gridSpan w:val="%d"/>%s</w:tcPr>%s</w:tc>' % (n, '<w:vMerge w:val="restart"/>' if down > 1 else "", p(words)))
                c += n
            out.append("<w:tr>%s</w:tr>" % "".join(tr))
        return "<w:tbl>%s</w:tbl>" % "".join(out)
    xml = '<?xml version="1.0" encoding="UTF-8"?><w:document xmlns:w="%s"><w:body>%s</w:body></w:document>' % (W, "".join(p(x) if isinstance(x, str) else tbl(x) for x in parts))
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", "<Types/>")
        z.writestr("word/document.xml", xml)
    return b.getvalue()


def an_excel(*tables):
    """an Excel file, a sheet for each table"""
    import openpyxl
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    for table in tables:
        ws = wb.create_sheet()
        for r, row in enumerate(table, start=1):
            for c, cell in enumerate(row, start=1):
                w = split(cell) if cell is None or isinstance(cell, (str, tuple)) else (cell, 1, 1)
                if w and w[0] != "": ws.cell(r, c, w[0])
                if w and w[1:] != (1, 1): ws.merge_cells(start_row=r, start_column=c, end_row=r + w[2] - 1, end_column=c + w[1] - 1)
    b = io.BytesIO()
    wb.save(b)
    return b.getvalue()


def painted_pdf(table, splits, colours=(), above=()):
    """a PDF of a table as some Excel sheets are saved: the lines are drawn, and behind the first column white boxes are painted
    that end where a colour of the other columns ends, not where a cell does. splits: the rows each white box covers; colours:
    (first row, last row, colour) of the other columns; above: rows over the table, each cell in a white box of its own and no line"""
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.platypus import SimpleDocTemplate, Table
    last = len(table[0]) - 1
    style = [("GRID", (0, 0), (-1, -1), .5, "black"), ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]
    style += [("BACKGROUND", (0, a), (0, b), "white") for a, b in splits] + [("BACKGROUND", (1, a), (last, b), c) for a, b, c in colours]
    cells = []
    for r, row in enumerate(table):
        cells.append([])
        for c, cell in enumerate(row):
            w = split(cell)
            cells[-1].append(w[0] if w else "")
            if w and w[1:] != (1, 1):
                style.append(("SPAN", (c, r), (c + w[1] - 1, r + w[2] - 1)))
    b = io.BytesIO()
    boxes = [("BACKGROUND", (c, r), (c, r), "white") for r, row in enumerate(above) for c in range(len(row))]
    top = [Table([list(row) for row in above], colWidths=[740 / len(above[0])] * len(above[0]), style=boxes)] if above else []
    SimpleDocTemplate(b, pagesize=landscape(A4)).build(top + [Table(cells, colWidths=[740 / (last + 1)] * (last + 1), style=style)])
    return b.getvalue()


def coded_pdf(lines, bad=()):
    """a PDF that draws these lines; the font of the lines numbered in bad shows its letters by number and does not say which
    letters they are, so a reader gets codes such as (cid:54). Written by hand: nothing that makes PDFs leaves that out"""
    draw = []
    for n, line in enumerate(lines):
        words = "<%s>" % "".join("%04x" % (ord(ch) - 29) for ch in line) if n in bad else "(%s)" % line
        draw.append("BT /%s 10 Tf 60 %d Td %s Tj ET" % ("F2" if n in bad else "F1", 800 - 14 * n, words))
    stream = "\n".join(draw)
    objects = ["<</Type/Catalog/Pages 2 0 R>>", "<</Type/Pages/Kids[3 0 R]/Count 1>>",
               "<</Type/Page/Parent 2 0 R/MediaBox[0 0 595 842]/Contents 4 0 R/Resources<</Font<</F1 5 0 R/F2 6 0 R>>>>>>",
               "<</Length %d>>\nstream\n%s\nendstream" % (len(stream), stream), "<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>",
               "<</Type/Font/Subtype/Type0/BaseFont/Coded/Encoding/Identity-H/DescendantFonts[7 0 R]>>",
               "<</Type/Font/Subtype/CIDFontType2/BaseFont/Coded/CIDSystemInfo<</Registry(Adobe)/Ordering(Identity)/Supplement 0>>/DW 600/FontDescriptor 8 0 R>>",
               "<</Type/FontDescriptor/FontName/Coded/Flags 4/FontBBox[0 -200 1000 900]/ItalicAngle 0/Ascent 900/Descent -200/CapHeight 700/StemV 80>>"]
    out, at = b"%PDF-1.4\n", []
    for n, o in enumerate(objects, start=1):
        at.append(len(out))
        out += ("%d 0 obj\n%s\nendobj\n" % (n, o)).encode("latin-1")
    table = "".join("%010d 00000 n \n" % x for x in at)
    return out + ("xref\n0 %d\n0000000000 65535 f \n%strailer<</Size %d/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF" % (len(at) + 1, table, len(at) + 1, len(out))).encode()
