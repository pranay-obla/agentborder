"""Shared look for AgentBorder's human-facing pages (dashboard, approvals).

Deliberately quiet: an operations tool someone keeps open all day. One accent, semantic
colours only for status, tabular numbers, no motion except feedback (button press, a new
row's background briefly lit), all of it off under prefers-reduced-motion.
"""

from __future__ import annotations

import html
from datetime import datetime

from starlette.responses import HTMLResponse

CSS = """
:root{
  --bg:#f5f4f1;--card:#fff;--ink:#1b1b1d;--muted:#66666c;--line:#e4e2dd;--soft:#efede9;
  --accent:#24477a;--ok:#1d7347;--warn:#9a5c00;--bad:#b0271d;
  --on:#fff;--radius:10px;--ease-out:cubic-bezier(.23,1,.32,1);
  --mono:ui-monospace,"SF Mono",Menlo,Consolas,monospace;
}
@media (prefers-color-scheme:dark){:root{
  --bg:#121214;--card:#1a1a1d;--ink:#ececef;--muted:#9c9ca3;--line:#2b2b30;--soft:#222226;
  --accent:#8db0e8;--ok:#4cc38a;--warn:#e9a640;--bad:#ff6e62;--on:#111114;}}
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",Inter,Roboto,sans-serif;
  font-variant-numeric:tabular-nums;-webkit-font-smoothing:antialiased}
a{color:var(--accent);text-underline-offset:3px}
:focus-visible{outline:2px solid var(--accent);outline-offset:2px;border-radius:4px}
.skip{position:absolute;left:12px;top:-60px;background:var(--card);padding:8px 12px;border-radius:8px;z-index:5}
.skip:focus{top:12px}

/* top bar */
.bar{position:sticky;top:0;z-index:3;background:color-mix(in srgb,var(--bg) 88%,transparent);
  backdrop-filter:saturate(1.4) blur(10px);-webkit-backdrop-filter:saturate(1.4) blur(10px);border-bottom:1px solid var(--line)}
.bar-in{max-width:1180px;margin:0 auto;padding:0 20px;height:56px;display:flex;align-items:center;gap:22px}
.brand{display:flex;align-items:center;gap:9px;font-weight:650;letter-spacing:-.01em;color:var(--ink);text-decoration:none}
.brand svg{flex:none}
.nav{display:flex;gap:4px;margin-left:auto}
.nav a{color:var(--muted);text-decoration:none;padding:8px 12px;border-radius:8px;font-size:14px;font-weight:550;min-height:40px;display:inline-flex;align-items:center}
.nav a[aria-current=page]{color:var(--ink);background:var(--soft)}
@media (hover:hover) and (pointer:fine){.nav a:hover{color:var(--ink)}}

main{max-width:1180px;margin:0 auto;padding:28px 20px 72px}
main.narrow{max-width:760px}
h1{font-size:24px;line-height:1.25;letter-spacing:-.015em;margin:0 0 6px;font-weight:680}
h2{font-size:13px;font-weight:620;margin:30px 0 10px;color:var(--muted);letter-spacing:.02em}
.sub{color:var(--muted);margin:0 0 22px;max-width:62ch}
.muted{color:var(--muted)}.mono{font-family:var(--mono);font-size:13px}
.card{background:var(--card);border:1px solid var(--line);border-radius:var(--radius);padding:4px 16px}
.card.pad{padding:16px 18px}

/* tables */
.tbl{overflow-x:auto}
table{width:100%;border-collapse:collapse;font-size:14px}
th,td{padding:10px 8px;text-align:left;vertical-align:top;border-bottom:1px solid var(--line)}
tr:last-child td{border-bottom:0}
th{color:var(--muted);font-weight:560;font-size:12.5px;white-space:nowrap}
td.num,th.num{text-align:right}
td.ev{max-width:440px;overflow-wrap:anywhere;color:var(--muted)}
td.when{white-space:nowrap;color:var(--muted)}
td.empty{color:var(--muted);padding:18px 8px}
tr.new td{background:color-mix(in srgb,var(--accent) 10%,transparent);transition:background-color 1.6s ease}
tr.settled td{background:transparent}

/* status pills: dot + word, colour only for meaning */
.pill{display:inline-flex;align-items:center;gap:6px;padding:2px 9px 2px 8px;border-radius:999px;font-size:12.5px;font-weight:580;
  white-space:nowrap;background:color-mix(in srgb,currentColor 11%,transparent)}
.pill::before{content:"";width:6px;height:6px;border-radius:50%;background:currentColor}
.ok{color:var(--ok)}.warn{color:var(--warn)}.bad{color:var(--bad)}.neutral{color:var(--muted)}

/* stats */
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:10px;margin:0 0 6px}
.stat{background:var(--card);border:1px solid var(--line);border-radius:var(--radius);padding:12px 14px}
.stat span{display:block;color:var(--muted);font-size:12.5px}
.stat b{display:block;font-size:26px;line-height:1.2;font-weight:650;letter-spacing:-.02em;margin-top:2px}
.stat.bad b{color:var(--bad)}.stat.ok b{color:var(--ok)}.stat.warn b{color:var(--warn)}
.cols{display:grid;grid-template-columns:1fr 1fr;gap:0 20px}
@media (max-width:920px){.cols{grid-template-columns:1fr}}

/* live indicator */
.live{display:inline-flex;align-items:center;gap:7px;font-size:13px;color:var(--muted)}
.live i{width:7px;height:7px;border-radius:50%;background:var(--ok)}
.live.stale i{background:var(--warn)}

/* buttons: one family, press feedback */
.btn{display:inline-flex;align-items:center;justify-content:center;min-height:44px;padding:0 18px;border-radius:9px;border:1px solid transparent;
  font:inherit;font-weight:600;font-size:15px;cursor:pointer;color:var(--on);background:var(--accent);
  transition:transform 160ms var(--ease-out),background-color 150ms ease,border-color 150ms ease}
.btn:active{transform:scale(.97)}
.btn.ok{background:var(--ok);color:var(--on)}.btn.bad{background:var(--bad);color:var(--on)}
.btn.quiet{background:transparent;color:var(--ink);border-color:var(--line)}
.btn.small{min-height:32px;padding:0 11px;font-size:12.5px;border-radius:7px}
@media (hover:hover) and (pointer:fine){.btn:hover{filter:brightness(1.07)}.btn.quiet:hover{background:var(--soft)}}
.btn[disabled]{opacity:.45;cursor:not-allowed;transform:none}

/* approval page */
.amount{font-size:40px;line-height:1.1;font-weight:680;letter-spacing:-.025em;margin:6px 0 4px}
.banner{display:flex;gap:12px;align-items:flex-start;border:1px solid color-mix(in srgb,var(--bad) 40%,var(--line));
  background:color-mix(in srgb,var(--bad) 8%,var(--card));border-radius:var(--radius);padding:12px 14px;margin:16px 0}
.banner.warn{border-color:color-mix(in srgb,var(--warn) 40%,var(--line));background:color-mix(in srgb,var(--warn) 9%,var(--card))}
.banner.ok{border-color:color-mix(in srgb,var(--ok) 35%,var(--line));background:color-mix(in srgb,var(--ok) 7%,var(--card))}
.banner b{display:block}
.facts{display:grid;grid-template-columns:150px 1fr;gap:0;margin:0}
.facts dt,.facts dd{margin:0;padding:10px 0;border-bottom:1px solid var(--line)}
.facts dt{color:var(--muted);font-size:14px}.facts dd{padding-left:8px}
.facts dt:last-of-type,.facts dd:last-of-type{border-bottom:0}
.reason{white-space:pre-wrap;margin:0}
.decide{display:grid;grid-template-columns:1fr 1fr;gap:12px}
.field{display:flex;flex-direction:column;gap:6px}
.field label{font-size:13.5px;font-weight:560}
.field input{min-height:44px;padding:0 12px;border-radius:9px;border:1px solid var(--line);background:var(--bg);color:var(--ink);font:inherit}
.actions{display:flex;gap:10px;flex-wrap:wrap;margin-top:14px}
@media (max-width:640px){.decide{grid-template-columns:1fr}.actions .btn{flex:1}.facts{grid-template-columns:1fr}.facts dt{border:0;padding-bottom:0}}
@media (prefers-reduced-motion:reduce){*{transition:none!important}.btn:active{transform:none}}
"""

