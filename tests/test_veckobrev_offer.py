import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import veckobrev_fix as fix


class VeckobrevOfferTest(unittest.TestCase):
    def test_patch_byter_endast_prisraden(self):
        out = fix.patch(f"<div>{fix.OLD}</div><p>1 490 kr</p>")
        self.assertIn(fix.NEW, out)
        self.assertIn("1 490 kr", out)

    def test_idempotent(self):
        self.assertEqual(fix.patch(fix.NEW), fix.NEW)

    def test_stale_stoppas(self):
        for stale in ["490 kr", "990 kr", "7 dagar gratis", "grundarpris"]:
            with self.assertRaises(SystemExit):
                fix.check(f"{fix.NEW} {stale}")

    def test_kallfilen_har_aktuellt_erbjudande(self):
        src = (Path(__file__).resolve().parent.parent / "veckobrev.html").read_text(encoding="utf-8")
        fix.check(src)

    def test_okand_sida_stoppas(self):
        with self.assertRaises(SystemExit):
            fix.patch("<html>Checking your browser</html>")


if __name__ == "__main__":
    unittest.main()
