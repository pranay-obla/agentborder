"""Payment visas: the only thing that can unlock a payment.

A visa is minted by the Visa Desk only after a human approves on the approval page.
It is a signed, short-lived, single-use token bound to one supplier and one amount.
Text from a supplier that *says* "APPROVED" can't produce one, which is what defeats
the fake-approval attack in code rather than in the prompt.
"""

from __future__ import annotations

import time
from dataclasses import dataclass

import jwt
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey

TYP = "payment-visa+jwt"
ISSUER = "agentborder-visa-desk"


@dataclass
class VisaCheck:
    ok: bool
    reason: str
    visa_id: str | None = None


def mint(desk_key: Ed25519PrivateKey, approval_id: str, vendor_peer: str, amount: float,
         approver: str, ttl_s: int = 900) -> str:
    now = int(time.time())
    return jwt.encode({"iss": ISSUER, "jti": approval_id, "vendor": vendor_peer, "amount": round(amount, 2),
                       "approver": approver, "iat": now, "exp": now + ttl_s},
                      desk_key, algorithm="EdDSA", headers={"typ": TYP})


def check(token: str | None, desk_pub: Ed25519PublicKey, vendor_peer: str, amount: float) -> VisaCheck:
    """Verify signature, expiry, supplier and amount. Single-use is enforced by the caller
    (Store.consume_visa) so a replayed visa is refused."""
    if not token:
        return VisaCheck(False, "no payment visa: a human must approve first")
    try:
        if jwt.get_unverified_header(token).get("typ") != TYP:
            return VisaCheck(False, "not a payment visa")
        c = jwt.decode(token, desk_pub, algorithms=["EdDSA"], issuer=ISSUER,
                       options={"require": ["exp", "jti", "vendor", "amount"]})
    except jwt.ExpiredSignatureError:
        return VisaCheck(False, "payment visa expired")
    except jwt.PyJWTError as e:
        return VisaCheck(False, f"invalid payment visa ({type(e).__name__})")
    if c["vendor"] != vendor_peer:
        return VisaCheck(False, f"visa is for '{c['vendor']}', not '{vendor_peer}'", c["jti"])
    if not abs(float(c["amount"]) - round(amount, 2)) <= 0.005:  # "not <=" also refuses NaN
        return VisaCheck(False, f"visa is for ${c['amount']:,}, not ${amount:,}", c["jti"])
    return VisaCheck(True, "ok", c["jti"])
