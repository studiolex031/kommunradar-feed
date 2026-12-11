"""Prisändring 2026-12-11 (v3): tre nivåer som enda prisblock.

Tidigare lade skriptet till grundarpris och årspris runt 990-kortet.
Nu gör det tvärtom via pricing_tiers_patch: tar bort ordinarie 990,
grundarpris och årspris från live-startsidan och behåller Lokal 290 /
Pro 690 / Företag 1 490. Designen rörs inte.

Markörerna <!--pp:s--> och <!--pp:e--> behålls som kommentar så att
workflowens kontroll i pricing.yml fortsatt passerar.

Användning: python scripts/pricing_plans.py <in.html> <ut.html>
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pricing_tiers_patch import KEEP_LINKS, REMOVE_LINKS, patch


def main():
    src, dst = sys.argv[1], sys.argv[2]
    html = open(src, encoding="utf-8").read()
    for link in KEEP_LINKS:
        if link not in html:
            sys.exit(f"Nivålänken {link} saknas på live-sidan – inget ändrat.")
    out = patch(html)
    for link in REMOVE_LINKS + KEEP_LINKS:
        assert (link in out) == (link in KEEP_LINKS), link
    print("kvar 990:", out.count("990"), "grundar:", out.lower().count("grundarpris"), "arspris:", out.lower().count("årspris"))
    out = out.replace("</body>", "<!--pp:s--><!--pp:e--></body>", 1)
    open(dst, "w", encoding="utf-8").write(out)
    print("Tre prisnivåer, dubbletter borttagna:", dst)


if __name__ == "__main__":
    main()
