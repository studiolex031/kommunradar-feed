"""AVVÄPNAD 2026-12-23 (cookie-Paket A).

Den här filen byggde tidigare startsidan från repots index.html och skrev
över den live-sida som patchats fram på servern (julband, demoformulär,
tre dörrar, samtyckesbanner m.m. hade raderats), och injekterade Google
Analytics utan samtycke. Det får aldrig hända igen.

Startsidan ägs av live-filen på Simply.com och patchas bara av
site_patch.py / demo_patch.py / link_app.py / checkout_prefill_patch.py,
som alla utgår från den hämtade live-filen och bevarar consent-blocket
(<!--kr-consent:s--> ... <!--kr-consent:e-->).

Skriptet gör därför ingenting annat än att stoppa med ett felmeddelande,
så att en oavsiktlig körning (push eller manuell dispatch) aldrig kan
skriva över live-startsidan. Workflowen pricing.yml är samtidigt satt
till manuell dispatch utan publiceringssteg.
"""
import sys


def main():
    sys.exit(
        "pricing_plans.py är avväpnad (2026-12-23): den får aldrig bygga "
        "startsidan från repots index.html eller skriva över live-sidan. "
        "Inget ändrat, inget publicerat."
    )


if __name__ == "__main__":
    main()
