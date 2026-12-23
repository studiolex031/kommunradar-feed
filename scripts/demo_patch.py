"""Demoformulär på den publicerade startsidan (godkänt av Alexander 2026-12-14).

1. Fixar 404 efter "Visa mina missade upphandlingar": det gamla formuläret
   (#kr-demo-form) postar till /api/demo-signup.php och följde redirecten till
   login.kommunradar.online/search som inte finns. Träffarna visas nu på sidan.
2. Sätter in det godkända demoformuläret före prisblocket (förhandsvisning
   kommunradar-demoformular-forhandsvisning-2026-12-14.html): e-post /
   "Vad säljer du?" / län / samtycke, knapp "Starta 14 dagar gratis utan
   kort", "Från 290 kr/mån efter provperioden. 0 kr idag, inget kort krävs."
   Formuläret postar till samma /api/demo-signup.php (Brevo-listan
   "Kommunradar demo" + välkomstserie).

Kör mot live-filen (som site_patch.py), är idempotent, rör aldrig
prissektionen (<!--pp:s-->) eller något annat. Repots index.html får aldrig
publiceras – workflowen hämtar live-filen, patchar och FTP-publicerar.

Användning: python scripts/demo_patch.py <in.html> <ut.html>
"""
import sys

OLD = "if (d.ok && d.redirect) { window.location.href = d.redirect; return; }"
NEW = (
    "if (d.ok) { /*dp:v1*/ var q=document.getElementById('q'),ls=document.getElementById('lan'),"
    "fd=new FormData(f),ln=String(fd.get('lan')||'');"
    "if(q)q.value=String(fd.get('nyckelord')||'');"
    "if(ls){ls.value=(ln==='Hela Sverige'?'':ln);}"
    "if(typeof search==='function')search();"
    "msg.textContent='Klart! Här är upphandlingarna som matchar dina sökord just nu.';"
    "btn.disabled=false;var r=document.getElementById('res');if(r)r.scrollIntoView({behavior:'smooth',block:'start'});"
    "if(window.gtag)gtag('event','demo_signup');return; }"
)

S, E = "<!--df:s-->", "<!--df:e-->"

LAN = ["Hela Sverige", "Stockholm", "Uppsala", "Södermanland", "Östergötland",
       "Jönköping", "Kronoberg", "Kalmar", "Gotland", "Blekinge", "Skåne",
       "Halland", "Västra Götaland", "Värmland", "Örebro", "Västmanland",
       "Dalarna", "Gävleborg", "Västernorrland", "Jämtland", "Västerbotten",
       "Norrbotten"]


