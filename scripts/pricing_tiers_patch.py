"""Tar bort dubbla prisblock från live-startsidan, utan att röra designen.

Behåller de tre nivåerna Lokal 290 / Pro 690 / Företag 1 490.
Tar bort korten för ordinarie pris 990, grundarpris 490 och årspris 7 900
(igenkända på sina Stripe-länkar) samt gamla pp-markörblock.
Byter 990-CTA:er mot "från 290 kr/mån".
Utgår från index.html som den ligger live på Simply.com.

Användning: python scripts/pricing_tiers_patch.py <in.html> <ut.html>
"""
import re
import sys

REMOVE_LINKS = [
    "https://buy.stripe.com/00weVc9o4gnh0MB8msg7e02",  # ordinarie 990
    "https://buy.stripe.com/7sYeVcbwc5ID9j7fOUg7e03",  # grundarpris 490
    "https://buy.stripe.com/bJe4gy43K2wranb5agg7e04",  # årspris 7 900
]
KEEP_LINKS = [
    "https://buy.stripe.com/eVq3cu6bS4Ezdzn328g7e0y",  # Lokal 290
    "https://buy.stripe.com/3cI00idEkef97aZgSYg7e0z",  # Pro 690
    "https://buy.stripe.com/7sY5kC43K7QL7aZ8msg7e0A",  # Företag 1 490
]

TAG = re.compile(r"<(/?)(div|section|article)\b[^>]*>", re.I)


def div_spans(html):
    """Alla (start, slut) för div/section/article-element, innersta först."""
    stack, spans = [], []
    for m in TAG.finditer(html):
        if m.group(1):
            for i in range(len(stack) - 1, -1, -1):
                if stack[i][1] == m.group(2).lower():
                    spans.append((stack[i][0], m.end()))
                    del stack[i:]
                    break
        elif not m.group(0).endswith("/>"):
            stack.append((m.start(), m.group(2).lower()))
    return sorted(spans, key=lambda s: s[1] - s[0])


def remove_cards(html):
    for link in REMOVE_LINKS:
        while link in html:
            pos = html.find(link)
            removed = False
            for a, b in div_spans(html):
                if a <= pos < b:
                    block = html[a:b]
                    if any(k in block for k in KEEP_LINKS):
                        continue
                    if sum(block.count(r) for r in REMOVE_LINKS) != 1:
                        continue
                    html = html[:a] + html[b:]
                    removed = True
                    break
            if not removed:
                sys.exit(f"Kunde inte avgränsa kortet för {link} – inget ändrat.")
    return html


def patch(html):
    html = re.sub(r"<!--pp:s-->.*?<!--pp:e-->", "", html, flags=re.S)
    html = remove_cards(html)
    replacements = [
        ("Testa 7 dagar – 990 kr/mån", "Testa 7 dagar gratis – från 290 kr/mån"),
        ("Testa 7 dagar - 990 kr/mån", "Testa 7 dagar gratis – från 290 kr/mån"),
        ("Starta 7 dagar gratis – 990 kr/mån", "Testa 7 dagar gratis – från 290 kr/mån"),
        ("Starta bevakning — 990 kr/mån", "Testa 7 dagar gratis – från 290 kr/mån"),
        ("Ordinarie månadsabonnemang och grundarpriset har", "Abonnemangen har"),
        ("ordinarie månadsabonnemang och grundarpriset har", "abonnemangen har"),
    ]
    for old, new in replacements:
        html = html.replace(old, new)
    # Ta bort kvarvarande block som nämner de gamla priserna
    for needle in ("Grundarpris", "grundarpris", "Årspris", "990 kr", "7 900"):
        while needle in html:
            pos = html.find(needle)
            removed = False
            for a, b in div_spans(html):
                if a <= pos < b and not any(k in html[a:b] for k in KEEP_LINKS):
                    html = html[:a] + html[b:]
                    removed = True
                    break
            if not removed:
                html = html.replace(needle, "", 1)
    html = html.replace("990 kr/mån", "från 290 kr/mån").replace("990 kr", "från 290 kr")
    return html


def main():
    src, dst = sys.argv[1], sys.argv[2]
    html = open(src, encoding="utf-8").read()
    for link in KEEP_LINKS:
        if link not in html:
            sys.exit(f"Nivålänken {link} saknas på live-sidan – inget ändrat.")
    out = patch(html)
    for link in REMOVE_LINKS + KEEP_LINKS:
        assert (link in out) == (link in KEEP_LINKS), link
    assert "990 kr" not in out, "990 kr finns kvar"
    assert "Grundarpris" not in out and "grundarpris" not in out
    assert "Årspris" not in out and "7 900" not in out
    open(dst, "w", encoding="utf-8").write(out)
    print("Prisblock städade, tre nivåer kvar:", dst)


if __name__ == "__main__":
    main()
