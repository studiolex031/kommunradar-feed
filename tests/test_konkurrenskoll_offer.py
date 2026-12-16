import pathlib, re
ROOT = pathlib.Path(__file__).resolve().parent.parent
FILES = [ROOT/"atlas/static/konkurrenskoll.html", ROOT/"atlas/static/widget-upphandlingar.html"]
def text(): return "\n".join(f.read_text() for f in FILES)
def test_offer_present():
    t=text()
    for s in ["290 kr","14 dagar gratis utan kort"]: assert s in t
    assert "690" in FILES[0].read_text() and "1 490" in FILES[0].read_text()
def test_no_stale():
    t=text()
    assert not re.search(r"(?<!1 )(?<!\d)490 kr", t)
    assert "990 kr" not in t and "7 dagar" not in t and "grundarpris" not in t.lower()
def test_no_preview():
    t=text(); assert "FÖRHANDSVISNING" not in t and "utm_medium=preview" not in t

def test_widget_url_under_upphandlingar():
    # atlas.yml speglar bara dist/upphandlingar till servern; widgeten måste ligga där.
    t=text(); assert "https://kommunradar.online/upphandlingar/widget/" in t
    assert "kommunradar.online/widget/" not in t
    build=(ROOT/"atlas/scripts/build.py").read_text()
    assert 'DIST / BASE.lstrip("/") / "widget"' in build
