# Slide deck: brief, plan and review record

Built Sat Dec 5, 2026 with three skills: `academic-pptx` (content rules), `pptx` (pptxgenjs structured
deck + validation), `ppt-design-skill` (brief → plan → render → PNG review loop). `pptx-designer` was not
used as the engine; pptxgenjs was, per the pptx skill. Rebuild: see the header of `build_deck.js`.

## Brief (acceptance contract)
- Audience: course staff grading the capstone (CSCI 599), live talk + recorded video. Mode: structured argument.
- R1 MUST: 10+ slides covering architecture and design decisions (WHY), capabilities and limitations, safety
  and guardrails, evaluation results, future improvements. → PASS (26 slides since Dec 7; sections Problem, Design,
  Evidence, Conclusions, Appendix).
- R2 MUST: every number traceable to EVALUATION_REPORT.md / summary.md; no invented figures. → PASS.
- R3 MUST: action titles; ghost-deck test (titles alone tell the argument). → PASS.
- R4 MUST: one exhibit per results slide with a "so what"; citations on slides; References slide;
  conclusions last before appendix; contact placeholders on the final slide. → PASS.
- R5 MUST: no overflow, overlap or clipping in the rendered PNGs. → PASS after two fix rounds.
- R6 SHOULD: plain technical tone (no "leveraged/utilized"); ≥16 pt in tables, ≥17 pt body. → PASS
  (references at 14 pt, citations 13 pt, as academic-pptx allows).
- R7 SHOULD: speaker notes on every slide. → PASS.

## Design tokens
Calibri only (safe font, renders true in QA). White content slides, navy title slide. Colours: navy
`1F3A5F` (primary), amber `C9761F` (highlight, breadcrumbs), red `A8352A` (the attacker / bad outcome),
greys. Native charts (editable), native tables with value shading, shapes for diagrams. Breadcrumb line
above every title (deck > 15 slides). Slide numbers and footer on the layout.

## Ghost deck (titles only)
1 AgentBorder: a border for agent-to-agent commerce · 2 Buyer agents now trade with other companies’ agents,
and proving who an agent is doesn’t make it honest · 3 Without a border, the attacker gets paid in most held-out attacks
· 4 Strong and weak buyers fail in different ways, so one defense cannot cover both · 5 AgentBorder puts two
complementary layers at the border · 6 One gateway on the A2A wire carries every check · 7 The officer agent
plans, probes and revises · 8 Approval is a real pause, and the visa never reaches the model · 9 Each design
choice answers a measured failure · 10 Guardrails are enforced in code at six points · 11 The evaluation
varies only the border · 12 Paperwork + Patrol cut attacker payouts to 0% for all six buyers · 13 Patrol
catches held-out attacks a jailbreak detector misses · 14 A persistent attacker beats small models but not
frontier ones · 15 Frontier buyers recommend the attacker only when it is cheapest · 16 Paperwork catches
what Patrol can’t: clean text, bad passport · 17 Live attacks are stopped at different layers · 18 Safety costs 3%
of honest suppliers and about $4 a week · 19 The officer adds explanation, not detection · 20 State survives
restarts and redeploys · 21 These results hold for tested attacks in one domain · 22 Next: attack the border
itself · 23 Identity and inspection together stopped every tested payment to an attacker · 24 References · A Dev set · B Failure modes

## Review rounds (rendered with LibreOffice 25 → PDF → JPEG contact sheets)
- Round 1: titles centred (layout default) → left-aligned; slide 4 card text overflowed → shortened;
  slide 8 connector drawn over step numbers and "request_human_approval" broken mid-word → line drawn first,
  wording changed; slide 17 "$0.00005" wrapped and a label overlapped → smaller stat size, taller label;
  slides 18/20 sparse → larger tables; slide 15 99.5% rounded to 100% → one decimal.
- Round 2: slide 18 table met its note box → box moved and enlarged; slide 4 cards too tall → tightened.
- Dec 7 update: new slide 16 (identity check); slide 2 no longer says nobody inspects agent messages (the
  prior-art scan found gateways that do, e.g. Kong); slide 20 says Cloud Run was verified live; slide 9 and
  Appendix B corrected; presenter name added. `validate.py` PASSED; all 26 slides re-rendered and checked.
- Repository link on slide 23: github.com/pranay-obla/agentborder. No placeholders left.
