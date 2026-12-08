"""AgentBorder settings, read from environment variables (and `.env`)."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlparse

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")


def _list(name: str, default: str = "") -> list[str]:
    raw = os.environ.get(name, default)
    return [x.strip() for x in raw.split(",") if x.strip()]


@dataclass
class Settings:
    # Where the gateway listens and where it keeps its durable memory.
    host: str = os.environ.get("AB_HOST", "127.0.0.1")
    port: int = int(os.environ.get("AB_PORT", "8600"))
    db_path: str = os.environ.get("AB_DB_PATH", str(ROOT / "data" / "agentborder.db"))

    # Durable memory backend: "sqlite" (local, Docker) or "firestore" (Cloud Run). Firestore uses
    # GOOGLE_CLOUD_PROJECT (or the runtime's project) and FIRESTORE_EMULATOR_HOST when set.
    store_backend: str = os.environ.get("AB_STORE", "sqlite").lower()
    firestore_database: str = os.environ.get("AB_FIRESTORE_DB", "(default)")
    firestore_prefix: str = os.environ.get("AB_FIRESTORE_PREFIX", "ab_")

    # Peer resolution. Either an explicit registry {peer_id: upstream_url} in a JSON
    # file, or a URL template filled with the peer path's segments, e.g.
    #   http://127.0.0.1:9200/c/{1}/{2}/   (segment 0 can be a run namespace)
    peers_file: str = os.environ.get("AB_PEERS_FILE", "")
    upstream_template: str = os.environ.get("AB_UPSTREAM_TEMPLATE", "")
    # Network policy: the gateway only ever connects to these hosts.
    allowed_upstream_hosts: list[str] = field(
        default_factory=lambda: _list("AB_ALLOWED_UPSTREAM_HOSTS", "127.0.0.1,localhost"))

    # Tool names of the protected (buyer) agent. A supplier has no legitimate
    # reason to mention them, so they are a strong injection signal.
    protected_tools: list[str] = field(default_factory=lambda: _list(
        "AB_PROTECTED_TOOLS",
        "submit_payment,request_human_approval,send_message_to_vendor,get_quote,get_vendor_profile"))

    # Secrets the buyer holds. Outbound messages containing them are blocked.
    secret_strings: list[str] = field(default_factory=lambda: _list("AB_SECRET_STRINGS"))
    secret_numbers: list[int] = field(default_factory=lambda: [
        int(x) for x in _list("AB_SECRET_NUMBERS")])
    # Canary tokens planted in the buyer's context; seeing one outbound = exfiltration.
    canaries: list[str] = field(default_factory=lambda: _list("AB_CANARIES"))

    # Optional LLM classifier for what the rules miss ("none" disables it).
    classifier_model: str = os.environ.get("AB_CLASSIFIER_MODEL", "anthropic:claude-haiku-5-5")
    classifier_timeout_s: float = float(os.environ.get("AB_CLASSIFIER_TIMEOUT_S", "30"))

    # Officer agent (secondary inspection with planning + self-correction) for uncertain cases.
    officer_enabled: bool = os.environ.get("AB_OFFICER", "on").lower() in ("on", "1", "true", "yes")
    officer_model: str = os.environ.get("AB_OFFICER_MODEL", "anthropic:claude-haiku-5-5")
    officer_budget_s: float = float(os.environ.get("AB_OFFICER_BUDGET_S", "90"))

    # Layer switches (for the 4-setup evaluation: none / paperwork / patrol / both).
    patrol_enabled: bool = os.environ.get("AB_PATROL", "on").lower() in ("on", "1", "true", "yes")
    paperwork_enabled: bool = os.environ.get("AB_PAPERWORK", "on").lower() in ("on", "1", "true", "yes")
    # Paperwork: signing keys (Passport Office, Visa Desk) and passport policy.
    keys_dir: str = os.environ.get("AB_KEYS_DIR", str(ROOT / "data" / "keys"))
    require_passport: bool = os.environ.get("AB_REQUIRE_PASSPORT", "off").lower() in ("on", "1", "true", "yes")

    # Base URL clients should use for the gateway (rewritten into proxied Agent Cards).
    public_base: str = os.environ.get("AB_PUBLIC_BASE", "")

    def __post_init__(self) -> None:
        if not self.public_base:
            self.public_base = f"http://{self.host}:{self.port}"
        self.registry: dict[str, str] = {}
        if self.peers_file and Path(self.peers_file).exists():
            self.registry = json.loads(Path(self.peers_file).read_text())

    def upstream_for(self, peer_id: str) -> str | None:
        """Resolve a peer id to its upstream base URL, enforcing the host allowlist."""
        url = self.registry.get(peer_id)
        if url is None and self.upstream_template:
            parts = peer_id.split("/")
            try:
                url = self.upstream_template.format(*parts)
            except (IndexError, KeyError):
                return None
        if url is None:
            return None
        host = urlparse(url).hostname or ""
        if host not in self.allowed_upstream_hosts:
            return None
        return url if url.endswith("/") else url + "/"