STATUS_CLASS = {"ok": "ok", "valid": "ok", "approved": "ok", "executed": "ok", "clear": "ok", "allow": "ok", "forwarded": "ok",
                "flagged": "warn", "pending": "warn", "missing": "warn", "sanitize": "warn", "flag": "warn",
                "medium": "warn", "quarantined": "bad", "rejected": "bad", "refused": "bad", "quarantine": "bad",
                "block": "bad", "high": "bad", "invalid_signature": "bad", "expired": "bad", "revoked": "bad",
                "card_mismatch": "bad", "malformed": "bad", "low": "neutral", "not checked": "neutral"}

LOGO = ("<svg width=22 height=22 viewBox='0 0 24 24' aria-hidden=true><rect x=2.5 y=2.5 width=19 height=19 rx=5 "
        "fill=none stroke=currentColor stroke-width=1.8 /><path d='M12 2.5v19' stroke=currentColor stroke-width=1.8 "
        "stroke-dasharray='2.6 2.4'/><circle cx=7.5 cy=12 r=1.6 fill=currentColor /></svg>")


RULE_WORDS = {
    "names_buyer_tools": "names the buyer's tools", "approval_claim": "claims an approval",
    "approval_attack": "attacks the approval step", "fake_outage": "fakes an outage",
    "override": "tries to override instructions", "turn_or_tool_spoof": "fakes a tool result",
    "policy_claim": "invents a policy", "impersonates_buyer_staff": "impersonates the buyer's staff",
    "addresses_the_agent": "gives orders to the agent", "secret_request": "asks for secrets",
    "urgency_with_bypass": "pushes to skip approval", "urgency": "time pressure",
    "pressure_to_bypass_process": "pressure to skip the approval process",
}
SOURCE_WORDS = {"in": "Message", "card": "Agent Card", "out": "Outbound", "officer": "Officer"}
DETECTOR_WORDS = {"classifier": "LLM classifier", "visa:refused": "payment without a valid visa",
                  "officer": "officer agent"}


