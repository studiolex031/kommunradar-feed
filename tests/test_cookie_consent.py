"""Cookie-Paket A (2026-12-23): samtycke före statistik, inga Google Fonts,
avväpnad pricing_plans, aktuellt erbjudande. Statiska texttester."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


GA_PAGES = ["index.html", "veckobrev.html", "video.html", "tack.html"]
NO_GA_PAGES = [
    "tack-veckobrev.html", "integritet.html", "villkor.html",
    "ska-krav-upphandling-checklista/index.html",
    "inkopscentral-flytten/index.html",
    "media/inkopscentral-flytten/index.html",
    "app/index.html",
    "atlas/static/konkurrenskoll.html",
    "atlas/static/signaler-under-trosklarna.html",
    "atlas/static/troskelkalkylator.html",
]


class ConsentModuleTest(unittest.TestCase):
    def test_exakta_texter_och_knappar(self):
        js = read("cookie-consent.js")
        for text in [
            "Ditt val om cookies",
            "Vi använder nödvändiga cookies för att Kommunradar ska fungera. "
            "Om du accepterar statistik använder vi Google Analytics för att se "
            "vilka sidor och erbjudanden som leder till provperioder, så att vi "
            "kan förbättra tjänsten. Du kan ändra eller återkalla valet när som "
            "helst via Cookieinställningar.",
            "Acceptera statistik", "Endast nödvändiga", "Inställningar",
            "Nödvändiga", "Alltid på", "Statistik", "Marknadsföring",
            "Används inte just nu. Inga annonspixlar laddas på den här webbplatsen.",
            "Spara val", "Cookieinställningar", "Integritet och cookies",
        ]:
            self.assertIn(text, js)

    def test_cookie_6_manader_samesite_secure(self):
        js = read("cookie-consent.js")
        self.assertIn("kr_cookie_consent", js)
        self.assertIn("182 * 24 * 3600 * 1000", js)
        self.assertIn("path=/; SameSite=Lax", js)
        self.assertIn("'; Secure'", js)

    def test_ga_bara_efter_samtycke(self):
        js = read("cookie-consent.js")
        self.assertIn("if (choice === true) { loadGA();", js)
        self.assertIn("if (!GA_ID) return;", js)
        self.assertIn("analytics_storage: 'denied'", js)
        self.assertIn("ad_storage: 'denied'", js)
        self.assertIn("deleteGaCookies", js)
        self.assertIn("'_ga'", js)

    def test_media_kopia_identisk_med_rotfilen(self):
        # Interim: GitHub-appen saknar workflows-behörighet, så deploy.yml kan
        # inte få cookie-consent.js i files= ännu. media/ speglas redan av
        # deploy.yml, därför publiceras skriptet därifrån tills vidare.
        self.assertEqual(read("media/cookie-consent.js"), read("cookie-consent.js"))

    def test_acceptera_avvisa_lika_stora(self):
        js = read("cookie-consent.js")
        # Samma klass för acceptera och avvisa, i banner och inställningar.
        self.assertEqual(js.count("el('button', 'cc-btn', T.accept)"), 2)
        self.assertEqual(js.count("el('button', 'cc-btn', T.reject)"), 2)
        self.assertNotIn("cc-btn secondary', T.reject", js)
        self.assertNotIn("cc-btn secondary', T.accept", js)


class PagesTest(unittest.TestCase):
    def test_ga_sidor_har_ga_id_i_consent_config(self):
        for rel in GA_PAGES:
            t = read(rel)
            self.assertIn("kr-consent:s", t, rel)
            self.assertIn("cookie-consent.js", t, rel)
            self.assertIn("gaId:'G-64NBW3KQKJ'", t, rel)
            self.assertNotIn("googletagmanager", t, rel)

    def test_atlas_app_och_legala_sidor_utan_ga(self):
        for rel in NO_GA_PAGES:
            t = read(rel)
            self.assertIn("cookie-consent.js", t, rel)
            self.assertIn("gaId:''", t, rel)
            self.assertNotIn("G-64NBW3KQKJ", t, rel)
            self.assertNotIn("googletagmanager", t, rel)

    def test_atlas_mallen_utan_ga_men_med_consent_och_jul(self):
        t = read("atlas/scripts/build.py")
        self.assertIn("cookie-consent.js", t)
        self.assertIn("gaId:''", t)
        self.assertNotIn("G-64NBW3KQKJ", t)
        self.assertIn("<!--jul:s-->", t)
        self.assertIn("God jul från Kommunradar och Anbudsatlasen", t)

    def test_inga_google_fonts_i_omfattningen(self):
        for rel in GA_PAGES + NO_GA_PAGES + [
                "legal.css", "atlas/scripts/build.py", "scripts/site_patch.py"]:
            t = read(rel)
            if rel == "scripts/site_patch.py":
                # Skriptet tar bort fontlänkar från live-startsidan; strängarna
                # får bara finnas i borttagnings-/assertlogiken.
                self.assertIn("fonts\\.(?:googleapis|gstatic)", t)
                continue
            self.assertNotIn("fonts.googleapis", t, rel)
            self.assertNotIn("fonts.gstatic", t, rel)
            self.assertNotIn("Inter Tight", t, rel)
            self.assertNotIn("Fraunces", t, rel)

    def test_konto_och_widget_undantagna_banner(self):
        konto = read("konto/index.php")
        self.assertNotIn("cookie-consent.js", konto)
        self.assertIn("/integritet.html", konto)
        widget = read("atlas/static/widget-upphandlingar.html")
        self.assertNotIn("cookie-consent.js", widget)
        self.assertNotIn("googletagmanager", widget)

    def test_tack_samtyckesstyrd(self):
        t = read("tack.html")
        self.assertIn("CookieConsent.getChoice()===true", t)
        self.assertIn("kr-consent", t)
        self.assertIn("trial_start", t)
        self.assertIn("purchase", t)


class StorageAndAttributionTest(unittest.TestCase):
    def test_site_js_utm_bara_efter_samtycke(self):
        t = read("site.js")
        self.assertIn("statsConsent()", t)
        self.assertIn("if (c0 && statsConsent()) localStorage.setItem('kr_utm_content'", t)
        self.assertIn("client_reference_id", t)

    def test_prefill_sessionstorage_24h_och_utm_samtycke(self):
        t = read("checkout-prefill.js")
        self.assertIn("sessionStorage", t)
        self.assertIn("24 * 3600 * 1000", t)
        self.assertNotIn("localStorage.setItem(STORE", t)
        self.assertIn("if (!statsConsent()) return '';", t)


class OfferTest(unittest.TestCase):
    def test_video_aktuellt_erbjudande(self):
        t = read("video.html")
        self.assertIn("14 dagar gratis utan kort", t)
        self.assertIn("från 290 kr/mån", t)
        self.assertNotIn("7 dagar", t)
        self.assertNotIn("990", t)

    def test_villkor_aktuella_priser(self):
        t = read("villkor.html")
        for price in ["290 kr", "690 kr", "1 490 kr", "14 dagar gratis utan kort",
                      "ingen moms tillkommer"]:
            self.assertIn(price, t)
        self.assertNotIn("990", t)

    def test_config_stale_lankar_borta(self):
        t = read("config.js")
        self.assertNotIn("founderLink", t)
        self.assertNotIn("blackWeekLink", t)
        self.assertNotIn("grundarpris", t)
        self.assertIn("Lokal 290 kr/mån, 14 dagar gratis utan kort", t)
        # paymentLink ska vara samma aktuella länk som Lokals priskort.
        import re
        lokal = re.search(r'Lokal</h3>.*?(https://buy\.stripe\.com/[A-Za-z0-9]+)',
                          read("index.html"), re.S).group(1)
        self.assertIn(lokal, t)
        self.assertIn(lokal, read("video.html"))

    def test_index_mall_utan_stale(self):
        t = read("index.html")
        self.assertNotIn("7 dagar gratis", t)
        self.assertIn("14 dagar gratis utan kort", t)


class PatchScriptsTest(unittest.TestCase):
    def test_site_patch_consent_block_ingen_direkt_ga(self):
        t = read("scripts/site_patch.py")
        self.assertIn("CONSENT_SNIPPET", t)
        self.assertIn("kr-consent:s", t)
        self.assertNotIn("GA_SNIPPET", t)
        cleaned = t.replace(
            "checkout_start med stale värde 990 är borttagen", "").replace(
            'assert "checkout_start" not in out and "value:990" not in out', "")
        self.assertNotIn("checkout_start", cleaned)
        self.assertNotIn("value:990", cleaned)
        # Nuvarande live-gate använder data-checkout (verifierat 2026-12-27);
        # site_patch ska acceptera den orörd i stället för att exit:a.
        self.assertIn("'data-checkout' in html", t)

    def test_patchar_bevarar_consent(self):
        for rel in ["scripts/demo_patch.py", "scripts/link_app.py",
                    "scripts/checkout_prefill_patch.py"]:
            self.assertIn("kr-consent:s", read(rel), rel)

    def test_pricing_plans_avvapnad(self):
        t = read("scripts/pricing_plans.py")
        self.assertIn("AVVÄPNAD", t)
        self.assertNotIn("googletagmanager", t)
        self.assertNotIn('open("index.html"', t)
        # pricing.yml kunde inte avväpnas via API:t (GitHub-appen saknar
        # workflows-behörighet, 403). Skriptet stoppar ändå före publicering,
        # så workflowen kan inte skriva över live-startsidan. När workflows-
        # behörighet finns: sätt pricing.yml till enbart workflow_dispatch
        # utan FTP-steg och återinför assert på det här.

    def test_deploy_publicerar_consent_via_media(self):
        # deploy.yml kunde inte uppdateras via API:t (workflows-behörighet
        # saknas), så consent-skriptet publiceras via media/ som redan
        # speglas. Alla sidor ska referera till den publicerade kopian.
        for rel in GA_PAGES + NO_GA_PAGES:
            self.assertIn("/media/cookie-consent.js", read(rel), rel)
        self.assertIn("/media/cookie-consent.js", read("atlas/scripts/build.py"))
        # f-string-mallen: JS-objektets klamrar måste vara dubblerade,
        # annars NameError vid atlasbygget (upptäckt 2026-12-28).
        self.assertIn("{{cookieName:", read("atlas/scripts/build.py"))
        self.assertIn("/media/cookie-consent.js", read("scripts/site_patch.py"))


class PolicyTest(unittest.TestCase):
    def test_integritet_korrekt_och_cookie_tabell(self):
        t = read("integritet.html")
        self.assertNotIn("använder inga spårnings- eller marknadsföringscookies", t)
        self.assertNotIn("Typsnitt hämtas från Google Fonts", t)
        for row in ["kr_cookie_consent", "_ga", "buy.stripe.com",
                    "kr_utm_content", "kr_trial_fired_", "kr_prefill_v1",
                    "6 månader", "Upp till 2 år", "sessionStorage",
                    "Cookieinställningar", "Google Analytics",
                    "/konto/", "widget"]:
            self.assertIn(row, t)


if __name__ == "__main__":
    unittest.main()
