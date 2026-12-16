import pathlib, re
ROOT = pathlib.Path(__file__).resolve().parent.parent
FILES = {
    "pilotsida": ROOT / "atlas/static/signaler-under-trosklarna.html",
    "widget": ROOT / "atlas/static/widget-upphandlingar.html",
    "konkurrenskoll": ROOT / "atlas/static/konkurrenskoll.html",
}

def test_cta_on_all_surfaces():
    for kalla, f in FILES.items():
        t = f.read_text()
        assert "<!--veckolista-cta:s-->" in t, kalla
        assert 'name="EMAIL"' in t and 'name="email_address_check"' in t, kalla
        assert 'name="locale" value="sv"' in t, kalla
        assert "sibforms.com" in t, kalla  # Brevo-formulärets endpoint, aldrig platshållare
        assert "__BREVO_FORM_ACTION__" not in t, kalla

def test_marking_and_offer():
    for f in FILES.values():
        t = f.read_text()
        assert "inte komplett bevakning" in t
        assert "14 dagar gratis utan kort" in t and "290 kr/mån" in t
        assert not re.search(r"(?<!1 )(?<!\d)490 kr", t)
        assert "990 kr" not in t and "7 dagar gratis" not in t and "grundarpris" not in t.lower()

def test_kalla_per_yta():
    assert 'name="KALLA" value="pilotsida"' in FILES["pilotsida"].read_text()
    assert 'name="KALLA" value="konkurrenskoll"' in FILES["konkurrenskoll"].read_text()
    w = FILES["widget"].read_text()
    assert 'id="vlKalla" value="widget"' in w and "'widget:'+partner" in w