def form_block(form_id):
    options = "".join('<option value="%s">%s</option>' % (l, l) for l in LAN)
    return (
        S + "\n"
        '<style>.krdf{max-width:760px;margin:28px auto;padding:26px;border:2px solid rgba(251,191,36,.45);'
        'border-radius:22px;background:#0e1530;color:#f4f6fb}'
        '.krdf h2{margin:6px 0 14px}.krdf label{display:block;margin:12px 0 5px;font-weight:700}'
        '.krdf input[type=email],.krdf input[type=text],.krdf select{width:100%;box-sizing:border-box;'
        'padding:14px;border-radius:12px;background:#070b18;color:#fff;border:1px solid rgba(255,255,255,.22);font:inherit}'
        '.krdf .krdf-btn{width:100%;margin-top:16px;padding:16px;border:0;border-radius:14px;background:#fbbf24;'
        'color:#111827;font-weight:900;font-size:17px;cursor:pointer}'
        '.krdf .krdf-btn:disabled{opacity:.6}.krdf .krdf-meta{color:#9aa6c4;margin-top:10px}'
        '.krdf .krdf-consent{display:flex;gap:10px;align-items:flex-start;font-weight:400;margin-top:14px}'
        '.krdf .krdf-msg{margin-top:12px;font-weight:700}</style>\n'
        '<section class="krdf" aria-label="Starta Kommunradar gratis">'
        '<p><b>14 dagar gratis utan kort, från 290 kr/mån</b></p>'
        '<h2>Se dina upphandlingar i morgon bitti</h2>'
        '<form id="' + form_id + '" class="krdf-form" method="post" action="/api/demo-signup.php">'
        '<label for="krdf-email">E-post</label>'
        '<input id="krdf-email" name="email" type="email" required autocomplete="email" placeholder="du@foretaget.se">'
        '<label for="krdf-nyckelord">Vad säljer du?</label>'
        '<input id="krdf-nyckelord" name="nyckelord" type="text" required placeholder="t.ex. städ, bygg, IT">'
        '<label for="krdf-lan">Län</label>'
        '<select id="krdf-lan" name="lan" required><option value="">Välj län</option>' + options + '</select>'
        '<label class="krdf-consent"><input name="samtycke" type="checkbox" value="ja" required>'
        '<span>Ja, skicka min bevakning och välkomstmejl.</span></label>'
        '<button class="krdf-btn" type="submit">Starta 14 dagar gratis utan kort →</button>'
        '<p class="krdf-meta">Från 290 kr/mån efter provperioden. 0 kr idag, inget kort krävs.</p>'
        '<p class="krdf-msg" role="status" aria-live="polite"></p>'
        '</form></section>\n'
        '<script>(function(){var f=document.querySelector(".krdf-form");if(!f||f.dataset.krdf)return;'
        'f.dataset.krdf="1";f.addEventListener("submit",function(ev){ev.preventDefault();'
        'var btn=f.querySelector(".krdf-btn"),msg=f.querySelector(".krdf-msg");btn.disabled=true;'
        'msg.textContent="Skickar…";'
        'fetch("/api/demo-signup.php",{method:"POST",body:new FormData(f),headers:{"Accept":"application/json"}})'
        '.then(function(r){return r.json().catch(function(){return{ok:r.ok}})}).then(function(d){'
        'if(d&&d.ok){msg.textContent="Klart! Din bevakning är igång — välkomstmejlet är på väg. '
        '14 dagar gratis utan kort, från 290 kr/mån efter provperioden.";'
        'if(window.gtag)gtag("event","demo_signup");f.reset();}'
        'else{msg.textContent="Något gick fel. Kontrollera e-postadressen och försök igen.";btn.disabled=false;}})'
        '.catch(function(){msg.textContent="Något gick fel. Försök igen om en stund.";btn.disabled=false;});});})();</script>\n'
        + E + "\n"
    )


def patch(html: str) -> str:
    html = _strip_block(html, JS, JE)
    html = _strip_block(html, "<!--jul-doors:s-->", "<!--jul-doors:e-->")
    html = _re.sub(r"\n{3,}", "\n\n", html)
    # 1. Redirect-fixen för det gamla formuläret, om det finns kvar.
    if "/*dp:v1*/" not in html and OLD in html:
        if html.count(OLD) != 1:
            sys.exit("Redirect-raden finns flera gånger – sidan ser annorlunda ut. Inget ändrat.")
        html = html.replace(OLD, NEW, 1)

    # 2. Ta bort tidigare version av vårt block (idempotent).
    while S in html:
        a = html.find(S)
        b = html.find(E, a)
        if b < 0:
            sys.exit("Markör %s utan %s – inget ändrat." % (S, E))
        rest = html[b + len(E):]
        if rest.startswith('\n'):
            rest = rest[1:]
        html = html[:a] + rest
    html = html.replace("\n\n</body>", "\n</body>")

    # 3. Sätt in formuläret före prisblocket.
    form_id = "kr-demo-form-pris" if 'id="kr-demo-form"' in html else "kr-demo-form"
    block = form_block(form_id)
    for anchor in ("<!--pp:s-->", '<section id="pris">', 'id="pris"'):
        i = html.find(anchor)
        if i >= 0:
            # Backa till början av raden/taggen som innehåller ankaret.
            j = html.rfind("\n", 0, i) + 1
            if anchor == 'id="pris"':
                j = html.rfind("<", 0, i)
            html = html[:j] + block + html[j:]
            break
    else:
        sys.exit("Hittade inget prisblock att sätta formuläret före – inget ändrat.")
    html = patch_jul(html)
    return html


