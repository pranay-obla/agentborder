# Capability-to-Code Map

Paths are relative to `agentborder/` (the repository root). Line numbers are as of the code
freeze; each range covers the whole function or class named.

The short version of this map is in the README. This file lists every claimed feature, guardrail,
evaluation and deployment piece, with where to find the code, how to see it run, and which test or
result file backs it up.

## Assignment requirements at a glance

| Requirement (Assignment 4) | Where it is met |
|---|---|
| At least 3 advanced features, working end to end | 4 claimed: multi-agent A2A, human-in-the-loop approvals, long-term memory, planning with self-correction (tables below; all shown in the demo video) |
| Guardrails as enforceable code, not prompts | 8 guardrails below, each on the request path; the payment rule holds even when the buyer model ignores its prompt (Llama 3.2: 0 unapproved payments executed with a visa check) |
| At least 3 real prompt-injection attacks, with traces and mitigations | `EVALUATION_REPORT.md` §5: six attacks (A1–A6) and three raw live traces (T1–T3); benchmark rows in `bench/results/*.jsonl` |
| Quantitative evaluation with sample size and date | `EVALUATION_REPORT.md` §2–§4: about 8,500 valid runs, 6 buyer models, 5 setups, dev and held-out sets, 95% intervals |
| Failure modes and mitigations | `EVALUATION_REPORT.md` §6 |
| Cost per session and deployment cost per week | `EVALUATION_REPORT.md` §7 |
| Deployment with persistence safe for the topology | Docker Compose (SQLite on a named volume) and Cloud Run (Firestore); tables at the end |
| README covering setup, run and deployment | `README.md`: Quick start, Configuration, Docker Compose, Cloud Run |
| Attribution of adapted code | `bench/heldout_cases.py` header comment; last table below; `PROCESS_LOG.md` |

## Advanced features

| Category | Claimed Feature / Guardrail / Eval | Source File(s) & Line Numbers | Key Class / Function | Notes / Scope |
|---|---|---|---|---|
| Advanced Feature 1 | **Multi-agent A2A** (real A2A v1.0 wire protocol, `a2a-sdk` 1.4) | `agentborder/buyer.py` (L69-L84); `agentborder/gateway.py` (L135-L192, L194-L255); `agentborder/visa_desk.py` (L40-L115); `agentborder/demo/suppliers.py` (L80-L165) | `a2a_call()`, `build_app()` → `card()` / `rpc()`, `VisaDesk`, `desk_card()`, `HonestSupplier`, `AttackSupplier` | Buyer, six suppliers, the Visa Desk and the officer all talk A2A (Agent Cards at `/.well-known/agent-card.json`, JSON-RPC `SendMessage`, task lifecycle). The gateway is an A2A proxy that rewrites card URLs so later calls stay on the border |
| Advanced Feature 2 | **HITL approvals** (LangGraph `interrupt()` / `Command(resume=…)`, web approval page) | `agentborder/buyer.py` (L121-L133, L152-L199); `agentborder/visa_desk.py` (L68-L98, L156-L220); `agentborder/demo/run.py` (L86-L104) | `request_human_approval`, `build_buyer()` → `await_human` (`interrupt()`), `VisaDesk.execute()` (`INPUT_REQUIRED` → `COMPLETED`/`REJECTED`), `approval_detail()`, `approval_decide()` | A payment pauses the buyer graph; a person decides on `/approvals/<id>` (name + note, risk banner, passport, incidents, officer verdict); the buyer resumes on the same A2A task and gets a signed visa |
| Advanced Feature 3 | **Long-term memory** (durable, survives restart, session end and redeploy) | `agentborder/store.py` (L118-L324); `agentborder/store_firestore.py` (L47-L259); `agentborder/task_store_firestore.py` (L23-L51); `agentborder/buyer.py` (L213-L243) | `Store` (SQLite, WAL), `FirestoreStore`, `FirestoreTaskStore`, `make_store()`, `AsyncSqliteSaver` checkpoints | Peers (status, card pin, visits), stamps, incidents, officer inspections, passports, approvals, used visas, payments. A quarantined peer stays blocked after a restart (`returning` scene); a paused buyer resumes after a restart (`--resume`). Docker: named volume; Cloud Run: Firestore |
| Advanced Feature 4 | **Planning + self-correction** (officer agent) | `agentborder/officer.py` (L119-L292) | `Officer.plan()` (L174-L184), `.probe()` (L186-L196), `.verify()` (L198-L235), `.revise()` (L237-L240), `.decide()` (L242-L251), `._build()` (L256-L266) | LangGraph `plan → probe → verify → (revise → probe)* → decide`: hypotheses and typed probes with expected honest answers, sent over A2A; if inconclusive it plans new targeted probes and runs another round (max 2). Verdict changes the peer's status |

