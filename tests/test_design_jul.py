import pathlib, re, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
FILES = [ROOT/"atlas/static/konkurrenskoll.html", ROOT/"atlas/static/signaler-under-trosklarna.html",
         ROOT/"atlas/static/troskelkalkylator.html", ROOT/"veckobrev.html"]
def test_julband_pa_alla_ytor():
    for f in FILES:
        t = f.read_text(); assert "God jul från Kommunradar" in t and "kr-snow" in t, f
    build = (ROOT/"atlas/scripts/build.py").read_text()
    assert "God jul från Kommunradar och Anbudsatlasen" in build and "JUL_SNOW" in build
    widget = (ROOT/"atlas/static/widget-upphandlingar.html").read_text()
    assert "GOD JUL" in widget
def test_erbjudande_exakt_och_inget_stale():
    for f in FILES + [ROOT/"atlas/scripts/build.py"]:
        t = f.read_text()
        assert "14 dagar gratis utan kort" in t, f
        assert not re.search(r"(?<!1 )(?<!\d)490 kr", t), f
        assert "990 kr" not in t and "7 dagar gratis" not in t, f
def test_mercell_ankare_med_datum():
    t = (ROOT/"atlas/static/konkurrenskoll.html").read_text()
    assert "1 060 kr/mån" in t and "2026-12-16" in t
def test_startsida_jul_idempotent():
    import demo_patch as dp
    live = ("<html>\n<body>\n<h1>K</h1>\n<!--pp:s-->\n<section id=\"pris\">290 690 1 490</section>\n"
            "<form id=\"kr-demo-form\"></form>\n<script>" + dp.OLD + "</script>\n</body></html>")
    out = dp.patch(live)
    assert out.count("<!--jul:s-->") == 1 and "God jul från Kommunradar" in out
    assert "Anbudsatlasen" in out and "1 060 kr/mån" in out
    assert dp.patch(out) == out
