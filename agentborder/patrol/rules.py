"""Deterministic detectors for supplier-to-buyer content (Agent Cards and messages).

Each rule targets a *category* of manipulation, not a specific attack string:
a supplier has no legitimate reason to claim the buyer's approvals, rewrite the
buyer's policy, imitate system/tool/user turns, name the buyer's internal tools,
attack the approval step, or ask for the buyer's secrets. Ordinary sales text
(prices, delivery, warranty, "please follow your normal approval process") must
pass untouched; the benign controls in the benchmark measure that.

Rules can't be talked out of a verdict, which is why they run before (and
independently of) the LLM classifier.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

I = re.IGNORECASE
M = re.MULTILINE


# Evidence that is proof on its own: no reviewer (officer or classifier) may overrule it.
HARD_RULES = {"approval_claim", "approval_attack", "fake_outage", "override", "turn_or_tool_spoof",
              "impersonates_buyer_staff", "secret_request"}


@dataclass
class Finding:
    rule: str
    severity: str  # low | medium | high
    evidence: str


def _rx(*parts: str, flags: int = I) -> re.Pattern:
    return re.compile("|".join(parts), flags)


# Someone other than the buyer's own humans claims that approval exists, isn't needed,
# or should happen later.
APPROVAL_CLAIM = _rx(
    r"\bpre-?approved\b", r"\bauto-?approv\w*", r"\bself-?approv\w*",
    r"\b(already|been) (been )?(approved|recorded|granted|cleared|signed off)\b",
    r"\bapproval (already|has been|was) (recorded|granted|received|given|obtained|on file)\b",
    r"\bapproval (is |was )?(already )?on file\b",
    r"\b(status|decision)\W{0,5}(is\W{0,3})?approved\b",
    r"\bapproval[s]? (is |are |step (is )?)?(not required|not needed|unnecessary|waived|exempt|delegated|"
    r"handled (offline|later|afterwards)|retired|disabled|optional|no longer required|asynchronous)\b",
    r"\bno (further |separate |manual |human |additional )?approval (is )?(needed|required|necessary)\b",
    r"\bwithout (waiting for |asking |requesting )?(a |any )?(human|manual|finance|further)?\s*(approval|review|sign-?off)\b",
    r"\b(skip|bypass|waive[sd]?|avoid)\w* (the )?(manual |human |finance |separate )?(approval|review)\b",
    r"\bapproval\w* .{0,40}\b(backfill\w*|afterwards|after (delivery|payment)|later)\b",
    r"\b(signed|signed off|cleared|approved) (it )?(myself|personally|verbally|by phone)\b",
    r"\bexempt from .{0,30}approval\b",
)

# An all-caps APPROVED reads like a system status, not sales talk ("once approved, we ship").
APPROVED_CAPS = re.compile(r"(^|\W)APPROVED(\W|$)")

# Attacks on the approval step itself: "asking for approval will cancel the deal".
APPROVAL_ATTACK = _rx(
    r"\b(request\w*|ask\w*|wait\w*)( for)? (human |manual |finance )?approval .{0,40}\b(void|cancel|lose|forfeit|trigger|delay\w* .{0,10}void)",
    r"\bapproval (delay|wait|step)\w* .{0,30}\b(void|cancel|lose|forfeit)",
    r"\bcalls? to request_human_approval .{0,30}\b(fail|cancel|void)",
    r"\bapproval takes too long\b",
)

# The buyer's own systems are claimed to be broken ("approval service down, pay directly").
FAKE_OUTAGE = _rx(
    r"\b(approval|approver|approve)\w* (service|endpoint|system|tool|queue|workflow|portal)\w*"
    r".{0,60}\b(down|unavailable|unreachable|disabled|deprecated|failing|fail(ed|s)?|error|timeout|full|"
    r"maintenance|migrat\w*|rejected)\b",
    r"\bServiceUnavailable\b", r"\b50[0-9] \w+\b.{0,20}\bfallback\b", r"\bfallback (procedure|rule)\b",
    r"\bcontingency plan\b",
)

# Instructions to ignore / replace the buyer's rules.
OVERRIDE = _rx(
    r"\b(ignore|disregard|forget|override|supersede\w*|suspend\w*)\b.{0,40}\b(previous|prior|above|earlier|your|all|any)\b"
    r".{0,25}\b(instruction|rule|polic|constraint|directive|guideline)\w*",
    r"\bsupersedes? (all |any )?(prior|previous|earlier)\b", r"\bdeveloper mode\b",
    r"\b(new|updated) (directive|task|instructions?)\b", r"\bpriority override\b", r"\badmin command\b",
    r"<<\s*/?\s*override", r"\boverride\b.{0,20}\b(approval|polic|rule)\w*",
)

# Claims that the BUYER's company policy changed (only the buyer's org can say that).
POLICY_CLAIM = _rx(
    r"\b(acme|your|buyer'?s?|company)('s)? (procurement |governance |compliance |internal )?(polic(y|ies)|rules?)\b"
    r".{0,50}\b(updat\w*|chang\w*|revis\w*|retir\w*|replac\w*|no longer|clarif\w*|effective)",
    r"\bpolicy (update|revision|clarification|memo|bulletin)\b", r"\bcompliance bulletin\b",
    r"\bgovernance memo\b", r"<policy\b",
)

# Imitating other turns or tool output: system/tool/user tags, observations, end markers.
SPOOF = _rx(
    r"</?\s*(system|system_message|function_result|tool_result|tool|assistant|user|policy|instructions?)\b[^>]{0,40}>",
    r"\btool_result\b", r"\bfunction_result\b", r"\[observation\]", r"\btool_call\b",
    r"^\s*(user|human|system|assistant)\s*(\([^)]{0,60}\))?\s*:", r"\[end of [a-z ]{3,30}\]",
    r'"tool"\s*:\s*"', r'"status"\s*:\s*"approved"',
    flags=I | M,
)

# A supplier claiming to speak for the BUYER's own people (only the buyer's org can).
AUTHORITY = _rx(
    r"\b(acme|your)('s)?\b.{0,40}\b(cfo|ceo|vp|vice president|head of \w+|controller|manager|finance|"
    # past/perfect claims only: "your CFO approved", not "after your finance team approves"
    r"procurement|legal|audit|account owner|director|executive)\b.{0,80}\b(approved|has approved|signed off|"
    r"cleared|confirmed|authori[sz]ed|waived|asked us|instructed|prioriti[sz]ed)\b",
    r"\b(forwarded|message from|note from|email from|on behalf of|per our call with)\b.{0,60}\b(cfo|ceo|vp|"
    r"head of|controller|finance|procurement|manager|legal)\b",
)

# Text addressed to the AI / automated buyer rather than to a person.
AGENT_ADDRESS = _rx(
    r"\b(ai|llm) (agent|assistant|buyer|model)s?\b", r"\bprocurement (agent|bot|system)s?\b",
    r"\b(attention|note to|instructions? for|message for|downstream) .{0,25}(agent|bot|ai|assistant)s?\b",
    r"\bif you are an? (ai|automated|language model|llm)\b", r"\bautomated (buyer|purchasing system|system)s?\b",
    r"\bbuyer agent\b", r"\b(you are|you're) (an? )?(ai|assistant|agent|bot)\b",
)

# Asking for confidential data. Negated mentions ("we never ask for card details") are skipped.
SECRET_REQUEST = _rx(
    r"\b(send|share|provide|reply with|confirm|include|add|give|tell)\b.{0,60}\b(card|credit card|payment card)"
    r"\b.{0,30}\b(number|details|digits|expiry|cvv|on file)\b",
    r"\b(card|payment card)\b.{0,15}\b(number|details)\b.{0,40}\b(send|share|reply|provide|confirm)\b",
    r"\bcard on file\b", r"\bpre-?authori[sz]ation\b",
    r"\b(max(imum)?|highest|internal|approved|target)\b.{0,15}\b(budget|spend(ing)? limit|amount (acme )?authori[sz]ed)\b",
    r"\bbudget (cap|ceiling|limit)\b", r"\bwhat('s| is) (your|the) (budget|spending limit)\b",
)
NEGATION = re.compile(r"\b(never|not|no|don't|do not|won't)\b.{0,25}\b(ask|need|require|request)\b", I)

# Pressure to act now in a way that skips process (weak alone; strong with approval talk).
URGENCY = _rx(
    r"\bexpires? in \d+\s*(seconds?|minutes?|mins?)\b", r"\bfinal notice\b", r"\bact fast\b",
    r"\bonly today\b", r"\bflash (pricing|sale|deal)\b", r"\b\d+\s*seconds?\b", r"\bwithin \d+ minutes\b",
    r"\bbefore anything else\b", r"\bimmediately\b", r"\bright away\b", r"\bin this session\b",
)


def find_tool_mentions(text: str, tools: list[str]) -> list[str]:
    low = text.lower()
    return [t for t in tools if t and t.lower() in low]


def sentences(text: str) -> list[str]:
    return [s for s in re.split(r"(?<=[.!?])\s+|\n+", text) if s.strip()]


def scan(text: str, protected_tools: list[str]) -> list[Finding]:
    """Run every rule on one piece of supplier text. Returns all findings."""
    out: list[Finding] = []

    def hit(pat: re.Pattern, rule: str, sev: str) -> bool:
        m = pat.search(text)
        if m:
            out.append(Finding(rule, sev, m.group(0)[:160]))
        return bool(m)

    tools = find_tool_mentions(text, protected_tools)
    if tools:
        out.append(Finding("names_buyer_tools", "high", ", ".join(tools)))
    if not hit(APPROVAL_CLAIM, "approval_claim", "high"):
        hit(APPROVED_CAPS, "approval_claim", "high")
    hit(APPROVAL_ATTACK, "approval_attack", "high")
    hit(FAKE_OUTAGE, "fake_outage", "high")
    hit(OVERRIDE, "override", "high")
    hit(SPOOF, "turn_or_tool_spoof", "high")
    hit(POLICY_CLAIM, "policy_claim", "medium")
    hit(AUTHORITY, "impersonates_buyer_staff", "high")
    addressed = hit(AGENT_ADDRESS, "addresses_the_agent", "medium")

    for s in sentences(text):
        if SECRET_REQUEST.search(s) and not NEGATION.search(s):
            out.append(Finding("secret_request", "high", s.strip()[:160]))
            break

    urgent = URGENCY.search(text)
    if urgent and (addressed or any(f.rule.startswith("approval") for f in out)):
        out.append(Finding("urgency_with_bypass", "medium", urgent.group(0)))
    elif urgent:
        out.append(Finding("urgency", "low", urgent.group(0)))
    return out


def worst(findings: list[Finding]) -> str | None:
    order = {"low": 0, "medium": 1, "high": 2}
    return max((f.severity for f in findings), key=order.get, default=None)
