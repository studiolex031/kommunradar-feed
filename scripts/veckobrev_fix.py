"""Patcha endast prisraden på live veckobrev.html (godkänt 2026-12-16).

Hämtar inget själv: workflowen hämtar live-filen, detta script byter exakt
en rad och kör regressionstestet före uppladdning. Idempotent: redan
patchad fil passerar oförändrad.
"""
import re
import sys
from pathlib import Path

OLD = "Från 490 kr/mån · ingen moms"
NEW = "Från 290 kr/mån · Pro 690 kr/mån · ingen moms · 14 dagar gratis utan kort"
# 1 490 kr är korrekt och ska inte trigga: blockera "1 " före 490.
FORBIDDEN = [r"(?<!\d)(?<!1 )490 kr", r"990 kr", r"7 dagar gratis", r"grundarpris"]


def check(text: str) -> None:
    if NEW not in text:
        raise SystemExit("::error::nya prisraden saknas efter patch")
    for pat in FORBIDDEN:
        if re.search(pat, text, re.IGNORECASE):
            raise SystemExit(f"::error::stale erbjudande kvar: {pat}")


def patch(text: str) -> str:
    if OLD in text:
        if text.count(OLD) != 1:
            raise SystemExit("::error::gamla prisraden förekommer mer än en gång")
        text = text.replace(OLD, NEW)
    elif NEW not in text:
        raise SystemExit("::error::varken gammal eller ny prisrad hittades (WAF-sida?)")
    check(text)
    return text


if __name__ == "__main__":
    src, dst = Path(sys.argv[1]), Path(sys.argv[2])
    dst.write_text(patch(src.read_text(encoding="utf-8")), encoding="utf-8")
    print("veckobrev-fix: ok")
