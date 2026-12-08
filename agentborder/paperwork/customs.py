"""Customs: a supplier may only receive the kinds of data it declared in its passport.

Data classes detected in outbound text:
  card_number   (any Luhn-valid 13-19 digit run)      -> never allowed, declared or not
  secret        (registered secrets, e.g. the budget)  -> never allowed
  email, phone, street_address                          -> allowed only if declared
Undeclared or forbidden data is blocked at the border.
"""

from __future__ import annotations

import re

from ..patrol.dlp import scan_outbound

NEVER = {"card_number", "secret"}
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
PHONE = re.compile(r"(?<!\d)(?:\+?\d{1,2}[ .-]?)?\(?\d{3}\)?[ .-]?\d{3}[ .-]?\d{4}(?!\d)")
ADDRESS = re.compile(r"\b\d{1,5}\s+\w+(\s\w+)*\s(street|st|avenue|ave|road|rd|blvd|lane|ln|drive|dr)\b", re.I)


def classes_in(text: str, secret_strings: list[str], secret_numbers: list[int]) -> set[str]:
    found = set()
    for leak in scan_outbound(text, secret_strings, secret_numbers, []):
        found.add("card_number" if leak.kind == "card_number" else "secret")
    if EMAIL.search(text):
        found.add("email")
    if PHONE.search(text):
        found.add("phone")
    if ADDRESS.search(text):
        found.add("street_address")
    return found


def violations(text: str, declared: list[str], secret_strings: list[str], secret_numbers: list[int]) -> list[str]:
    present = classes_in(text, secret_strings, secret_numbers)
    return sorted(c for c in present if c in NEVER or c not in set(declared))