def main() -> None:
    src, dst = sys.argv[1], sys.argv[2]
    html = open(src, encoding="utf-8").read()
    out = patch(html)
    assert out.count(S) == 1 and out.count(E) == 1, "Formulärblocket saknas/dubblerat!"
    assert out.count("krdf-form") >= 2
    assert "Starta 14 dagar gratis utan kort" in out
    assert out.count("<!--jul:s-->") == 1 and "God jul från Kommunradar" in out
    assert out.count("<!--jul-doors:s-->") == 1 and "Anbudsatlasen" in out
    # Placering: dörrar + Mercell-ankare före prisblocket, aldrig efter.
    _pris = out.find('<section id="pris">')
    if _pris >= 0:
        assert out.find("<!--jul-doors:s-->") < _pris, "Juldörrarna efter prisblocket!"
        assert out.find("1 060 kr/mån") < _pris, "Mercell-ankaret efter prisblocket!"
    for _offer in ("14 dagar gratis utan kort", "290", "690", "1 490 kr/mån"):
        assert _offer in out, "Erbjudande saknas: " + _offer
    assert not _re.search(r"(?<!1 )(?<!\d)490 kr", out.split("<!--jul-doors:s-->")[1].split("<!--jul-doors:e-->")[0])
    assert "Från 290 kr/mån efter provperioden" in out
    assert out.count("<!--pp:s-->") == html.count("<!--pp:s-->"), "Prismarkörer rörda!"
    assert out.count("<!--kr-consent:s-->") == html.count("<!--kr-consent:s-->"), "Consent-blocket rört!"
    assert out.count("cookie-consent.js") == html.count("cookie-consent.js"), "Consent-skriptet rört!"
    assert out.count('<section id="pris">') == html.count('<section id="pris">'), "Prissektionen rörd!"
    for stale in ("7 dagar gratis", "990 kr"):
        assert out.count(stale) <= html.count(stale), "Stale erbjudande infört: " + stale
    # Idempotens: en andra körning ska ge exakt samma resultat.
    assert patch(out) == out, "Patchen är inte idempotent!"
    open(dst, "w", encoding="utf-8").write(out)
    print("Startsidan uppdaterad:", dst)



# --- Juldesign 2026 (godkänd av Alexander 2026-12-16) ---
# Julband/snö/guld + tre gratisdörrar på startsidan, samma brand som Atlasen.
# Säsongslagret tas bort senast 2027-01-07 (ägare: agenten) genom att ta bort
# detta block och köra workflowen startsida-demoformular igen.
import re as _re

JS, JE = "<!--jul:s-->", "<!--jul:e-->"

JUL_BLOCK = (
    JS + "\n"
    "<style>.kr-julband{background:linear-gradient(90deg,#5c0f16,#8f1d27 30%,#b8860b 50%,#8f1d27 70%,#5c0f16);"
    "color:#fff7e0;text-align:center;padding:9px 14px;font-weight:700;position:relative;z-index:50;"
    "font-family:Inter,system-ui,-apple-system,'Segoe UI',Roboto,sans-serif}"
    ".kr-julband .kr-star{color:#ffe08a;display:inline-block;animation:kr-tw 2.6s ease-in-out infinite}"
    ".kr-snow{position:fixed;inset:0;pointer-events:none;z-index:49;overflow:hidden}"
    ".kr-flake{position:absolute;top:-12px;color:#fff;animation:kr-fall linear infinite;text-shadow:0 0 6px #bfe6ff}"
    "@keyframes kr-fall{to{transform:translateY(110vh) translateX(4vw) rotate(320deg)}}"
    "@keyframes kr-tw{0%,100%{opacity:.45;transform:scale(.92)}50%{opacity:1;transform:scale(1.12)}}"
    "@media(prefers-reduced-motion:reduce){.kr-flake,.kr-julband .kr-star{animation:none!important}}"
    ".kr-doors{max-width:1040px;margin:34px auto;padding:0 18px;color:#eef5fd}"
    ".kr-doors h2{text-align:center}.kr-doorgrid{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:16px;margin:18px 0}"
    ".kr-door{display:block;text-decoration:none;color:inherit;background:linear-gradient(160deg,rgba(28,66,110,.55),rgba(10,32,58,.78));"
    "border:1px solid rgba(120,180,230,.25);border-radius:22px;padding:24px;box-shadow:0 24px 60px rgba(0,0,0,.4),inset 0 1px 0 rgba(255,255,255,.08)}"
    ".kr-door b{color:#2fd4e8}.kr-door .kr-icon{color:#ffc61a;font-size:1.5rem}</style>\n"
    '<div class="kr-julband"><span class="kr-star">✦</span> God jul från Kommunradar — '
    "14 dagar gratis utan kort, från 290 kr/mån. Ingen moms tillkommer. "
    '<span class="kr-star">✦</span></div>\n'
    '<div class="kr-snow" id="kr-snow" aria-hidden="true"></div>\n'
    "<script>(function(){var s=document.getElementById('kr-snow');if(!s||s.dataset.kr)return;s.dataset.kr='1';"
    "for(var i=0;i<60;i++){var f=document.createElement('span');f.className='kr-flake';"
    "f.textContent=Math.random()<.18?'✦':'•';f.style.left=(Math.random()*100)+'vw';"
    "f.style.fontSize=(8+Math.random()*13)+'px';f.style.animationDuration=(7+Math.random()*9)+'s';"
    "f.style.animationDelay=(-Math.random()*12)+'s';f.style.opacity=(.3+Math.random()*.6);s.appendChild(f);}})();</script>\n"
    + JE + "\n"
)

