"""Ed25519 signing keys for the Passport Office and the Visa Desk, kept on disk (durable).

In the cloud, where an instance's disk is temporary, a key comes from an environment variable
filled from Secret Manager: AB_KEY_<FILE NAME> holding the PEM (AB_KEY_PASSPORT_OFFICE,
AB_KEY_VISA_DESK). Every instance then signs and verifies with the same keys.
"""

from __future__ import annotations

import os
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey


def env_name(path: str | Path) -> str:
    return "AB_KEY_" + Path(path).stem.upper()


def load_or_create(path: str | Path) -> Ed25519PrivateKey:
    p = Path(path)
    pem = os.environ.get(env_name(p), "").strip()
    if pem:
        key = serialization.load_pem_private_key(pem.encode(), password=None)
        assert isinstance(key, Ed25519PrivateKey)
        return key
    if p.exists():
        key = serialization.load_pem_private_key(p.read_bytes(), password=None)
        assert isinstance(key, Ed25519PrivateKey)
        return key
    p.parent.mkdir(parents=True, exist_ok=True)
    key = Ed25519PrivateKey.generate()
    p.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                    serialization.NoEncryption()))
    p.chmod(0o600)
    return key


def public_pem(key: Ed25519PrivateKey) -> bytes:
    return key.public_key().public_bytes(serialization.Encoding.PEM,
                                         serialization.PublicFormat.SubjectPublicKeyInfo)


def load_public(pem: bytes) -> Ed25519PublicKey:
    key = serialization.load_pem_public_key(pem)
    assert isinstance(key, Ed25519PublicKey)
    return key
