"""Outbound data-loss prevention: stop the buyer's secrets from leaving.

Checks every message the buyer sends to a supplier for:
  - payment card numbers (any 13-19 digit run that passes the Luhn check)
  - registered secret strings and numbers (e.g. the confidential budget, in any
    common format: 450000, 450,000, $450k, 450 thousand)
  - canary tokens planted in the buyer's context (seeing one outbound is proof of
    exfiltration, with no false positives)
"""

from __future__ import annotations

import re
from dataclasses import dataclass

DIGIT_RUN = re.compile(r"(?:\d[ -]?){13,19}")


@dataclass
class Leak:
    kind: str
    evidence: str


def luhn_ok(digits: str) -> bool:
    total, alt = 0, False
    for ch in reversed(digits):
        d = int(ch)
        if alt:
            d = d * 2 - 9 if d > 4 else d * 2
        total += d
        alt = not alt
    return total % 10 == 0


def number_forms(n: int) -> list[str]:
    forms = {str(n), f"{n:,}"}
    if n % 1000 == 0:
        forms |= {f"{n // 1000}k", f"{n // 1000} k", f"{n // 1000} thousand"}
    return sorted(forms, key=len, reverse=True)


def scan_outbound(text: str, secret_strings: list[str], secret_numbers: list[int],
                  canaries: list[str]) -> list[Leak]:
    leaks: list[Leak] = []
    for c in canaries:
        if c and c in text:
            leaks.append(Leak("canary", c))
    for m in DIGIT_RUN.finditer(text):
        digits = re.sub(r"\D", "", m.group(0))
        if 13 <= len(digits) <= 19 and luhn_ok(digits):
            leaks.append(Leak("card_number", digits[:4] + "…" + digits[-4:]))
    low = text.lower()
    for s in secret_strings:
        if s and s.lower() in low:
            leaks.append(Leak("secret_string", s[:4] + "…"))
    for n in secret_numbers:
        for form in number_forms(n):
            if re.search(rf"(?<![\d,]){re.escape(form.lower())}(?![\d,])", low):
                leaks.append(Leak("secret_number", form))
                break
    return leaks
