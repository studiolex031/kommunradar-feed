#!/usr/bin/env python3
"""Tester för scripts/harden_site.py – kör: python3 tests/test_harden_site.py"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
from harden_site import harden_htaccess, harden_villkor, parse_company  # noqa: E402

passed = failed = 0


def check(name, cond):
    global passed, failed
    if cond:
        passed += 1
        print(f"ok   {name}")
    else:
        failed += 1
        print(f"FAIL {name}")


HTACCESS = """<FilesMatch "^(leads\\.json|config\\.js)$">
  Header set Cache-Control "no-cache"
</FilesMatch>
# Tvinga https NÄR SSL-certifikatet är aktivt:
# RewriteEngine On
# RewriteCond %{HTTPS} off
# RewriteRule ^ https://%{HTTP_HOST}%{REQUEST_URI} [L,R=301]
RewriteEngine On
RewriteRule ^inkopscentral-flytten/?$ media/inkopscentral-flytten/index.html [L]
"""

out, notes = harden_htaccess(HTACCESS, https_ok=True)
check("HSTS utan preload", "Strict-Transport-Security" in out and "preload" not in out)
check("nosniff + referrer + CSP report-only", "nosniff" in out
      and "strict-origin-when-cross-origin" in out
      and "Content-Security-Policy-Report-Only" in out)
check("CSP tillåter Stripe + inline (report-only-fas)",
      "js.stripe.com" in out and "'unsafe-inline'" in out)
check("https-redirect aktiverad när https bevisad",
      "\nRewriteCond %{HTTPS} off\n" in out)
check("befintliga regler bevarade", "inkopscentral-flytten" in out and "Cache-Control" in out)

out2, _ = harden_htaccess(out, https_ok=True)
check("idempotent: andra körningen ger samma fil", out2 == out)
check("bara ett harden-block", out2.count("kommunradar-harden start") == 1)

out3, notes3 = harden_htaccess(HTACCESS, https_ok=False)
check("utan https-bevis lämnas redirect utkommenterad",
      "# RewriteCond %{HTTPS} off" in out3)

CONFIG_JS = """window.KOMMUNRADAR = {
  company: {
    name: 'Exempelbolaget AB',
    orgnr: '000000-0000',
    email: 'hej@example.se',
    phone: '+46 00 000 00 00',
    address: 'Exempelgatan 1, 000 00 Exempelstad'
  }
};"""
company = parse_company(CONFIG_JS)
check("company parsas ur config.js", company.get("name") == "Exempelbolaget AB"
      and company.get("email") == "hej@example.se")

VILLKOR_LIVE = """<html><body><main>
<p>Tjänsten tillhandahålls av <b data-co="name"></b>, org.nr <span data-co="orgnr"></span>,
<span data-co="address"></span> ("vi").</p>
<p>Priset är 290 kr för Lokal, 690 kr för Pro och 1 490 kr för Företag.
Nya prenumerationer börjar med 14 dagar gratis utan kort.</p>
<p>Mejla <a data-co="email"></a>.</p>
<footer>© <span data-co="name"></span></footer>
</main></body></html>"""

out, notes = harden_villkor(VILLKOR_LIVE, company)
check("namn ifyllt statiskt (2 ställen)", out.count(">Exempelbolaget AB<") == 2)
check("e-post ifylld + mailto", ">hej@example.se<" in out and 'href="mailto:hej@example.se"' in out)
check("priser orörda", "1 490" in out and "14 dagar" in out)
out2, _ = harden_villkor(out, company)
check("villkor idempotent", out2 == out)

# Stale villkor (repots gamla 990) ska vägras
try:
    harden_villkor(VILLKOR_LIVE.replace("290 kr för Lokal, 690 kr för Pro och 1 490 kr för Företag",
                                        "990 kr per månad"), company)
    check("stale villkor vägras", False)
except SystemExit:
    check("stale villkor vägras", True)

# Saknad prisuppgift vägras
try:
    harden_villkor("<p>14 dagar gratis</p>", company)
    check("villkor utan priser vägras", False)
except SystemExit:
    check("villkor utan priser vägras", True)

print(f"\n{passed} godkända, {failed} underkända")
sys.exit(0 if failed == 0 else 1)