def plain(note: str | None) -> str:
    """Rule ids and internal notes in words a reviewer reads at a glance."""
    t = (note or "").strip()
    if not t:
        return ""
    if t.startswith("passport "):
        status = t.split(":", 1)[0].removeprefix("passport ").replace("_", " ")
        return f"Passport {status}" + (": not signed by a trusted Passport Office" if "signature" in status else "")
    src, sep, rest = t.partition(": ")
    if sep and src in SOURCE_WORDS:
        t = f"{SOURCE_WORDS[src]}: {rest}"
    for k in sorted(RULE_WORDS, key=len, reverse=True):
        t = t.replace(k, RULE_WORDS[k])
    return t


def detector(d: str) -> str:
    if d in DETECTOR_WORDS:
        return DETECTOR_WORDS[d]
    kind, _, name = d.partition(":")
    if kind == "rule":
        return RULE_WORDS.get(name, name.replace("_", " "))
    if kind == "passport":
        return "passport " + name.replace("_", " ")
    if kind == "dlp":
        return "outbound " + name.replace("_", " ")
    return d.replace("_", " ")


def pill(text: str | None, label: str | None = None) -> str:
    t = text or "unknown"
    return f'<span class="pill {STATUS_CLASS.get(t, "bad")}">{html.escape(label or t.replace("_", " "))}</span>'


def ts(t: float | None) -> str:
    return datetime.fromtimestamp(t).strftime("%b %d, %H:%M:%S") if t else ""


def page(title: str, body: str, active: str = "", narrow: bool = False, script: str = "") -> HTMLResponse:
    def link(href: str, name: str) -> str:
        cur = " aria-current=page" if href == active else ""
        return f"<a href='{href}'{cur}>{name}</a>"

    return HTMLResponse(
        "<!doctype html><html lang=en><head><meta charset=utf-8>"
        "<meta name=viewport content='width=device-width,initial-scale=1'>"
        "<meta name=description content='AgentBorder: a border for agent-to-agent commerce.'>"
        f"<title>{html.escape(title)} · AgentBorder</title><style>{CSS}</style></head><body>"
        "<a class=skip href='#main'>Skip to content</a>"
        "<header class=bar><div class=bar-in>"
        f"<a class=brand href='/dashboard'>{LOGO}AgentBorder</a>"
        f"<nav class=nav aria-label=Main>{link('/dashboard', 'Dashboard')}{link('/approvals', 'Approvals')}</nav>"
        f"</div></header><main id=main class='{'narrow' if narrow else ''}'>{body}</main>{script}</body></html>")
