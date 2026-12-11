"""Återställning 2026-12-11: live-startsidan renderade tom efter patch.

Skriver repots index.html (tre prisnivåer, samma design) som startsida,
i stället för att patcha den trasiga live-filen.
"""
import sys


def main():
    src, dst = sys.argv[1], sys.argv[2]
    html = open("index.html", encoding="utf-8").read()
    assert "290 kr" in html and "690 kr" in html and "1 490 kr" in html
    assert "990 kr" not in html
    if "<!--pp:s-->" not in html:
        html = html.replace("</body>", "<!--pp:s--><!--pp:e--></body>", 1)
    open(dst, "w", encoding="utf-8").write(html)
    print("Återställd startsida från repot:", dst)


if __name__ == "__main__":
    main()
