"""Shared by the no-names tests: scan(folder) says which files, folders and archives hold the sentinel word anywhere, through the site's
own nonames.holds (tests/test_no_names_scan.py proves each kind is seen), and watch_models() records what the PDF and export functions are
handed (page text of a PDF is a TrueType subset, so it cannot be searched in the bytes)."""
import contextlib, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import nonames  # noqa: E402

SENT = "Zyxwvqponm"
_WORDS = nonames.Words([SENT])


def _walk(x):
    """True when the sentinel is in any string, key or value of x (as a whole word)"""
    return _WORDS.walk(x)


def scan(folder):
    """the paths, relative to folder, of every file or folder that holds the sentinel: in its own name or anywhere in what it holds (nonames.holds)"""
    return nonames.holds(folder, _WORDS)


class _Watch:
    def __init__(self): self.calls, self.held = [], []
    def dirty(self):
        """the names of the calls whose arguments held the sentinel"""
        return list(self.held)


NAMES = ("export_all", "write_pdfs", "student_view", "code_slips_pdf")


@contextlib.contextmanager
def watch_models():
    """wrap export_all, write_pdfs, student_view and code_slips_pdf (in ttgen.export and where store, students and app have
    imported them) so each call's arguments are looked at for the sentinel; yields the record"""
    from ttgen import export as E
    w, undo = _Watch(), []
    for name in NAMES:
        orig = getattr(E, name)
        def make(orig=orig, name=name):
            def wrapper(*a, **k):
                w.calls.append(name)
                if _walk(list(a)) or _walk(k): w.held.append(name)
                return orig(*a, **k)
            wrapper.__wrapped__ = orig
            return wrapper
        wrapped = make()
        for modname in ("ttgen.export", "store", "students", "app"):
            mod = sys.modules.get(modname)    # only a module the test has already imported
            if mod is not None and getattr(mod, name, None) is orig:
                setattr(mod, name, wrapped); undo.append((mod, name, orig))
    try: yield w
    finally:
        for mod, name, orig in undo: setattr(mod, name, orig)
