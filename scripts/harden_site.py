#!/usr/bin/env python3
"""Fas 4-härdning av kommunradar.online: .htaccess-headrar + villkor-fallback.

Körs av workflowet harden på LIVE-filer hämtade via FTPS – aldrig på repots
kopior (repots villkor.html har gammalt pris och får aldrig deployas).
Alla ändringar är idempotenta mellan markörer. Skriptet vägrar (exit 1)
om live-villkoren inte visar aktuella priser, så workflowet avbryts före
uppladdning.

Användning:
  harden_site.py htaccess <in> <ut>
  harden_site.py villkor <in> <ut> <config.js-live>
"""
import html
import re
import sys

MARK_START = "# --- kommunradar-harden start (Fas 4, hanteras av workflowet harden) ---"
MARK_END = "# --- kommunradar-harden slut ---"

CSP_REPORT_ONLY = (
    "default-src 'self'; "
    "script-src 'self' 'unsafe-inline' https://js.stripe.com https://*.googletagmanager.com; "
    "style-src 'self' 'unsafe-inline'; "
    "img-src 'self' https: data:; "
    "font-src 'self' data:; "
    "connect-src 'self' https://api.stripe.com https://*.google-analytics.com; "
    "frame-src https://js.stripe.com https://hooks.stripe.com https://buy.stripe.com; "
    "form-action 'self' https://buy.stripe.com https://checkout.stripe.com; "
    "base-uri 'self'; frame-ancestors 'self'"
)

HARDEN_BLOCK = f"""{MARK_START}
<IfModule mod_headers.c>
  Header always set Strict-Transport-Security "max-age=31536000; includeSubDomains"
  Header always set X-Content-Type-Options "nosniff"
  Header always set Referrer-Policy "strict-origin-when-cross-origin"
  Header always set Content-Security-Policy-Report-Only "{CSP_REPORT_ONLY}"
</IfModule>
{MARK_END}
"""

# Utkommenterad https-redirect i live-.htaccess (aktiveras bara om den finns
# exakt i den formen OCH sajten bevisligen svarar på https – workflowet
# kontrollerar https före körning och sätter KR_HTTPS_OK=1).
COMMENTED_REDIRECT = re.compile(
    r"^#\s*(RewriteEngine On)\s*\n#\s*(RewriteCond %\{HTTPS\} off)\s*\n#\s*(RewriteRule \^ https://%\{HTTP_HOST\}%\{REQUEST_URI\} \[L,R=301\])\s*$",
    re.MULTILINE,
)


def harden_htaccess(text: str, https_ok: bool) -> tuple[str, list[str]]:
    notes = []
    # Ta bort gammalt block (idempotens), lägg tillbaka uppdaterat sist.
    pattern = re.compile(
        re.escape(MARK_START) + r".*?" + re.escape(MARK_END) + r"\n?", re.DOTALL
    )
    text, removed = pattern.subn("", text)
    if removed:
        notes.append("befintligt harden-block ersatt")
    if https_ok:
        text, n = COMMENTED_REDIRECT.subn(r"\1\n\2\n\3", text, count=1)
        notes.append("https-redirect aktiverad" if n else "ingen utkommenterad https-redirect hittades (lämnad)")
    else:
        notes.append("https ej bevisad – redirect lämnad utkommenterad")
    # Normalisera slutblankrader så upprepade körningar ger exakt samma fil.
    return text.rstrip("\n") + "\n\n" + HARDEN_BLOCK, notes


REQUIRED_PRICE_MARKERS = ["290", "690", "1 490", "14 dagar"]
FORBIDDEN_MARKERS = ["990 kr per månad"]


def parse_company(config_js: str) -> dict:
    """Plocka company-fälten ur live config.js (publika uppgifter)."""
    company = {}
    block = re.search(r"company\s*:\s*\{(.*?)\}", config_js, re.DOTALL)
    if not block:
        return company
    for key in ("name", "orgnr", "email", "phone", "address"):
        m = re.search(rf"{key}\s*:\s*'([^']*)'", block.group(1))
        if m and m.group(1).strip():
            company[key] = m.group(1).strip()
    return company


def harden_villkor(text: str, company: dict) -> tuple[str, list[str]]:
    notes = []
    for marker in REQUIRED_PRICE_MARKERS:
        if marker not in text:
            raise SystemExit(
                f"AVBRYTER: live-villkoren saknar '{marker}' – fel/stale fil, deployar ingenting."
            )
    for marker in FORBIDDEN_MARKERS:
        if marker in text:
            raise SystemExit(
                f"AVBRYTER: live-villkoren innehåller gammalt pris '{marker}' – deployar ingenting."
            )
    if not company.get("name") or not company.get("email"):
        raise SystemExit("AVBRYTER: namn/e-post saknas i live config.js – kan inte fylla fallback.")

    # Fyll tomma data-co-fält med statisk fallbacktext (syns utan JS;
    # site.js skriver över med samma värden när JS körs). Idempotent:
    # redan fyllda fält lämnas, markörkommentar läggs en gång.
    filled = 0
    for key, value in company.items():
        pattern = re.compile(
            r'(<(?:b|span|a)\b[^>]*\bdata-co="' + key + r'"[^>]*>)\s*(</(?:b|span|a)>)'
        )
        text, n = pattern.subn(
            lambda m: m.group(1) + html.escape(value) + m.group(2), text
        )
        filled += n
    # E-postlänkar ska ha href även utan JS.
    text = re.sub(
        r'<a\b(?![^>]*\bhref=)([^>]*\bdata-co="email"[^>]*)>',
        r'<a href="mailto:' + html.escape(company["email"], quote=True) + r'"\1>',
        text,
    )
    marker = "<!-- kommunradar-harden: statisk företagsfallback (Fas 4) -->"
    if marker not in text:
        text = text.replace("</main>", marker + "\n</main>", 1) if "</main>" in text else text + "\n" + marker + "\n"
    notes.append(f"{filled} data-co-fält fyllda med statisk fallback")
    return text, notes


def main(argv: list[str]) -> int:
    if len(argv) < 4:
        print(__doc__)
        return 2
    mode, src, dst = argv[1], argv[2], argv[3]
    text = open(src, encoding="utf-8", errors="replace").read()
    if mode == "htaccess":
        import os

        out, notes = harden_htaccess(text, https_ok=os.environ.get("KR_HTTPS_OK") == "1")
    elif mode == "villkor":
        if len(argv) < 5:
            print("villkor kräver <config.js-live> som fjärde argument")
            return 2
        company = parse_company(open(argv[4], encoding="utf-8", errors="replace").read())
        out, notes = harden_villkor(text, company)
    else:
        print(f"okänt läge: {mode}")
        return 2
    open(dst, "w", encoding="utf-8").write(out)
    for note in notes:
        print(note)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
