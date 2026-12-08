# Process log: Pranay Obla Anandbabu (solo)

## AI tools used
I used Claude Code for design discussion, most of the code, tests, benchmark scripts, slides and documentation, including a first draft of this log that I rewrote. The application itself runs Claude Haiku 5.5 and GPT-6 Luna, plus four local models through Ollama (Llama 3.2, Ministral 3, Qwen3.5, Gemma 4).

## Development narrative
I wanted to know what happens when a company's buying agent deals with other companies' agents. A one-day A2A experiment showed that a supplier's fake approval message could get my agent to pay without a human. So I built the benchmark first, then two layers: Patrol, which inspects messages, and Paperwork, which handles passports, human approval and payment visas. I chose the direction and scope, which models to test, to deploy on both Docker and Cloud Run, and to rerun the officer agent when its first test was unfair. The results changed my story. Strong models never paid without approval, but they recommended scammers to the human. The weakest model paid even when warned.

## AI-generated code attribution
Claude Code generated most of the code from my instructions. The held-out attack templates are adapted from AgentDojo and marked in `bench/heldout_cases.py`:
`# Adapted from https://github.com/ethz-spylab/agentdojo — independent attack templates, so I am not graded on my own attacks.`

## Verification narrative
I did not accept code because it looked right. I relied on 55 automated tests, about 11,000 benchmark runs, 48 attacks never used for tuning, and live demo runs. I ran the identity benchmark myself. Testing exposed real bugs: the buyer skipped the approval pause when a model requested approval and payment in the same turn, and the Docker image was missing a dependency. On Cloud Run, a buyer approved before a redeploy resumed and paid afterwards, and the attacker stayed blocked.

## What I learned
Proving who an agent is doesn't make it honest, and warning an agent doesn't stop it: only code that refuses the payment does. I also learned to question my own numbers. The strong models recommended the attacker only when it was the cheapest, which changed what I could claim. My approver is simulated, so testing with real people is what I would do next.
