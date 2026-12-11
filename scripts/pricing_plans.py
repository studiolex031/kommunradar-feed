"""Publicerar startsidan: upphandlingsversion, tre nivåer, Blueberry, prefill.

Godkänd förhandsvisning 2026-12-11. Utgår från repots index.html,
lägger in Blueberry Station-presentationen (link_app) och
checkout-prefill, och skriver resultatet som live-startsida.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import checkout_prefill_patch
import link_app


def main():
    src, dst = sys.argv[1], sys.argv[2]
    html = open("index.html", encoding="utf-8").read()
    html = link_app.patch(html)
    html = checkout_prefill_patch.patch(html, "20261211")
    ga = '<!--ga:s--><script async src="https://www.googletagmanager.com/gtag/js?id=G-64NBW3KQKJ"></script><script>window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments)}gtag(\'js\',new Date());gtag(\'config\',\'G-64NBW3KQKJ\');</script><!--ga:e-->'
    if "G-64NBW3KQKJ" not in html:
        html = html.replace("</head>", ga + "</head>", 1)
    html = html.replace("7 dagar gratis", "14 dagar gratis utan kort").replace("7 dagar", "14 dagar")
    assert "14 dagar gratis utan kort" in html
    html = html.replace("if(CFG.trialDays===0)$('trialli').remove();else if(CFG.trialDays>0)$('trialli').textContent=`Prova gratis i ${CFG.trialDays} dagar`;", "const _tl=$('trialli');if(_tl)_tl.textContent='Prova gratis i 14 dagar utan kort';")
    html = html.replace("0 kr idag. Kort anges i kassan, första dragningen efter 14 dagar.", "0 kr idag. Inget kort krävs, första dragningen efter 14 dagar om du fortsätter.")
    html = html.replace("Betalningsmetod och faktureringsadress krävs för att starta provperioden.", "Inget kort krävs för att starta provperioden.")
    assert 'id="blueberry"' in html
    assert "checkout-prefill.js" in html
    assert "290 kr" in html and "690 kr" in html and "1 490 kr" in html
    assert "990 kr" not in html
    if "<!--pp:s-->" not in html:
        html = html.replace("</body>", "<!--pp:s--><!--pp:e--></body>", 1)
    open(dst, "w", encoding="utf-8").write(html)
    print("Startsida med Blueberry och prefill:", dst)


if __name__ == "__main__":
    main()
