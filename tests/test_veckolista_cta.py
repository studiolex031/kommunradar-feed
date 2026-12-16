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

def test_veckolista_text_exact_och_svensk_locale():
    # Godkänd förhandsvisning 2026-12-16: gratis veckolista torsdagar,
    # aldrig provperiodens "varje morgon"/"gratis i 14 dagar" i CTA-blocket.
    krav = {
        "pilotsida": ["Gratis veckolista varje torsdag", "bygg/fastighet i Halland + nordvästra Skåne",
                      "Signaler, inte komplett bevakning", "Ingen spam", "avregistrera när som helst"],
        "widget": ["Gratis veckolista torsdagar", "Halland + NV Skåne",
                   "Signaler, inte komplett bevakning", "Ingen spam", "avregistrera när som helst"],
        "konkurrenskoll": ["Gratis veckolista varje torsdag", "bygg/fastighet i Halland + nordvästra Skåne",
                           "Signaler, inte komplett bevakning", "Ingen spam", "avregistrera när som helst",
                           "14 dagar gratis utan kort, från 290 kr/mån"],
    }
    for kalla, f in FILES.items():
        t = f.read_text()
        block = t.split("<!--veckolista-cta:s-->")[1].split("<!--veckolista-cta:e-->")[0]
        for fras in krav[kalla]:
            assert fras in block, (kalla, fras)
        assert "varje morgon" not in block.lower(), kalla
        assert "gratis i 14 dagar" not in block.lower(), kalla
        assert 'name="locale" value="sv"' in block, kalla
        assert 'name="locale" value="en"' not in t, kalla
        assert 'lang="sv"' in block, kalla
