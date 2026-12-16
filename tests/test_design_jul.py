import pathlib, re, subprocess, sys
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

def test_demo_patch_kors_som_skript(tmp_path):
    # Workflowen kör "python scripts/demo_patch.py live.html index.out.html".
    # Regression: julblocket definierades efter main-guarden, så skriptet
    # kraschade med NameError trots att import-testerna var gröna.
    live = tmp_path / "live.html"; out = tmp_path / "index.out.html"
    live.write_text("<html>\n<body>\n<h1>K</h1>\n<!--pp:s-->\n"
                    "<section id=\"pris\">290 690 1 490</section>\n</body></html>")
    r = subprocess.run([sys.executable, str(ROOT / "scripts/demo_patch.py"),
                        str(live), str(out)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    t = out.read_text()
    assert t.count("<!--jul:s-->") == 1 and "God jul från Kommunradar" in t
    assert t.count("<!--jul-doors:s-->") == 1 and "1 060 kr/mån" in t
    # Andra körningen (idempotens via CLI) ger exakt samma fil.
    out2 = tmp_path / "index.out2.html"
    r2 = subprocess.run([sys.executable, str(ROOT / "scripts/demo_patch.py"),
                         str(out), str(out2)], capture_output=True, text=True)
    assert r2.returncode == 0, r2.stderr
    assert out2.read_text() == t

def test_juldorrar_fore_prisblocket_aven_nar_pp_sitter_sent():
    # Regression 2026-12-16: på live-sidan sitter <!--pp:s--> efter
    # prisblock/FAQ/sidfot/demoformulär, så dörrarna hamnade längst ned.
    import demo_patch as dp
    live = ("<html>\n<body>\n<h1>K</h1>\n"
            "<section id=\"pris\">Lokal 290 Pro 690 Företag 1 490 kr/mån</section>\n"
            "<section>FAQ</section>\n<footer>Sidfot</footer>\n"
            "<form id=\"kr-demo-form\"></form>\n<!--pp:s-->\n</body></html>")
    out = dp.patch(live)
    assert out.count("<!--jul-doors:s-->") == 1
    assert out.find("<!--jul-doors:s-->") < out.find('<section id="pris">')
    assert out.find("1 060 kr/mån") < out.find('<section id="pris">')
    assert "14 dagar gratis utan kort" in out
    assert not re.search(r"(?<!1 )(?<!\d)490 kr", out)
    assert "990 kr" not in out and "7 dagar gratis" not in out
    assert dp.patch(out) == out
