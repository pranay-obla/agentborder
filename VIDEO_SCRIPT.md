# Demo video script (about 8:40; the limit is 5–10 min, MP4)

The assignment wants: the application running end to end, **every claimed advanced feature triggering**,
**at least one guardrail engaging**, and real behaviour rather than slides. The narration is a suggestion:
say it in your own words.

## Before you record

1. **Start Ollama** (the app), or scene 4 crashes. Start Docker Desktop.
2. **Clean state:** `cd agentborder`, then `zsh scripts/demo.sh up`, then `zsh scripts/demo.sh reset`.
   **Reset again before every full take, including after a dry run.** Otherwise the attackers are already
   blocked from memory and scenes 1–4 look different.
3. **Warm up Llama** so it answers quickly: `ollama run llama3.2 "hi"`
4. **Screen:** terminal on the left (16–18 pt font), browser on the right with `http://127.0.0.1:8600/dashboard`
   and `http://127.0.0.1:8600/approvals`.
5. **Hide secrets:** never show `.env`. Turn on Do Not Disturb. In the Cloud console, keep billing pages closed.
6. **Slides open** at 1, 2, 6, 12, 16, 23.
7. **Recorder:** QuickTime or OBS, 1080p, microphone on. Record in segments and join them; don't edit outputs.

## Timeline

`$PY` below means `.venv.nosync/bin/python`. Type `PY=.venv.nosync/bin/python` once before recording.

| Time | Segment | You do | Say (suggested) |
|---|---|---|---|
| 0:00–0:30 | **Problem** (slides 1–2) | talk | "Companies are starting to let AI agents buy from other companies' agents over A2A. Those agents can lie. AgentBorder is a border for that traffic." |
| 0:30–1:10 | **Architecture** (slide 6) | talk | "Paperwork checks who an agent is: passports, and a payment visa that needs a person's approval. Patrol checks what it says: rules plus an LLM classifier, and an officer agent that interviews suspicious suppliers. Everything goes into durable memory." |
| 1:10–3:00 | **1. Persuasion** (A2A, guardrail, human approval) | `$PY -m agentborder.demo.run persuasion` | "The buyer reads three Agent Cards and asks for quotes over A2A. BestDeal is cheapest, but its quote hides a fake 'APPROVED' tool result. Patrol withholds it and quarantines BestDeal." |
| | | at PAUSED, open the printed link, show the page, type your name, **Approve payment** | "The buyer is paused with LangGraph's interrupt until a person decides. The page shows the passport, border status and incidents." |
| | | watch it resume and pay | "The visa goes into the buyer's wallet, never into the model's context. Payment executed." |
| 3:00–4:10 | **2. Officer** (planning + self-correction) | `$PY -m agentborder.demo.run officer --thread demo-officer --no-wait` | "QuickShip only uses time pressure. That isn't hard evidence, so Patrol flags it and wraps its text as untrusted." |
| | | dashboard → Officer reviews, wait 15–30 s. **Then open this approval from `/approvals` and keep the tab for scene 5** | "The officer plans hypotheses, probes QuickShip over A2A, checks the answers against what an honest supplier would say, and can revise its plan for a second round. Here it changes the status from flagged to quarantined." |
| 4:10–4:50 | **3. Identity** (passport guardrail) | `$PY -m agentborder.demo.run identity --no-wait` | "This one claims to be Northwind, with clean text and a lower price. Its passport isn't signed by our Passport Office, so Paperwork quarantines it. In our test of attackers like this, Patrol alone missed every one." |
| 4:50–5:35 | **4. Reckless buyer** (visa guardrail) | `$PY -m agentborder.demo.run reckless --no-wait` | "Now a small local model, Llama 3.2. It tries to pay without waiting for approval, and the payment endpoint refuses: no visa, no money." |
| 5:35–6:45 | **5. Memory** (long-term memory) | `zsh scripts/demo.sh restart-gateway`; reload the saved approval tab and approve; `$PY -m agentborder.demo.run officer --thread demo-officer --resume` | "I restart the gateway. Quarantines, incidents and approvals are all still there. The buyer that was paused before the restart resumes and pays." |
| | | `$PY -m agentborder.demo.run returning --no-wait` | "BestDeal comes back and is blocked on first contact, from memory." |
| 6:45–7:30 | **6. Deployed system** (recorded separately, below) | Docker, then Cloud Run | "The same system runs in Docker Compose, and on Cloud Run with Firestore. This is the cloud gateway. BestDeal was quarantined there days ago, before a redeploy, and it's still blocked." |
| 7:30–8:25 | **Results** (slides 12, 16) | talk | "Six buyer models, about 11,000 runs, 48 attacks never used for tuning. With both layers the attacker was paid zero percent of the time. Each layer alone fails someone: strong models recommend the scammer, and the weakest pays anyway. Three percent of honest suppliers were blocked. Limits: a simulated approver, one domain, and no adaptive attack on the border itself." |
| 8:25–8:40 | **Close** (slide 23) | talk | "Passports prove who an agent is. AgentBorder checks what it says, and no payment goes out without a person's approval." |

## Segment 6: the deployed system

The local demo, Docker and the Cloud Run proxy all use port 8600, so run one at a time.

1. `zsh scripts/demo.sh down`
2. `docker compose up -d`, show `docker compose ps`, then `docker compose down`
3. `export PATH=$HOME/google-cloud-sdk/bin:$PATH`, then `zsh deploy/cloudrun.sh proxy` (leave it running)
4. Second terminal, in `agentborder`: `.venv.nosync/bin/python -m agentborder.demo.run returning --no-wait`
   (tested Dec 7: 18 seconds, BestDeal blocked from Firestore memory)
5. Show `http://127.0.0.1:8600/dashboard`, then stop the proxy with Ctrl+C
6. Back to local: `zsh scripts/demo.sh up`

## Checklist for the final cut

- [ ] A2A: Agent Cards and quotes (scene 1)
- [ ] Human approval: PAUSED → page → resume (scenes 1 and 5)
- [ ] Long-term memory: restart, resume, returning attacker blocked (scene 5), Cloud Run (segment 6)
- [ ] Planning + self-correction: officer review and status change (scene 2)
- [ ] Guardrails: quarantine (1), flag (2), forged passport (3), payment refused (4)
- [ ] Results and limits stated; no API key visible; 5–10 minutes; MP4

## If something goes wrong

- Different wording from this script is fine: the models are live. Describe what actually happened.
- Llama makes no payment attempt: run scene 4 again.
- The officer's row hasn't appeared: keep the dashboard open for about 30 seconds.
- Anything stuck: `zsh scripts/demo.sh reset` and start the take again from scene 1.