DOORS = (
    "<!--jul-doors:s-->\n"
    '<section class="kr-doors" aria-label="Gratis verktyg">'
    "<h2>Tre dörrar in — alla gratis att öppna ✦</h2>"
    '<div class="kr-doorgrid">'
    '<a class="kr-door" href="/upphandlingar/?utm_source=design-jul&utm_medium=home&utm_campaign=design-jul-2026">'
    '<div class="kr-icon">✦</div><h3>Anbudsatlasen</h3><p>Konkurrens per län, bransch och köpare. '
    "Gratis statistik ur TED — 23 % fick bara ett anbud, medianen är 3.</p><b>Utforska Atlasen →</b></a>"
    '<a class="kr-door" href="/upphandlingar/konkurrenskoll/?utm_source=design-jul&utm_medium=home&utm_campaign=design-jul-2026">'
    '<div class="kr-icon">✦</div><h3>Konkurrenskoll</h3><p>Välj län och bransch, få median anbud och '
    "andel enanbud direkt. Verktyget jättarna gömmer bakom säljmöte.</p><b>Kör konkurrenskollen →</b></a>"
    '<a class="kr-door" href="/upphandlingar/signaler-under-trosklarna/?utm_source=design-jul&utm_medium=home&utm_campaign=design-jul-2026">'
    '<div class="kr-icon">✦</div><h3>Signaler under trösklarna</h3><p>Pilot för Halland + nordvästra Skåne: '
    "kommunernas upphandlingsplaner, ärligt märkt — inte komplett bevakning.</p><b>Se signalerna →</b></a>"
    "</div>"
    '<p style="text-align:center;opacity:.85">Priset står här, inte i en offert: Lokal 290 / Pro 690 / '
    "Företag 1 490 kr/mån, 14 dagar gratis utan kort, ingen moms tillkommer. Jämför gärna: Mercells "
    "publicerade svenska nivåer börjar på 1 060 kr/mån (kontrollerat 2026-12-16).</p></section>\n"
    "<!--jul-doors:e-->\n"
)


def _strip_block(html, start, end):
    while start in html:
        a = html.find(start)
        b = html.find(end, a)
        if b < 0:
            sys.exit("Markör %s utan %s – inget ändrat." % (start, end))
        rest = html[b + len(end):]
        if rest.startswith("\n"):
            rest = rest[1:]
        html = html[:a] + rest
    return html


def patch_jul(html: str) -> str:
    html = _strip_block(html, JS, JE)
    html = _strip_block(html, "<!--jul-doors:s-->", "<!--jul-doors:e-->")
    m = _re.search(r"<body[^>]*>", html)
    if not m:
        sys.exit("Hittar ingen <body> för julbandet – inget ändrat.")
    rest = html[m.end():]
    if rest.startswith("\n"):
        rest = rest[1:]
    html = html[:m.end()] + "\n" + JUL_BLOCK + rest
    # Dörrarna ska ligga FÖRE prisblocket (godkänd förhandsvisning).
    # Ankra mot själva prissektionen: på live-sidan sitter <!--pp:s-->
    # sent (efter pris/FAQ/sidfot), så pp-ankaret ensamt placerade
    # dörrarna längst ned. Ligger pp:s direkt före prissektionen
    # infogas före markören, annars direkt före sektionen.
    m = _re.search(r'<section[^>]*\bid="pris"', html)
    if m:
        j = html.rfind("\n", 0, m.start()) + 1
        pp = html.rfind("<!--pp:s-->", 0, m.start())
        if pp >= 0 and not html[pp + len("<!--pp:s-->"):m.start()].strip():
            j = html.rfind("\n", 0, pp) + 1
        html = html[:j] + DOORS + html[j:]
    elif "<!--pp:s-->" in html:
        i = html.find("<!--pp:s-->")
        j = html.rfind("\n", 0, i) + 1
        html = html[:j] + DOORS + html[j:]
    else:
        sys.exit("Hittade inget prisblock för juldörrarna – inget ändrat.")
    return html


if __name__ == "__main__":
    main()
