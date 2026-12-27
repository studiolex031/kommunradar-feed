"""Fixar två konverteringsfel på den publicerade startsidan: hero-knappen scrollar resultatet i vy,
och gaten erbjuder ett gratis e-postflöde före kortkravet.

Läser index.html som den ligger LIVE på servern (repots version är bara en basmall och får aldrig
publiceras – den saknar prisplaner och Blueberry). Varje ändring läggs inom markörerna
<!--sp:s--> och <!--sp:e-->, och skriptet tar först bort en tidigare version av dem. Kan köras
hur mång gånger som helst utan att röra prissektionen (<!--pp:s-->) eller något annat.

Användning: python scripts/site_patch.py <in.html> <ut.html>
"""
import re
import sys

LEAD_OLD = '<p class="lead">Kommunen, regionen och staten köper för miljarder varje månad. Kommunradar hittar de affärer som passar <b>din bransch i ditt län</b> — och mejlar dem till dig varje morgon.</p>'
LEAD_NEW = '<p class="lead">Kommunradar hittar affären. <b>Blueberry Station</b> hjälper dig vinna den — AI:n läser 50–200 sidor förfrågningsunderlag åt dig och ger go/no-go med ska-kraven på sidhänvisning, innan du lagt en hel dag på anbudet. Resten mejlas till dig varje morgon.</p>'
S, E = "<!--sp:s-->", "<!--sp:e-->"
GA_S, GA_E = "<!--ga:s-->", "<!--ga:e-->"  # äldre GA-block, tas bort vid patchning
CONSENT_S, CONSENT_E = "<!--kr-consent:s-->", "<!--kr-consent:e-->"

# Cookie-Paket A (2026-12-23): GA laddas aldrig direkt. Consent-modulen
# (/media/cookie-consent.js, publiceras av deploy.yml) visar banner, sparar valet i
# kr_cookie_consent och laddar GA först efter statistik-samtycke. Händelserna
# nedan går via window.gtag-stubben i consent-modulen och tappas tyst utan
# samtycke. checkout_start med stale värde 990 är borttagen; begin_checkout
# skickas av checkout-prefill.js/site.js.
CONSENT_SNIPPET = (
    CONSENT_S +
    "<script>window.__CONSENT_CONFIG__={cookieName:'kr_cookie_consent',gaId:'G-64NBW3KQKJ',"
    "brand:'Kommunradar',policyUrl:'/integritet.html',theme:'kommunradar'};</script>"
    '<script src="/media/cookie-consent.js"></script>'
    "<script>document.addEventListener('click',function(e){var g=e.target.closest('#gatego');"
    "if(g&&window.gtag)gtag('event','lead_submit');});</script>"
    + CONSENT_E
)

# 1. Hero-knappen renderar resultatet under vikningen utan att visa något. Scrolla dit istället.
GO_OLD = "$('go').onclick=search;"
GO_NEW_V1 = "$('go').onclick=()=>{search();$('res').scrollIntoView({behavior:'smooth',block:'start'})};"
GO_NEW = "$('go').onclick=()=>{search();if(window.gtag)gtag('event','hero_search');$('res').scrollIntoView({behavior:'smooth',block:'start'})};"

# 2. Gaten ledde rakt till Stripe. Nu: gratis e-postfångst först, Pro som alternativ.
GATE_OLD = '''<a class="btn y" href="${E(CFG.paymentLink||'#pris')}">Starta bevakning →</a>'''
GATE_NEW = (
    '<div class="gfree">'
    '<input id="gatemail" type="email" inputmode="email" autocomplete="email" '
    'placeholder="din@f&#246;retag.se" aria-label="E-postadress">'
    '<button class="btn y" id="gatego" type="button">F&#229; alla ${fmt(hits.length)} i mejlen – gratis</button>'
    '</div>'
    '<p class="meta" style="margin-top:10px">Gratis veckobrev &middot; inget kort &middot; avsluta n&#228;r du vill. '
    'Eller <a href="${E(CFG.paymentLink||\'#pris\')}" style="text-decoration:underline">prova Pro ${TD} dagar gratis</a>.</p>'
)

STYLE = (
    "<style>\n"
    ".gfree{display:flex;gap:8px;margin-top:14px;flex-wrap:wrap}\n"
    ".gfree input{flex:1;min-width:0;background:#0e1530;color:#fff;border:1px solid var(--line);"
    "border-radius:12px;padding:12px 14px;font:600 16px system-ui,sans-serif;outline:0}\n"
    ".gfree input:focus{border-color:#fbbf24}\n"
    ".gfree .btn{white-space:nowrap}\n"
    "@media(max-width:560px){.gfree{flex-direction:column}.gfree .btn{width:100%}}\n"
    "</style>"
)

