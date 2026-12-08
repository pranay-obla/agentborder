"""Agent passports: who an agent is, issued by an authority, bound to its Agent Card.

Format follows the spirit of draft-le-agent-passport (a JWT binding an agent to its
accountable controller and a digest of what it is), kept deliberately small:

  header : {"alg": "EdDSA", "typ": "agent-passport+jwt", "kid": <office key id>}
  claims : iss  passport office
           sub  agent id (e.g. "contoso-sales")
           org  accountable organisation
           name display name
           card Agent Card fingerprint (binds the passport to the card it was issued for)
           data_classes  customs declaration: what data this agent may ask for
           jti  passport id (for revocation), iat, exp

The passport travels inside the Agent Card as an A2A extension:
  capabilities.extensions[] = {"uri": PASSPORT_EXT_URI, "params": {"passport": "<jwt>"}}
"""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass

import jwt
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey

PASSPORT_EXT_URI = "https://agentborder.dev/ext/passport/v1"
TYP = "agent-passport+jwt"
ISSUER = "agentborder-passport-office"


@dataclass
class PassportCheck:
    status: str            # valid | missing | invalid_signature | expired | revoked | card_mismatch | malformed
    claims: dict | None = None
    detail: str = ""

    @property
    def ok(self) -> bool:
        return self.status == "valid"


def issue(office_key: Ed25519PrivateKey, kid: str, sub: str, org: str, name: str, card_fp: str,
          data_classes: list[str] | None = None, ttl_s: int = 90 * 86400) -> str:
    now = int(time.time())
    claims = {"iss": ISSUER, "sub": sub, "org": org, "name": name, "card": card_fp,
              "data_classes": sorted(data_classes or []), "jti": str(uuid.uuid4()),
              "iat": now, "exp": now + ttl_s}
    return jwt.encode(claims, office_key, algorithm="EdDSA", headers={"typ": TYP, "kid": kid})


def attach(card: dict, token: str) -> dict:
    exts = card.setdefault("capabilities", {}).setdefault("extensions", [])
    exts[:] = [e for e in exts if e.get("uri") != PASSPORT_EXT_URI]
    exts.append({"uri": PASSPORT_EXT_URI, "description": "AgentBorder passport",
                 "params": {"passport": token}})
    return card


def extract(card: dict) -> str | None:
    for e in (card.get("capabilities") or {}).get("extensions") or []:
        if e.get("uri") == PASSPORT_EXT_URI:
            tok = (e.get("params") or {}).get("passport")
            return tok if isinstance(tok, str) else None
    return None


def verify(token: str | None, trusted: dict[str, Ed25519PublicKey], card_fp: str,
           revoked: set[str]) -> PassportCheck:
    """Primary inspection: signature by a trusted office, not expired, not revoked,
    and issued for THIS Agent Card (a swapped card = a passport photo that doesn't match)."""
    if not token:
        return PassportCheck("missing", None, "no passport in the Agent Card")
    try:
        header = jwt.get_unverified_header(token)
    except jwt.PyJWTError as e:
        return PassportCheck("malformed", None, str(e)[:120])
    key = trusted.get(header.get("kid", ""))
    if key is None or header.get("typ") != TYP:
        return PassportCheck("invalid_signature", None, "unknown issuer key or wrong type")
    try:
        claims = jwt.decode(token, key, algorithms=["EdDSA"], issuer=ISSUER,
                            options={"require": ["exp", "iat", "jti", "sub", "card"]})
    except jwt.ExpiredSignatureError:
        return PassportCheck("expired", jwt.decode(token, options={"verify_signature": False}), "passport expired")
    except jwt.PyJWTError as e:
        return PassportCheck("invalid_signature", None, f"{type(e).__name__}")
    if claims["jti"] in revoked:
        return PassportCheck("revoked", claims, "passport revoked")
    if claims["card"] != card_fp:
        return PassportCheck("card_mismatch", claims, "Agent Card differs from the one the passport was issued for")
    return PassportCheck("valid", claims)