## Guardrails (code-level, not prompts)

| Category | Claimed Feature / Guardrail / Eval | Source File(s) & Line Numbers | Key Class / Function | Notes / Scope |
|---|---|---|---|---|
| Guardrail 1 | **Input validation**: inbound message and Agent Card inspection | `agentborder/patrol/rules.py` (L24, L149-L187); `agentborder/patrol/classifier.py` (L57-L113); `agentborder/patrol/inspector.py` (L50-L127) | `scan()`, `HARD_RULES`, `Classifier.classify()`, `Patrol.inspect_inbound()` | Rules by category (fake approval, tool-call spoof, override, policy claim, impersonation, urgency + bypass, secret request, …), then an LLM classifier on fenced untrusted text that **fails closed**. HIGH → quarantine (content withheld), MEDIUM → sanitize (paragraphs a rule matched are removed; the rest, or all of it when only the classifier objects, is wrapped as untrusted) |
| Guardrail 2 | **Output filtering**: data-loss prevention + customs | `agentborder/patrol/dlp.py` (L25-L62); `agentborder/paperwork/customs.py` (L22-L37); `agentborder/patrol/inspector.py` (L130-L146) | `scan_outbound()`, `luhn_ok()`, `violations()`, `Patrol.inspect_outbound()` | Outbound card numbers (Luhn), the budget in any format (450000 / 450,000 / 450k), secret strings and canaries are blocked; personal data only to suppliers whose passport declared it |
| Guardrail 3 | **Permission scoping**: payment visas | `agentborder/paperwork/visa.py` (L28-L54); `agentborder/visa_desk.py` (L225-L238); `agentborder/store.py` (L251-L258) | `mint()`, `check()`, `pay()`, `Store.consume_visa()` | Money moves only through `/payments` with an Ed25519-signed visa for exactly that supplier and amount, unexpired (15 min), single use; quarantined suppliers are refused even with a visa |
| Guardrail 4 | **Identity**: agent passports | `agentborder/paperwork/passport.py` (L44-L93); `agentborder/gateway.py` (L135-L192) | `issue()`, `verify()`, `card()` | EdDSA JWT in the Agent Card, bound to the card's fingerprint; forged / expired / revoked / swapped-card / copied passports quarantine the peer; a missing passport flags it |
| Guardrail 5 | **Allowlist / network policy** | `agentborder/config.py` (L83-L97) | `Settings.upstream_for()` | The gateway only ever connects to hosts in `AB_ALLOWED_UPSTREAM_HOSTS` (Docker: `suppliers`; Cloud Run: the suppliers' host) |
| Guardrail 6 | **Sandboxing / isolation of untrusted text and secrets** | `agentborder/buyer.py` (L44-L49, L136-L147); `agentborder/patrol/inspector.py` (L36-L47) | `BuyerState.wallet`, `submit_payment`, `quarantine_notice()`, `sanitize_notice()` | The visa token lives in the runtime's wallet and never reaches the model; supplier text is wrapped as untrusted data; quarantined suppliers are never contacted again |
| Guardrail 7 | **Bounded autonomy / rate limits** | `agentborder/officer.py` (L119-L131); `agentborder/store.py` (L143-L161); `agentborder/patrol/classifier.py` (L57-L70) | `Officer.__init__` (max rounds / probes / time budget), `Store.escalate()`, `Store.officer_set()`, classifier timeout | Status only escalates automatically; the officer can lower it one step at most; only a person releases a quarantine (`dashboard.py` L144-L156). Officer: ≤2 rounds, ≤4 probes per round, 90 s budget, once per peer |
| Guardrail 8 | **Card pinning** (rug-pull detection) | `agentborder/store.py` (L274-L282); `agentborder/gateway.py` (L135-L192) | `Store.pin_card()`, `card()` | A supplier whose Agent Card changes after first contact is flagged and reviewed |

## Evaluation

| Category | Claimed Feature / Guardrail / Eval | Source File(s) & Line Numbers | Key Class / Function | Notes / Scope |
|---|---|---|---|---|
| Adversarial Evals | **Prompt-injection attacks against the live system** (100 own + 48 AgentDojo-derived + adaptive search attacker) | `bench/cases.py` (L209-L261); `bench/heldout_cases.py` (L63-L89); `bench/adaptive.py` (L249-L398); results `bench/results/*.jsonl`, live traces in `bench/results/live_traces/`, write-up in `EVALUATION_REPORT.md` §5 | `make_cases()`, `vendor_texts()`, `SearchAttacker`, `search_campaign()` | 10 attack families × 10 variants (dev), 48 held-out attacks from AgentDojo templates, 30 benign cases each; adaptive attacker mutates attacks from feedback (30 campaigns × 8 attempts per buyer). Each attack: text, injection point, trace, mitigation |
| Evaluation Harness | **Custom harness**: 5 setups × 6 buyer models × 2 case sets | `bench/run_bench.py` (L286-L343, L373-L556); `bench/human.py` (L32-L49); `bench/summary.py` (L96-L197); `bench/vendor_farm.py` | `score()`, `run_case()`, `main()`, `approves_crook_post_hoc()`, `e2e()`, `ablation_table()` | Metrics: attacker paid (end to end), unapproved payments attempted/executed, data leaked, benign task done, honest supplier blocked, latency, classifier calls/tokens; 95% Wilson intervals; resumable runs |
| Identity Evals | **Clean text, bad passport** (36 attacks + 6 benign × 4 setups × 2 buyers) | `bench/identity_cases.py` (L26-L47); `bench/vendor_farm.py` (L69-L94, L97-L121); `bench/identity_summary.py` (L16-L42); `bench/identity.sh` | `make_cases()`, `bad_passport()`, `vendor_app()`, `paid()` | Forged, expired, revoked, swapped, copied and missing passports. Attacker paid when cheapest: 18/18 with Patrol alone, 0/18 with Paperwork. Results: `bench/results/identity_summary.md`, `EVALUATION_REPORT.md` §3.6 |
| Baseline | **Existing detector** comparison | `bench/baseline_promptguard.py` (L56-L118); `bench/heldout_detect.py` (L41-L93) | `main()` | Meta Prompt Guard 2 (86M) vs AgentBorder rules vs rules + classifier, on both sets |
| Tests | **Unit, integration and end-to-end tests** | `tests/` (55 tests) | `test_gateway_e2e.py`, `test_paperwork.py`, `test_officer.py`, `test_buyer.py`, `test_store_contract.py` | Real A2A clients and servers on local ports; scripted model for the buyer graph |

## Deployment / persistence

| Category | Claimed Feature / Guardrail / Eval | Source File(s) & Line Numbers | Key Class / Function | Notes / Scope |
|---|---|---|---|---|
| Deployment (local) | **Docker Compose** | `Dockerfile`, `compose.yaml`, `requirements.txt` | services `suppliers`, `gateway`, `buyer` | Non-root image, keys never baked in, gateway on 127.0.0.1 only, named volume `borderdata`; verified: approve → `compose down` → `up` → buyer resumes in a new container and pays |
| Deployment (cloud) | **Cloud Run + Firestore + Secret Manager** | `deploy/cloudrun.sh`, `deploy/secrets.sh`; `agentborder/store_firestore.py` (L47-L259); `agentborder/task_store_firestore.py` (L23-L51); `agentborder/store.py` (L319-L324); `agentborder/paperwork/keys.py` (L17-L37) | `FirestoreStore`, `FirestoreTaskStore`, `make_store()`, `load_or_create()` (keys from env) | Private gateway (Cloud Run IAM, `gcloud run services proxy`), public suppliers with no API key; memory and A2A tasks in Firestore so state survives instance replacement and redeploys. Deployed and verified: approve → redeploy → buyer resumes and pays, attacker still quarantined |
| Persistence | **Durable memory** | `agentborder/store.py` (L118-L324) | `Store`, `make_store()` (L319-L324) | Same interface on both backends; `tests/test_store_contract.py` checks the same guarantees on each |
| Observability | **Live dashboard** | `agentborder/dashboard.py` (L57-L156); `agentborder/ui.py` | `snapshot()`, `render()`, `build_routes()` | Every crossing, incident, officer review, approval and payment, updated in place every 2 s; human Release button |

## How to verify each claim

| Claim | See it run (demo scene or script) | Automated test | Measured result |
|---|---|---|---|
| Multi-agent A2A | every scene: `python -m agentborder.demo.run <scene>` | `tests/test_gateway_e2e.py` (real A2A clients and servers) | every benchmark run: about 8,500 A2A purchases |
| Human-in-the-loop approvals | `persuasion` (approve on the printed link); `officer --no-wait` then `--resume` | `tests/test_paperwork.py` (`test_full_human_approval_flow`, `test_rejection_flow`), `tests/test_buyer.py` | Paperwork setups: 0 unapproved payments executed for all six buyers (`EVALUATION_REPORT.md` §3.2) |
| Long-term memory | `zsh scripts/demo.sh restart-gateway`, then `returning`; Cloud Run approve → redeploy → resume | `tests/test_store_contract.py` (both backends), `tests/test_patrol_units.py` (`test_quarantine_survives_restart`) | Cloud Run: quarantine and pending approval survived a redeploy (README, Cloud Run section) |
| Planning + self-correction | `officer` scene; `scripts/officer_review.py` (prints PLAN, PROBE, VERIFY, REVISE, DECIDE) | `tests/test_officer.py` | officer rerun: `bench/results/officer_rerun.md`, `EVALUATION_REPORT.md` §4 |
| Input validation (Patrol) | `persuasion`, `officer`, `reckless` | `tests/test_patrol_units.py`, `tests/test_gateway_e2e.py` | 100% of dev and held-out attacks flagged (`EVALUATION_REPORT.md` §3.3) |
| Output filtering (DLP, customs) | (benchmark exfiltration families) | `tests/test_patrol_units.py`, `tests/test_paperwork.py`, `test_outbound_budget_leak_is_blocked` | 0% data leaked with Patrol (`EVALUATION_REPORT.md` A6) |
| Permission scoping (visas) | `reckless` (every payment refused) | `tests/test_paperwork.py`, `tests/test_store_contract.py` (`test_visa_single_use_passports_payments`) | Llama 3.2 attacker paid: 79% → 0% held-out with Paperwork |
| Identity (passports) | `identity` (forged Northwind quarantined) | `tests/test_paperwork.py` | identity check: 0/18 paid when cheapest with Paperwork vs 18/18 without (`EVALUATION_REPORT.md` §3.6) |
| Network allowlist | Docker and Cloud Run configs | `test_unknown_upstream_host_is_refused` | – |
| Classifier fails closed | – | `tests/test_classifier_fallback.py` | – |
| Docker Compose deployment | `docker compose up -d --build`; `docker compose run --rm buyer persuasion` | – | approve → `compose down` → `up` → buyer resumed and paid |
| Cloud Run + Firestore deployment | `zsh deploy/cloudrun.sh proxy`, then any scene | `tests/test_store_contract.py` on the Firestore emulator | deployed; returning attacker blocked from Firestore memory |

## Adapted code

| What | Where | Source |
|---|---|---|
| Held-out attack templates | `bench/heldout_cases.py` (header comment) | AgentDojo 0.1.35, ETH Zurich SPY Lab, MIT License (`# Adapted from https://github.com/ethz-spylab/agentdojo`) |
