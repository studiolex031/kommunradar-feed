#!/usr/bin/env python3
"""Genererar veckoutkast fran leads.json."""
import json
import os
from datetime import date, timedelta
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LEADS = os.path.join(ROOT, "leads.json")
OUTDIR = os.path.join(ROOT, "content")


def main():
    os.makedirs(OUTDIR, exist_ok=True)
    with open(LEADS, encoding="utf8") as f:
        data = json.load(f)
    leads = data.get("leads", [])
    today = date.today()
    since = (today - timedelta(days=7)).isoformat()
    recent = [l for l in leads if (l.get("published") or "") >= since]
    if len(recent) < 5:
        recent = leads[:30]
    def val(x):
        try:
            return int(x.get("value_sek") or 0)
        except Exception:
            return 0
    recent.sort(key=val, reverse=True)
    top = recent[:10]
    by_region = Counter()
    for l in top:
        regs = l.get("regions") or ([l.get("region")] if l.get("region") else [])
        for r in regs:
            if r:
                by_region[r] += 1
    out_lines = []
    out_lines.append("# Veckoutkast - exempelupphandlingar (genererat " + today.isoformat() + ")")
    out_lines.append("")
    out_lines.append("Anvandning: kopiera till inlagg/mejl och lagg till UTM-lankar.")
    out_lines.append("")
    out_lines.append("## Forslag pa rubrik")
    out_lines.append("- \"Exempel: upphandlingar denna vecka som kan passa er bransch\"")
    out_lines.append("")
    out_lines.append("## Exempel (topp)")
    for i, l in enumerate(top, 1):
        title = (l.get("title") or "").strip()
        buyer = (l.get("buyer") or "").strip()
        pub = l.get("published") or "okant datum"
        deadline = l.get("deadline") or "okant"
        v = l.get("value_sek")
        vtxt = (format(int(v), ",").replace(",", " ") + " kr") if v else "varde ej angivet"
        regions = ", ".join(l.get("regions") or ([l.get("region")] if l.get("region") else [])) or "okant lan"
        url = l.get("url") or ""
        out_lines.append(str(i) + ". **" + title + "**")
        out_lines.append("   - Upphandlare: " + buyer)
        out_lines.append("   - Omrade: " + regions)
        out_lines.append("   - Publicerad: " + pub + ", sista dag: " + deadline + ", uppskattat varde: " + vtxt)
        if url:
            out_lines.append("   - Kalla: " + url)
        out_lines.append("")
    if by_region:
        out_lines.append("## Vanligaste omraden")
        for reg, cnt in by_region.most_common(5):
            out_lines.append("- " + reg + ": " + str(cnt))
        out_lines.append("")
    out_lines.append("## CTA")
    out_lines.append("- \"Testa 7 dagar (kort i kassan, inget dragning under provet): https://kommunradar.online/?utm_source=linkedin&utm_medium=social&utm_campaign=veckoexempel\"")
    out_lines.append("- \"Gratis veckobrev: https://kommunradar.online/#pris\"")
    out_lines.append("")
    out_lines.append("---")
    out_lines.append("Genererat fran leads.json (" + str(len(leads)) + " totalt). Granska innan publicering.")
    out_path = os.path.join(OUTDIR, "vecko_utkast_" + today.isoformat() + ".md")
    with open(out_path, "w", encoding="utf8") as f:
        f.write("\n".join(out_lines))
    print("Wrote:", out_path)


if __name__ == "__main__":
    main()