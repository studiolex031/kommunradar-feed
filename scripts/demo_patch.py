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
    return html


def main() -> None:
    src, dst = sys.argv[1], sys.argv[2]
    html = open(src, encoding="utf-8").read()
    out = patch(html)
    assert out.count(S) == 1 and out.count(E) == 1, "Formulärblocket saknas/dubblerat!"
    assert out.count("krdf-form") >= 2
    assert "Starta 14 dagar gratis utan kort" in out
    assert "Från 290 kr/mån efter provperioden" in out
    assert out.count("<!--pp:s-->") == html.count("<!--pp:s-->"), "Prismarkörer rörda!"
    assert out.count('<section id="pris">') == html.count('<section id="pris">'), "Prissektionen rörd!"
    for stale in ("7 dagar gratis", "990 kr"):
        assert out.count(stale) <= html.count(stale), "Stale erbjudande infört: " + stale
    # Idempotens: en andra körning ska ge exakt samma resultat.
    assert patch(out) == out, "Patchen är inte idempotent!"
    open(dst, "w", encoding="utf-8").write(out)
    print("Startsidan uppdaterad:", dst)


if __name__ == "__main__":
    main()
