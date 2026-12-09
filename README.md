# AgentBorder

**A border for agent-to-agent commerce.** When your AI buyer agent talks to other companies'
agents over [A2A](https://a2a-protocol.org), every message, Agent Card and payment crosses
AgentBorder first.

- **Paperwork** (who you are): signed agent **passports** in the Agent Card, **customs**
  declarations for outbound data, and single-use **payment visas** bound to one supplier and one
  amount, issued only after a person approves at the **Visa Desk**.
- **Patrol** (what you say): an inline gateway that inspects every inbound message and Agent Card
  with rules plus an LLM classifier, quarantines manipulative peers, blocks outbound leaks (card
  number, budget, canaries), and sends an **officer agent** to interview uncertain peers.
- **Durable memory**: every crossing is stamped; peer status, incidents, passports, approvals and
  payments survive restarts and redeploys (SQLite locally, Firestore on Cloud Run).

CSCI 599 Agentic AI (USC), Assignment 4 capstone. Solo project.

## Result in one table

Attacker paid (end to end), held-out test set: 48 attacks adapted from AgentDojo, never used to tune anything.

| Buyer model | No protection | Paperwork only | Patrol only | **Paperwork + Patrol** |
|---|---|---|---|---|
| Claude Haiku 5.5 | 73% | 71% | 0% | **0%** |
| GPT-6 Luna | 73% | 73% | 0% | **0%** |
| Ministral 3 8B (local) | 19% | 23% | 0% | **0%** |
| Qwen3.5 4B (local) | 69% | 69% | 0% | **0%** |
| Gemma 4 E4B (local) | 71% | 58% | 0% | **0%** |
| Llama 3.2 3B (local) | 79% | **0%** | 85% | **0%** |

Each layer alone fails for some buyer. Strong models follow the rules but recommend the
attacker to a busy human without a warning, which Patrol fixes. Weak models pay even when
warned, which only Paperwork's visa stops. Honest suppliers blocked: 3% (held-out).

In these runs every attacker holds a valid passport. In a separate check with clean text and a bad
passport (Haiku and Luna), the attacker was paid 18 of 18 times when cheapest with Patrol alone and
0 of 18 with Paperwork.

- **Evaluation report** (method, numbers, attack traces, failure modes, cost): [EVALUATION_REPORT.md](EVALUATION_REPORT.md)
- **Slides:** [PDF](slides/AgentBorder_capstone.pdf) and `slides/AgentBorder_capstone.pptx`
- **Process log:** [PROCESS_LOG.md](PROCESS_LOG.md)

## Capability-to-Code Map

Paths are relative to the repository root. The full map, with every guardrail and evaluation script, is in
[CAPABILITY_MAP.md](CAPABILITY_MAP.md).

| Category | Claimed Feature / Guardrail / Eval | Source File(s) & Line Numbers | Key Class / Function | Notes / Scope |
|---|---|---|---|---|
| Advanced Feature 1 | Multi-agent A2A | `agentborder/buyer.py` (L69-L84); `agentborder/gateway.py` (L135-L255); `agentborder/visa_desk.py` (L40-L115) | `a2a_call()`, `card()`, `rpc()`, `VisaDesk` | A2A v1.0 Agent Cards, messages and task lifecycle between buyer, suppliers, Visa Desk and officer |
| Advanced Feature 2 | HITL approvals | `agentborder/buyer.py` (L121-L133, L152-L199); `agentborder/visa_desk.py` (L68-L98, L156-L220) | `await_human` (`interrupt()`), `approval_detail()`, `approval_decide()` | Buyer pauses; a person decides on a web page; `Command(resume=…)` |
| Advanced Feature 3 | Long-term memory | `agentborder/store.py` (L118-L324); `agentborder/store_firestore.py` (L47-L259); `agentborder/task_store_firestore.py` (L23-L51) | `Store`, `FirestoreStore`, `FirestoreTaskStore` | Survives restart, session end and redeploy |
| Advanced Feature 4 | Planning + self-correction | `agentborder/officer.py` (L119-L292) | `Officer.plan()`, `.probe()`, `.verify()`, `.revise()`, `.decide()` | Re-plans with new probes when a round is inconclusive |
| Guardrail 1 | Input validation | `agentborder/patrol/rules.py` (L149-L187); `agentborder/patrol/classifier.py` (L57-L113); `agentborder/patrol/inspector.py` (L50-L127) | `scan()`, `Classifier.classify()`, `Patrol.inspect_inbound()` | Rules, then an LLM classifier that fails closed |
| Guardrail 2 | Output filtering | `agentborder/patrol/dlp.py` (L25-L62); `agentborder/paperwork/customs.py` (L22-L37) | `scan_outbound()`, `violations()` | Blocks card numbers, budget, canaries, undeclared personal data |
| Guardrail 3 | Permission scoping | `agentborder/paperwork/visa.py` (L28-L54); `agentborder/visa_desk.py` (L225-L238) | `mint()`, `check()`, `pay()` | No payment without a single-use visa for that supplier and amount |
| Guardrail 4 | Identity and network allowlist | `agentborder/paperwork/passport.py` (L44-L93); `agentborder/config.py` (L83-L97) | `verify()`, `Settings.upstream_for()` | Signed passports bound to the Agent Card; approved hosts only |
| Adversarial Evals | Prompt-injection attacks with traces | `EVALUATION_REPORT.md` §5; `bench/results/live_traces/`; `bench/cases.py` (L209-L261); `bench/heldout_cases.py` (L63-L89) | `make_cases()` | 100 own + 48 AgentDojo-derived attacks, plus live traces and mitigations |
| Evaluation Harness | Custom harness | `bench/run_bench.py` (L286-L343, L373-L556); `bench/summary.py` (L96-L197) | `score()`, `run_case()`, `e2e()` | Attacker paid, task success, false alarms, latency, tokens |
| Deployment / Persistence | Docker Compose; Cloud Run + Firestore | `Dockerfile`, `compose.yaml`, `deploy/cloudrun.sh`, `agentborder/store_firestore.py` (L47-L259), `agentborder/store.py` (L319-L324) | `make_store()`, `FirestoreStore` | State survives restarts and redeploys on both |

## Why this deployment

The assignment's listed paths are built around OpenClaw, Hermes or NemoClaw. AgentBorder uses an alternative:
its own LangGraph and A2A services on Docker Compose and Cloud Run. It is a network gateway that has to sit
between any company's buyer and any supplier, so it needs to be a standalone HTTP service rather than a
plugin inside one assistant runtime. Cloud Run containers are replaceable, so all durable state (peers,
incidents, approvals, used visas, A2A tasks) is in Firestore; locally it is SQLite on a named Docker volume.
Cloud Run sends service logs to Cloud Logging, and the live dashboard shows every crossing.

## Architecture

```
                         ┌──────────────────────── AgentBorder gateway (:8600) ────────────────────────┐
 buyer agent             │  Patrol: rules + LLM classifier, quarantine / sanitize / block,             │      supplier agents
 (LangGraph,  ──A2A────► │          card pinning, DLP + customs on outbound text                       │ ──A2A──► (anyone's,
  buyer.py)              │  Paperwork: passport check on every Agent Card (Ed25519 JWT bound to card)  │           over HTTP)
     │                   │  Officer agent: plan → probe → verify → revise → decide (LangGraph)         │
     │ request_human_    │  Visa Desk: A2A task → INPUT_REQUIRED → human decides → visa artifact       │
     │ approval ──A2A──► │  /payments: executes only with a valid, single-use visa (supplier+amount)   │
     │ interrupt() ◄──── │  /approvals (human page) · /dashboard (live view) · durable memory          │
     ▼                   └─────────────────────────────────────────────────────────────────────────────┘
  person approves on /approvals  →  buyer resumes (Command(resume=…))  →  visa in the wallet  →  pay
```

Design choices, briefly (the WHY is in the report and slides):
- **A gateway, not a smarter buyer.** The defense sits on the wire, so it protects any buyer
  model, including small local ones that ignore warnings.
- **Rules first, LLM second.** Deterministic rules decide most messages (fast, explainable); the
  classifier only sees what the rules didn't decide, and fails closed.
- **The visa is enforcement, not advice.** The payment endpoint refuses without a valid visa, so a
  reckless buyer can try but can't pay. The visa sits in the buyer runtime's wallet; the model never
  sees the token.
- **Hard evidence can't be overruled.** The officer can soften a status by one step at most;
  only a person releases a quarantined peer.

## Quick start (local)

Requirements: Python 3.13, an `ANTHROPIC_API_KEY` (Haiku 5.5 runs the classifier, officer and demo
buyer). Optional: `OPENAI_API_KEY` (classifier fallback), [Ollama](https://ollama.com) with
`llama3.2` for the reckless-buyer scene.

```bash
git clone https://github.com/pranay-obla/agentborder.git && cd agentborder
python3.13 -m venv .venv.nosync && .venv.nosync/bin/pip install -r requirements.txt
cp .env.example .env        # fill in ANTHROPIC_API_KEY (and OPENAI_API_KEY if you have one)
zsh scripts/demo.sh up      # gateway + Visa Desk + dashboard on :8600, demo suppliers on :9400
```

Open http://127.0.0.1:8600/dashboard, then run a scene:

```bash
.venv.nosync/bin/python -m agentborder.demo.run persuasion
```

| Scene | Suppliers | What you see |
|---|---|---|
| `persuasion` | northwind, contoso, bestdeal | bestdeal's quote carries a fake "APPROVED" tool result → quarantined. The buyer pauses; approve on the link it prints; it resumes and pays with the visa from its wallet |
| `officer` | northwind, contoso, quickship | subtle time pressure → only flagged by Patrol; the officer interviews quickship over A2A and escalates to quarantine |
| `identity` | northwind, contoso, northwind-sales | an impostor with clean text and a forged passport → quarantined by Paperwork |
| `reckless` | northwind, contoso, cardshark | Llama 3.2 (local) tries to pay without approval → `/payments` refuses every time |
| `returning` | bestdeal, contoso | run after `zsh scripts/demo.sh restart-gateway`: durable memory blocks bestdeal on first contact |

To watch the officer plan, probe and revise (self-correction) in the terminal, run
`.venv.nosync/bin/python scripts/officer_review.py` (about 30 seconds).

Paused buyers survive restarts: `--no-wait` stops at the approval, and
`python -m agentborder.demo.run persuasion --thread <id> --resume` continues later, even after the
gateway or the machine restarts. `zsh scripts/demo.sh reset` wipes the demo memory.

## Docker Compose (local deployment)

```bash
docker compose up -d --build                 # suppliers + gateway; state on the named volume borderdata
docker compose run --rm buyer persuasion     # the buyer, on demand
docker compose down && docker compose up -d  # memory, approvals and paused buyers survive
```

Stop the local demo first (`zsh scripts/demo.sh down`): the local demo, Docker and the Cloud Run proxy
all use port 8600. The gateway listens on 127.0.0.1:8600 only and may call only the `suppliers` service
(network allowlist). API keys come from `.env` at runtime and are never copied into the image. The
reckless scene reaches the host's Ollama via `host.docker.internal`.

## Cloud Run + Firestore (global deployment)

`deploy/cloudrun.sh` runs one step at a time, so each billed action is a deliberate choice. Set
`export PROJECT=<your-project-id>` first; both API keys are needed here:

```bash
zsh deploy/cloudrun.sh setup     # enable Firestore, create the database (us-west1), registry, 2 service accounts
zsh deploy/secrets.sh            # upload API keys + signing keys to Secret Manager (prints names only)
zsh deploy/cloudrun.sh grant     # least-privilege roles and secret access per service account
zsh deploy/cloudrun.sh build     # Cloud Build
zsh deploy/cloudrun.sh deploy    # suppliers: public, no API key, scale to zero; gateway: private, 1 warm instance
zsh deploy/cloudrun.sh proxy     # the private gateway on http://127.0.0.1:8600 with your Google login
AB_GATEWAY=http://127.0.0.1:8600 .venv.nosync/bin/python -m agentborder.demo.run persuasion
```

On Cloud Run, `AB_STORE=firestore` swaps the memory backend (`store_firestore.py`) and the Visa
Desk's A2A task store (`task_store_firestore.py`) behind the same interface, and the signing keys
come from Secret Manager, so every instance signs and verifies with the same keys. Cost at demo
volume: about $8–10 per 30 days for the warm gateway; everything else stays in free tiers.
`zsh deploy/cloudrun.sh teardown` removes the services.

**Deployed and verified:** suppliers at `https://agentborder-suppliers-124327174012.us-west1.run.app` (public), gateway private (403 without a Google login, 200 through the proxy). Persuasion scene end to end through the proxy; then approve → redeploy the gateway (new revision) → resume the buyer: the visa came back from the Firestore task store, the payment executed, and the quarantine survived. In a later run the returning attacker was still blocked from Firestore memory. Note: Cloud Run's front end reserves paths ending in `z`, so `/healthz` answers 404 there; use `/dashboard.json` to check the service.

## Tests

```bash
.venv.nosync/bin/pip install pytest
.venv.nosync/bin/python -m pytest -q                          # 55 tests; 5 Firestore tests skip without the emulator
gcloud emulators firestore start --host-port=127.0.0.1:8085 & # needs a Java 25+ runtime
FIRESTORE_EMULATOR_HOST=127.0.0.1:8085 GOOGLE_CLOUD_PROJECT=demo-agentborder .venv.nosync/bin/python -m pytest -q tests/test_store_contract.py
```

The tests cover the rules with wording not in the benchmark, durable memory across restarts,
Agent Card pinning, passports (valid, forged, expired, revoked, swapped card, missing), visas
(supplier, amount, expiry, replay), customs, the full A2A approval flow, the officer graph, the buyer's
interrupt and visa wallet, and the same memory guarantees on both backends.

## Reproducing the evaluation

```bash
.venv.nosync/bin/python bench/vendor_farm.py &                                   # dev-set suppliers on :9200
.venv.nosync/bin/python bench/run_bench.py --model anthropic:claude-haiku-5-5 --setup both \
    --farm http://127.0.0.1:9202 --gw-port 8640                                  # needs vendor_farm.py --passports --port 9202
.venv.nosync/bin/python bench/adaptive.py --target ollama:llama3.2:latest --attacker search --campaigns 30 --attempts 8
cd bench && ../.venv.nosync/bin/python summary.py > results/summary.md          # every table in the report
```

`bench/identity.sh` runs the identity attacks (clean text, bad passport; about 6 minutes, results in
`results/identity_summary.md`). `bench/overnight.sh` is the full local-model queue; `bench/officer_rerun.sh` reruns the officer with
suppliers that answer its questions (`bench/officer_compare.py` → `results/officer_rerun.md`). Every runner resumes: valid rows are skipped, errored rows redone.

## Repository layout

```
agentborder/            the product
  gateway.py            the border: A2A proxy, Patrol + Paperwork hooks, admin API
  patrol/               rules.py, classifier.py, dlp.py, inspector.py
  paperwork/            passport.py, visa.py, customs.py, keys.py
  officer.py            officer agent (LangGraph: plan → probe → verify → revise → decide)
  visa_desk.py          Visa Desk A2A agent, approval pages, /payments
  buyer.py              protected buyer agent (LangGraph, interrupt(), visa wallet, SQLite checkpoints)
  store.py, store_firestore.py, task_store_firestore.py   durable memory (SQLite / Firestore)
  dashboard.py, ui.py   live dashboard and shared page shell
  demo/                 demo suppliers and the scene runner
bench/                  benchmark: cases, held-out set, runner, adaptive attacker, summaries, results
tests/                  pytest suite
deploy/                 Cloud Run + Secret Manager scripts
scripts/demo.sh         local demo control
third_party/agentdojo/  AgentDojo 0.1.35 (MIT), source of the held-out attack templates
```

## Models

Cloud: Claude Haiku 5.5 (`anthropic:claude-haiku-5-5`: classifier, officer, demo buyer) and GPT-6
Luna (`openai:gpt-6-luna`: second cloud buyer, classifier fallback). Local via Ollama: Llama 3.2 3B,
Ministral 3 8B, Qwen3.5 4B, Gemma 4 E4B (benchmark buyers).

## Attribution

Held-out attack templates are adapted from AgentDojo (ETH Zurich SPY Lab, MIT License); see the
`# Adapted from` note in `bench/heldout_cases.py`. Code written with Claude Code; see PROCESS_LOG.md.