SCRIPT = r"""
<script>
(function(){
  var cfg=window.KOMMUNRADAR||{};
  function go(){
    var m=document.getElementById('gatemail');if(!m)return;
    var em=m.value.trim();
    if(!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(em)){m.focus();m.style.borderColor='#fb7185';return}
    var base=cfg.freeLink||'/veckobrev.html';
    var sep=base.indexOf('?')>-1?'&':'?';
    location.href=base+sep+(cfg.freeLink?'prefilled_email=':'email=')+encodeURIComponent(em);
  }
  document.addEventListener('click',function(e){if(e.target.closest('#gatego'))go()});
  document.addEventListener('keydown',function(e){if(e.key==='Enter'&&e.target&&e.target.id==='gatemail'){e.preventDefault();go()}});
})();
</script>
"""

BLOCK = S + STYLE + SCRIPT + E


def patch(html: str) -> str:
    # Ta bort tidigare version av våra ändringar (både sp-blocket och ga-blocket).
    for ms, me in ((GA_S, GA_E), (CONSENT_S, CONSENT_E), (S, E)):
        start = 0
        while True:
            a = html.find(ms, start)
            if a < 0:
                break
            b = html.find(me, a)
            if b < 0:
                sys.exit("Markör %s utan %s – inget ändrat." % (ms, me))
            html = html[:a] + html[b + len(me):]
            start = a
    # Cookie-Paket A: Google Fonts bort (systemtypsnitt i stället), så
    # besökarens IP inte skickas till Google vid sidladdning.
    html = re.sub(r'<link[^>]+fonts\.(?:googleapis|gstatic)\.com[^>]*>\n?', "", html)
    html = html.replace("\n\n</body>", "\n</body>")
    html = html.replace("\n\n</head>", "\n</head>")

    if GO_NEW in html:
        pass
    elif GO_NEW_V1 in html:
        html = html.replace(GO_NEW_V1, GO_NEW, 1)
    elif GO_OLD in html:
        html = html.replace(GO_OLD, GO_NEW, 1)
    else:
        sys.exit("Hittade varken hero-knappens gamla eller nya onclick – sidan ser annorlunda ut. Inget ändrat.")

    if GATE_OLD in html:
        html = html.replace(GATE_OLD, GATE_NEW, 1)
    elif '<div class="gfree">' in html or 'data-checkout' in html:
        # Nuvarande live-gate (checkout-prefill, verifierad 2026-12-27) använder
        # data-checkout-knappar i stället för e-postgaten. Behåll den orörd;
        # consent-blocket nedan är det enda som läggs till.
        pass
    else:
        sys.exit("Hittade varken gatens gamla eller nya formulär – sidan ser annorlunda ut. Inget ändrat.")

    if LEAD_OLD in html:
        html = html.replace(LEAD_OLD, LEAD_NEW, 1)

    j = html.rfind("</head>")
    if j >= 0:
        html = html[:j].rstrip() + "\n" + CONSENT_SNIPPET + "\n" + html[j:]
    i = html.rfind("</body>")
    if i < 0:
        sys.exit("Hittade inget </body> – inget ändrat.")
    html = html[:i].rstrip() + "\n" + BLOCK + "\n" + html[i:]
    return html


def main() -> None:
    src, dst = sys.argv[1], sys.argv[2]
    html = open(src, encoding="utf-8").read()
    out = patch(html)
    assert out.count(GO_NEW) >= 1
    assert (out.count("<div class=\"gfree\">") == 1
            and out.count("id=\"gatemail\"") == 1) or "data-checkout" in out
    assert out.count(BLOCK) == 1
    assert out.count(CONSENT_S) == 1 and out.count(CONSENT_E) == 1
    assert "googletagmanager" not in out, "GA får aldrig laddas före samtycke!"
    assert "checkout_start" not in out and "value:990" not in out
    assert "fonts.googleapis" not in out and "fonts.gstatic" not in out, "Google Fonts kvar!"
    assert out.count('<section id="pris">') == html.count('<section id="pris">'), "Prissektionen rörd!"
    assert out.count("<!--pp:s-->") == html.count("<!--pp:s-->"), "Prismarkörer rörda!"
    open(dst, "w", encoding="utf-8").write(out)
    print("Startsidan uppdaterad:", dst)


if __name__ == "__main__":
    main()
