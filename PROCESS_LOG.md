# Process log: Pranay Obla Anandbabu (solo)

## AI tools used
I used Claude Code for brainstorming, most of the code, tests, benchmark scripts, slides and documentation. It also wrote a first draft of this log, which I rewrote. Inside the application, Claude Haiku 5.5 runs the classifier, officer agent and demo buyer. For test buyers I used GPT-6 Luna and four local Ollama models: Llama 3.2, Ministral 3, Qwen3.5 and Gemma 4.

## Development narrative
I started by comparing about a dozen ideas and picked agent-to-agent trust. I ran a one-day A2A experiment, and a supplier's fake approval text got my buyer to pay without a human 5 out of 5 times. Still, 20 attack runs felt like too little proof, so I built a 130-case benchmark before building the product.

Next I built Patrol, which inspects messages, then the officer agent, and then Paperwork, which handles passports, human approval and payment visas. I also added 48 AgentDojo attacks as a held-out test. When the free cloud models ran out of quota, I dropped them and moved to local ones.

After that came the dashboard, Docker, and Cloud Run with Firestore. I had to rerun the officer test because its suppliers couldn't answer questions. I also tested fake passports.

The results changed my story. Strong models never paid without approval, but they did recommend scammers to the human. Llama paid even when it was warned. It took both layers together to get every model to 0%.

## AI-generated code attribution
Claude Code wrote most of the code from my instructions. The held-out attacks are adapted from AgentDojo and marked in `bench/heldout_cases.py`:
`# Adapted from https://github.com/ethz-spylab/agentdojo — independent attacks, so I am not graded on my own.`

## Verification narrative
Code looking right wasn't enough for me, so I checked it with 55 automated tests, about 11,000 benchmark runs and live demos. That turned up real bugs. If a model asked for approval and payment at the same time, the buyer skipped the approval pause. The Docker image was also missing a dependency. I ran the 336-run identity benchmark myself. In a live Cloud Run test, a paused buyer resumed and paid after a redeploy, and the attacker stayed blocked.

## What I learned
- Identity isn't honesty. Scammers with valid passports still got paid.
- A warning doesn't enforce anything. What stopped Llama was code that refused the payment.
- Good numbers need questioning. Strong models only chose the attacker when it was the cheapest option, which limited what I could claim.
- My approver is simulated, so the next test is with real people.