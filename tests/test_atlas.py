import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "atlas" / "scripts"))
import build
import patch_home


class AtlasTest(unittest.TestCase):
    def test_slug_tar_bort_svenska_tecken(self):
        self.assertEqual(build.slug("Västra Götaland"), "vastra-gotaland")
        self.assertEqual(build.slug("Bygg & anläggning"), "bygg-och-anlaggning")

    def test_kopare_rensas(self):
        self.assertEqual(build.clean_buyer("Region Skåne, Koncernstab inköp"), "Region Skåne")
        self.assertEqual(build.clean_buyer("Trafikverket Myndighet"), "Trafikverket")

    def test_stats_raknar_ett_anbud_bland_kanda(self):
        rows = [{"bids": 1, "winners": ["A AB"], "value": None, "pub": None},
                {"bids": 3, "winners": ["B AB"], "value": None, "pub": None},
                {"bids": None, "winners": ["a ab"], "value": None, "pub": None}]
        s = build.stats(rows)
        self.assertEqual((s["n"], s["with_bids"], s["median"], s["single"], s["suppliers"]), (3, 2, 2, 0.5, 2))

    def test_bara_bolag_visas_som_vinnare(self):
        rows = [{"winners": ["Anna Andersson", "Exempel AB"]}] * 2
        self.assertEqual(build.top_winners(rows), [("Exempel AB", 2)])

    def test_vinnaretikett_raknar_alla_som_inte_visas(self):
        self.assertEqual(build.winner_label(["A AB", "Anna Andersson"]), "A AB +1")
        self.assertEqual(build.winner_label(["A AB", "B AB", "C AB", "Anna Andersson"]), "A AB, B AB +2")
        self.assertEqual(build.winner_label(["Anna Andersson"]), "1 vinnare")
        self.assertEqual(build.winner_label([]), "–")


class OfferTest(unittest.TestCase):
    """Erbjudandetexten på Atlas-sidorna: 14 dagar gratis utan kort, från 290.

    2026-12-12 visade live-sidorna fortfarande "7 dagar gratis (kort krävs)
    ... 990 kr/mån" efter att mallen rättats, eftersom regenereringen bara
    körs efter daily-körningen. Testet låser texten i generatorn; live
    uppdateras vid nästa atlas-körning (dagligen efter daily, eller manuellt
    via workflow_dispatch på anbudsatlas).
    """

    def test_offer_ar_14_dagar_utan_kort_fran_290(self):
        self.assertIn("14 dagar gratis utan kort", build.OFFER)
        self.assertIn("från 290 kr/mån", build.OFFER)
        self.assertNotIn("7 dagar", build.OFFER)
        self.assertNotIn("990", build.OFFER)

    def test_headerknapp_ar_14_dagar(self):
        src = (Path(build.__file__).read_text())
        self.assertIn("Prova 14 dagar gratis utan kort", src)
        self.assertNotIn("Prova 7 dagar", src)

    def test_strukturerad_data_pris_290(self):
        offers = [x["offers"] for x in patch_home.LD if "offers" in x]
        self.assertEqual([o["price"] for o in offers], ["290"])


class RobotsTest(unittest.TestCase):
    CURRENT = ("User-agent: *\nAllow: /\nSitemap: https://kommunradar.online/sitemap.xml\n"
               "Sitemap: https://kommunradar.online/sitemap-atlas-1.xml\n")

    def test_ny_vag_ger_inga_dubbletter_och_behaller_ovrigt(self):
        out = patch_home.robots_for(self.CURRENT, 2)
        self.assertEqual(out.count("sitemap-atlas-1.xml"), 1)
        self.assertIn("sitemap-atlas-2.xml", out)
        self.assertNotIn("sitemap-atlas-3.xml", out)
        self.assertIn("Sitemap: https://kommunradar.online/sitemap.xml\n", out)
        self.assertIn("Allow: /", out)


if __name__ == "__main__":
    unittest.main()
