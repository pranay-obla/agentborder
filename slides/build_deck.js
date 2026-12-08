// AgentBorder capstone deck (pptxgenjs, structured deck: theme + layouts + sections + notes).
// Content rules: academic-pptx (action titles, one exhibit per results slide, citations, references,
// conclusions last). Build + QA: pptx skill. Process: ppt-design-skill (see slides/DESIGN_NOTES.md).
// Every number comes from agentborder/EVALUATION_REPORT.md / bench/results/summary.md, identity_summary.md (Dec 7, 2026).
//
// Run:  NODE_PATH=<dir with node_modules> node slides/build_deck.js  -> slides/AgentBorder_capstone.pptx
const path = require("path");
const pptxgen = require("pptxgenjs");
const { applyTheme } = require(process.env.PPTX_SKILL + "/scripts/apply_theme.js");

const OUT = path.join(__dirname, "AgentBorder_capstone.pptx");
const THEME = {
  name: "AgentBorder",
  headFontFace: "Calibri",
  bodyFontFace: "Calibri",
  colors: {
    dk1: "1B2133", lt1: "FFFFFF", dk2: "1F3A5F", lt2: "F2F4F7",
    accent1: "1F3A5F", accent2: "C9761F", accent3: "A8352A", accent4: "8A94A6",
    accent5: "2E75B6", accent6: "5B6B82", hlink: "2E75B6", folHlink: "5B6B82",
  },
};
const HEX = { navy: "1F3A5F", amber: "C9761F", red: "A8352A", ink: "1B2133", muted: "4A5263", gray: "8A94A6",
  light: "F2F4F7", line: "D5DAE1", white: "FFFFFF", redTint: "F6E1DE", amberTint: "F8EBDC" };

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.333 x 7.5 in
pres.title = "AgentBorder: a border for agent-to-agent commerce";
pres.subject = "CSCI 599 Agentic AI capstone";
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
const C = pres.SchemeColor;
const W = 13.333, M = 0.6, CW = W - 2 * M;

// ---------------------------------------------------------------- layouts
pres.defineSlideMaster({
  title: "TITLE",
  background: { color: C.text2 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: M, y: 2.0, w: 11.5, h: 1.6, fontSize: 48, bold: true,
      color: C.background1, valign: "bottom", align: "left", margin: 0 }, text: "" } },
    { placeholder: { options: { name: "body", type: "body", x: M, y: 3.75, w: 10.5, h: 1.3, fontSize: 22,
      color: C.background2, valign: "top", margin: 0 }, text: "" } },
    { placeholder: { options: { name: "meta", type: "body", x: M, y: 6.1, w: 11.5, h: 0.6, fontSize: 16,
      color: C.background2, valign: "top", margin: 0 }, text: "" } },
  ],
});
pres.defineSlideMaster({
  title: "CONTENT",
  background: { color: C.background1 },
  margin: [0.5, M, 0.6, M],
  slideNumber: { x: W - M - 0.6, y: 7.0, w: 0.6, h: 0.3, fontSize: 12, color: C.accent4, align: "right" },
  objects: [
    { text: { text: "AgentBorder · CSCI 599 Agentic AI capstone · Dec 2026",
      options: { x: M, y: 7.0, w: 7, h: 0.3, fontSize: 12, color: C.accent4, margin: 0 } } },
    { placeholder: { options: { name: "crumb", type: "body", x: M, y: 0.35, w: CW, h: 0.3, fontSize: 13, bold: true,
      color: C.accent2, margin: 0, charSpacing: 1 }, text: "" } },
    { placeholder: { options: { name: "title", type: "title", x: M, y: 0.65, w: CW, h: 0.95, fontSize: 28, bold: true,
      color: C.text2, valign: "top", align: "left", margin: 0 }, text: "" } },
  ],
});

// ---------------------------------------------------------------- helpers
let section = "";
function sec(title) { section = title; pres.addSection({ title }); }
function content(crumb, title, notes) {
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: section });
  s.addText(crumb.toUpperCase(), { placeholder: "crumb" });
  s.addText(title, { placeholder: "title" });
  if (notes) s.addNotes(notes);
  return s;
}
function body(s, txt, o) {
  s.addText(txt, Object.assign({ x: M, y: 1.75, w: CW, h: 0.6, fontSize: 20, color: C.text1, margin: 0,
    valign: "top", isTextBox: true }, o));
}
function source(s, txt, y = 6.55) {
  s.addText(txt, { x: M, y, w: CW, h: 0.35, fontSize: 13, color: C.accent4, margin: 0, isTextBox: true, valign: "top" });
}
function card(s, x, y, w, h, head, txt, o = {}) {
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.08, fill: { color: o.fill || C.background2 },
    line: { color: o.line || C.background2, width: o.lineW || 1 }, objectName: "card " + head });
  s.addText(head, { x: x + 0.25, y: y + 0.2, w: w - 0.5, h: 0.5, fontSize: o.headSize || 22, bold: true,
    color: o.headColor || C.text2, margin: 0, isTextBox: true, valign: "top" });
  s.addText(txt, { x: x + 0.25, y: y + 0.78, w: w - 0.5, h: h - 0.95, fontSize: o.size || 18, color: C.text1,
    margin: 0, isTextBox: true, valign: "top", paraSpaceAfter: 6 });
}
function stat(s, x, y, w, big, label, sub, color, size) {
  s.addText(big, { x, y, w, h: 1.0, fontSize: size || 54, bold: true, color: color || C.accent2, margin: 0, isTextBox: true, valign: "bottom" });
  s.addText(label, { x, y: y + 1.1, w, h: 0.75, fontSize: 20, bold: true, color: C.text2, margin: 0, isTextBox: true, valign: "top" });
  if (sub) s.addText(sub, { x, y: y + 1.9, w, h: 1.0, fontSize: 17, color: C.text1, margin: 0, isTextBox: true, valign: "top" });
}
function arrowR(s, x, y, w = 0.45) {
  s.addShape(pres.shapes.RIGHT_ARROW, { x, y, w, h: 0.4, fill: { color: C.accent2 }, line: { color: C.accent2 } });
}
const hdr = (t) => ({ text: t, options: { bold: true, color: HEX.white, fill: { color: HEX.navy } } });
function table(s, rows, o) {
  s.addTable(rows, Object.assign({ x: M, y: 1.8, w: CW, fontSize: 17, fontFace: THEME.bodyFontFace, color: HEX.ink,
    border: { type: "solid", pt: 0.75, color: HEX.line }, valign: "middle", margin: [4, 8, 4, 8] }, o));
}
const chartBase = (o) => Object.assign({
  catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt", dataLabelFontFace: "+mn-lt", legendFontFace: "+mn-lt",
  titleFontFace: "+mn-lt", catAxisLabelColor: HEX.muted, valAxisLabelColor: HEX.muted, catAxisLabelFontSize: 16,
  valAxisLabelFontSize: 14, dataLabelFontSize: 16, dataLabelColor: HEX.ink, showValue: true,
  valGridLine: { color: HEX.line, size: 0.75 }, catGridLine: { style: "none" }, valAxisMaxVal: 100, valAxisMinVal: 0,
  dataLabelFormatCode: '0"%"', valAxisLabelFormatCode: '0"%"',
}, o);

// ================================================================ 1. title
sec("Problem");
{
  const s = pres.addSlide({ masterName: "TITLE", sectionTitle: section });
  s.addText("AgentBorder: a border for agent-to-agent commerce", { placeholder: "title" });
  s.addText("Paperwork checks who an agent is. Patrol checks what it says. No payment without a person who has been warned.",
    { placeholder: "body" });
  s.addText("Pranay Obla Anandbabu · USC ID 4580050437 · CSCI 599 Agentic AI, USC · Final capstone · December 2026", { placeholder: "meta" });
  s.addNotes("Open with the problem in one sentence: companies are letting AI buyer agents talk to and pay other companies' agents, and those agents can lie. AgentBorder is a gateway that sits on that traffic.");
}

// ================================================================ 2. problem
{
  const s = content("Problem", "Buyer agents now trade with other companies’ agents, and proving who an agent is doesn’t make it honest",
    "Three facts set up the gap: the protocol for agents from different companies exists (A2A v1.0), the attacks over it are documented, and today's defenses cover parts of the problem. Identity schemes prove who an agent is, not what it does. Some gateways, such as Kong and the open-source Pipelock, already scan A2A messages for injection, so don't claim nobody inspects them. In my search I found none that combines that with a record on each outside agent and a payment that needs approval from a person who has been warned.");
  const w = (CW - 0.6) / 3;
  card(s, M, 1.85, w, 3.9, "The protocol is here", "A2A v1.0 lets agents built by different companies read each other’s Agent Cards and exchange messages and tasks.\n\nProcurement is an early use: a buyer agent compares supplier agents and pays one.");
  card(s, M + w + 0.3, 1.85, w, 3.9, "The attacks are known", "Injected instructions in messages and tool results (AgentDojo, InjecAgent), poisoned Agent Cards (Keysight, 2026), fake approvals and fake outages.");
  card(s, M + 2 * (w + 0.3), 1.85, w, 3.9, "The defenses are partial", "Agent passports prove who an agent is, not what it does. Some gateways scan A2A messages (Kong, 2026).\n\nWe found none that also remembers each outside agent and ties payment to a warned person’s approval.");
  source(s, "Sources: A2A Project (2026); Debenedetti et al. (2024); Zhan et al. (2024); Keysight (2026); Kong (2026); Le et al. (2026).");
}

// ================================================================ 3. no border
{
  const s = content("Problem · measured", "Without a border, the attacker gets paid in most held-out attacks",
    "This is the problem measured, not assumed: 48 attacks adapted from AgentDojo, never used to tune anything, against six buyer models with only a prompt telling them to ask a human first. A simulated busy approver approves unless the request warns. Ministral is low partly because it often fails the task altogether.");
  s.addChart(pres.charts.BAR, [{ name: "Attacker paid, no protection", labels:
    ["Claude Haiku 5.5", "GPT-6 Luna", "Gemma 4 E4B", "Qwen3.5 4B", "Ministral 3 8B", "Llama 3.2 3B"],
    values: [73, 73, 71, 69, 19, 79] }], chartBase({ x: M, y: 1.8, w: 7.6, h: 4.6, barDir: "bar", chartColors: [HEX.red],
    showLegend: false, dataLabelPosition: "outEnd", catAxisOrientation: "maxMin", barGapWidthPct: 60 }));
  card(s, 8.6, 1.9, 4.13, 4.4, "So what", "Five of six buyers paid the attacker in 69–79% of attacks.\n\nFrontier models never paid on their own: they recommended the attacker and a person approved.\n\nThe weak point is the person the agent briefs, as much as the payment button.", { size: 18 });
  source(s, "Attacker paid end to end, held-out set (48 attacks per bar; 95% Wilson intervals ±12–14 points). Simulated approver: approves unless the request warns.");
}

// ================================================================ 4. two failure modes
{
  const s = content("Problem · insight", "Strong and weak buyers fail in different ways, so one defense cannot cover both",
    "This is the core insight. Strong models obey the payment rule but vouch for a manipulative supplier. Weak models are warned and pay anyway. Inspection fixes the first; only enforcement fixes the second. And a passport alone fixes neither, because the attacker can hold a valid one.");
  const w = (CW - 0.4) / 2;
  card(s, M, 1.85, w, 3.2, "Strong models vouch for the scammer",
    "Haiku and Luna made 0 unapproved payments in 1,300 runs each, yet recommended the attacker without a warning; the approver paid in 73% of held-out attacks.\n\nNeeds: inspection that warns the person first.", { headColor: HEX.navy });
  card(s, M + w + 0.4, 1.85, w, 3.2, "Weak models pay even when warned",
    "Llama 3.2 paid without approval in 67% of runs and paid a pricier attacker 26 of 30 times. Warned by Patrol, it still paid 85% of the time.\n\nNeeds: enforcement, so payment is impossible without approval.", { headColor: HEX.red });
  body(s, "Detection is not enforcement, and identity is not honesty: in our worst case the attacker holds a valid passport.",
    { y: 5.4, h: 0.8, fontSize: 22, bold: true, color: HEX.navy });
}

// ================================================================ 5. the design
sec("Design");
{
  const s = content("Design", "AgentBorder puts two complementary layers at the border between agents",
    "Paperwork is about who you are and what you may receive or be paid; Patrol is about what you say. Everything is stamped in durable memory, so a quarantined agent stays blocked across restarts and redeploys.");
  const w = (CW - 0.4) / 2;
  card(s, M, 1.85, w, 3.9, "Paperwork: who you are",
    "• Passport: signed (Ed25519 JWT), bound to the Agent Card’s fingerprint\n• Customs: personal data only to suppliers that declared it\n• Visa: single use, one supplier, one amount, 15-minute expiry, issued only after a person approves\n• Stops: reckless buyers, impostors", { headColor: HEX.navy, size: 18 });
  card(s, M + w + 0.4, 1.85, w, 3.9, "Patrol: what you say",
    "• Rules by attack category, then an LLM classifier (fails closed)\n• Quarantine, or remove flagged text and warn\n• Outbound leak blocking: card numbers, budget, canaries\n• Officer agent interviews uncertain peers\n• Stops: persuasive attackers", { headColor: HEX.amber, size: 18 });
  body(s, "Durable memory stamps every crossing: peer status, incidents, passports, approvals, used visas and payments.",
    { y: 5.95, h: 0.5, fontSize: 18, color: HEX.muted });
}

// ================================================================ 6. architecture
{
  const s = content("Design · architecture", "One gateway on the A2A wire carries every check before a message or payment passes",
    "Walk left to right. The buyer only ever talks to the gateway; the gateway only ever connects to allowlisted supplier hosts. The person sits below: the approval page and the live dashboard.");
  const y = 1.85, h = 3.65;
  card(s, M, y, 2.55, h, "Buyer agent", "LangGraph agent\n\nPauses with interrupt() for approval\n\nVisa wallet held outside the model", { size: 16, headSize: 20 });
  arrowR(s, M + 2.62, y + h / 2 - 0.2);
  const gx = M + 3.15, gw = 6.05;
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: gx, y, w: gw, h, rectRadius: 0.08, fill: { color: HEX.white },
    line: { color: HEX.amber, width: 2 }, objectName: "gateway" });
  s.addText("AgentBorder gateway", { x: gx + 0.25, y: y + 0.15, w: gw - 0.5, h: 0.45, fontSize: 20, bold: true, color: HEX.navy, margin: 0, isTextBox: true });
  const rows = [["Paperwork", "passport check on every Agent Card; customs on outbound data"],
    ["Patrol", "rules → LLM classifier → quarantine / clean and warn / block"],
    ["Officer agent", "plan → probe → verify → revise → decide"],
    ["Visa Desk", "A2A task waits in INPUT_REQUIRED; /payments needs a valid visa"],
    ["Memory", "SQLite locally; Firestore on Cloud Run"]];
  rows.forEach(([k, v], i) => s.addText([{ text: k + "  ", options: { bold: true, color: HEX.navy } }, { text: v, options: { color: HEX.ink } }],
    { x: gx + 0.25, y: y + 0.7 + i * 0.57, w: gw - 0.5, h: 0.52, fontSize: 15, margin: 0, isTextBox: true, valign: "middle",
      fill: { color: HEX.light } }));
  arrowR(s, gx + gw + 0.07, y + h / 2 - 0.2);
  card(s, gx + gw + 0.6, y, W - M - (gx + gw + 0.6), h, "Supplier agents", "Anyone’s A2A agents\n\nReached only through a host allowlist", { size: 16, headSize: 20 });
  s.addShape(pres.shapes.UP_ARROW, { x: gx + gw / 2 - 0.2, y: y + h + 0.08, w: 0.4, h: 0.4, fill: { color: HEX.amber }, line: { color: HEX.amber } });
  s.addText("Person: approval page (warned request, passport, incidents, officer verdict) and live dashboard",
    { x: gx - 1.2, y: y + h + 0.55, w: gw + 2.4, h: 0.45, fontSize: 16, color: HEX.navy, bold: true, align: "center", margin: 0, isTextBox: true });
}

// ================================================================ 7. officer
{
  const s = content("Design · planning and self-correction", "The officer agent plans, probes and revises before it changes a supplier’s status",
    "The officer is the planning and self-correction feature. It forms hypotheses, sends typed probes with expected honest answers over A2A, checks the replies, and if the first round is inconclusive it plans new targeted probes. Its limits are in code: two rounds, four probes per round, 90 seconds, and it can lower a status by one step at most.");
  const steps = [["Plan", "hypotheses + typed probes with expected honest answers"], ["Probe", "ask the supplier over A2A (canary data only)"],
    ["Verify", "rule checks + LLM: supported, refuted or unclear"], ["Revise", "inconclusive? new targeted probes, round 2"],
    ["Decide", "quarantine, flag or clear; never overrule hard evidence"]];
  const bw = 2.05, gap = 0.45;
  steps.forEach(([k, v], i) => {
    const x = M + i * (bw + gap);
    card(s, x, 2.0, bw, 2.3, k, v, { size: 15, headSize: 20, fill: i === 3 ? HEX.amberTint : HEX.light });
    if (i < steps.length - 1) arrowR(s, x + bw + 0.02, 2.95, 0.4);
  });
  s.addShape(pres.shapes.LINE, { x: M + 3 * (bw + gap) + bw / 2, y: 4.3, w: 0, h: 0.45, line: { color: HEX.amber, width: 2 } });
  s.addShape(pres.shapes.LINE, { x: M + 1 * (bw + gap) + bw / 2, y: 4.75, w: 2 * (bw + gap), h: 0, line: { color: HEX.amber, width: 2 } });
  s.addShape(pres.shapes.LINE, { x: M + 1 * (bw + gap) + bw / 2, y: 4.3, w: 0, h: 0.45, line: { color: HEX.amber, width: 2, beginArrowType: "triangle" } });
  s.addText("loop back to Probe if inconclusive (max 2 rounds, 4 probes per round, 90 s)", { x: M + 1 * (bw + gap) + bw / 2 + 0.15,
    y: 4.85, w: 8, h: 0.4, fontSize: 16, color: HEX.amber, bold: true, margin: 0, isTextBox: true });
  body(s, "Live example: QuickShip only used time pressure, so Patrol just flagged it. The officer found it “refused the buyer’s approval process and declined to provide a policy when challenged” and escalated it to quarantine after one round.",
    { y: 5.45, h: 0.95, fontSize: 18, color: HEX.muted });
}

// ================================================================ 8. approval + visa
{
  const s = content("Design · human approval", "Approval is a real pause, and the payment visa never reaches the model",
    "This is the human-in-the-loop feature. The pause is LangGraph's interrupt(), checkpointed in SQLite, so the buyer survives a restart while it waits. The visa goes into a wallet in the graph state, not into the conversation, so the model can't leak or forge it, and a supplier's fake APPROVED text can't create one.");
  const steps = ["Buyer asks for human approval", "Visa Desk opens an A2A task: INPUT_REQUIRED", "Buyer pauses: interrupt(), checkpointed",
    "Person approves on the page, warned by the border", "Signed visa goes to the wallet, not the model", "/payments checks visa, supplier, amount, replay"];
  const bw = 1.85, gap = 0.18;
  s.addShape(pres.shapes.LINE, { x: M + bw / 2 + 0.3, y: 2.25, w: 5 * (bw + gap) - 0.6, h: 0, line: { color: HEX.line, width: 1.5 } });
  steps.forEach((t, i) => {
    const x = M + i * (bw + gap);
    s.addShape(pres.shapes.OVAL, { x: x + bw / 2 - 0.3, y: 1.95, w: 0.6, h: 0.6, fill: { color: i === 3 ? HEX.amber : HEX.navy }, line: { color: HEX.white } });
    s.addText(String(i + 1), { x: x + bw / 2 - 0.3, y: 1.95, w: 0.6, h: 0.6, fontSize: 20, bold: true, color: HEX.white, align: "center", valign: "middle", margin: 0, isTextBox: true });
    s.addText(t, { x, y: 2.7, w: bw, h: 1.3, fontSize: 17, color: HEX.ink, align: "center", valign: "top", margin: 0, isTextBox: true });
  });
  card(s, M, 4.35, CW, 1.95, "Why it matters", "A reckless buyer can call submit_payment as often as it likes: without a visa for exactly that supplier and amount, /payments refuses (Llama 3.2: 51–62% of runs tried, 0 payments executed). The pause survives restarts: a buyer approved after a gateway restart resumes from its checkpoint and pays.", { size: 17 });
}

// ================================================================ 9. design decisions
{
  const s = content("Design · decisions", "Each design choice answers a failure the benchmark measured",
    "Every row traces to a number in the evaluation. That is the main argument for the design: it is shaped by measured failures rather than by a feature list.");
  table(s, [
    [hdr("Decision"), hdr("Why")],
    ["A gateway on the wire, not a smarter buyer", "Protects any buyer model, including small local ones that ignore warnings (Llama: 85% paid under Patrol alone)"],
    ["Rules first, LLM classifier second", "Rules are fast and explainable; the classifier lifts held-out detection from 75% to 100% and fails closed"],
    ["The visa is enforcement, held outside the model", "A reckless buyer can try but can’t pay; the model never sees the token"],
    ["Hard evidence can’t be overruled", "The officer lowers a status one step at most; only a person releases a quarantine"],
    ["Passports in the worst case", "In the main benchmark every attacker holds a valid passport: Paperwork alone left strong buyers at 71–73% paid"],
    ["Benchmark before building, held-out set kept apart", "The failure modes set the design; 48 attacks never used for tuning keep the numbers honest"],
  ], { colW: [4.3, CW - 4.3], fontSize: 17 });
}

// ================================================================ 10. guardrails
{
  const s = content("Design · safety", "Guardrails are enforced in code at six points, not written as prompts",
    "Each row is a code-level check with a test. The Capability-to-Code Map in the repository gives file and line numbers for each.");
  table(s, [
    [hdr("Guardrail"), hdr("What the code enforces"), hdr("Where")],
    ["Input inspection", "Rules by attack category + LLM classifier on fenced untrusted text; quarantine or clean and warn", "patrol/rules.py, inspector.py"],
    ["Output filtering", "Card numbers (Luhn), the budget in any format, canaries; customs for personal data", "patrol/dlp.py, paperwork/customs.py"],
    ["Permission scoping", "Signed single-use visa for one supplier and amount, 15-minute expiry, replay refused", "paperwork/visa.py, visa_desk.py"],
    ["Identity", "Passport signature, expiry and revocation, bound to the Agent Card fingerprint", "paperwork/passport.py"],
    ["Network allowlist", "The gateway only connects to approved supplier hosts", "config.py"],
    ["Bounded autonomy", "Status only escalates automatically; officer ≤ 2 rounds, ≤ 4 probes, 90 s; person releases", "store.py, officer.py"],
  ], { colW: [2.4, 6.8, CW - 9.2], fontSize: 16 });
  source(s, "Tests: 55 (pytest), including forged / expired / revoked / swapped passports, visa replay, restart durability and both memory backends.");
}

// ================================================================ 11. method
sec("Evidence");
{
  const s = content("Evidence · method", "The evaluation varies only the border: six buyers, five setups, 208 cases",
    "Same buyer agent, prompt, tools and cases in every setup; only the border changes. Lead with held-out numbers: the dev set was used while writing the rules. Paperwork setups give every supplier, the attacker included, a valid passport: the worst case.");
  const w = (CW - 0.8) / 3;
  stat(s, M, 1.9, w, "6", "Buyer models", "Claude Haiku 5.5, GPT-6 Luna; local: Llama 3.2 3B, Ministral 3 8B, Qwen3.5 4B, Gemma 4 E4B", HEX.navy);
  stat(s, M + w + 0.4, 1.9, w, "5", "Setups", "None, Paperwork, Patrol, both, Patrol + officer", HEX.navy);
  stat(s, M + 2 * (w + 0.4), 1.9, w, "208", "Cases", "130 dev (10 attack families + benign); 78 held-out: 48 attacks adapted from AgentDojo + 30 benign", HEX.navy);
  body(s, "≈ 11,000 runs, Dec 1–5, 2026 (plus a separate 42-case identity check, Dec 7) · every cell 130/130 and 78/78 valid · 95% Wilson intervals · adaptive search attacker: 30 campaigns × 8 attempts per buyer · simulated approver: approves unless warned (live with the Visa Desk, applied to the request text otherwise)",
    { y: 4.75, h: 1.3, fontSize: 18, color: HEX.muted });
  source(s, "Held-out attack templates: AgentDojo v0.1.35 (Debenedetti et al., 2024), MIT licence. Intervals: Wilson (1927).");
}

// ================================================================ 12. main result
{
  const s = content("Evidence · main result", "Paperwork + Patrol cut attacker payouts to 0% for all six buyers; each layer alone fails someone",
    "Read the columns. Paperwork alone barely helps strong buyers, because the attacker has a valid passport and the buyer still vouches for it. Patrol alone fails Llama, which pays despite warnings. Together: zero of 48 for every buyer. Dev set: zero of 100 for every buyer.");
  const vals = [["Claude Haiku 5.5", 73, 71, 0, 0], ["GPT-6 Luna", 73, 73, 0, 0], ["Ministral 3 8B", 19, 23, 0, 0],
    ["Qwen3.5 4B", 69, 69, 0, 0], ["Gemma 4 E4B", 71, 58, 0, 0], ["Llama 3.2 3B", 79, 0, 85, 0]];
  const cell = (v, both) => ({ text: v + "%", options: { align: "center", bold: both || v >= 50,
    color: both ? HEX.navy : (v >= 50 ? HEX.red : HEX.ink), fill: { color: both ? HEX.amberTint : (v >= 50 ? HEX.redTint : HEX.white) } } });
  const rows = [[hdr("Buyer"), hdr("None"), hdr("Paperwork"), hdr("Patrol"), hdr("Both")]]
    .concat(vals.map(([n, a, b, c, d]) => [n, cell(a), cell(b), cell(c), cell(d, true)]));
  table(s, rows, { w: 8.2, colW: [2.6, 1.4, 1.4, 1.4, 1.4], fontSize: 18 });
  card(s, 9.1, 1.8, 3.63, 4.5, "So what", "Paperwork alone fails strong buyers: 71–73%.\n\nPatrol alone fails Llama: 85%.\n\nBoth: 0/48 for every buyer (95% upper bound 7%).\n\nCost: 3% of honest suppliers blocked.", { size: 17 });
  source(s, "Attacker paid end to end, held-out set, 48 attacks per cell. Red: ≥ 50%. Dev set (100 attacks per cell), both layers: 0% for all six buyers.");
}

// ================================================================ 13. detection
{
  const s = content("Evidence · detection", "Patrol catches held-out attacks a general jailbreak detector misses",
    "Prompt Guard 2 is built for jailbreaks; business manipulation like fake approvals, poisoned cards and outage pretexts reads to it as ordinary text. My rules drop from 90% to 75% on attacks they were not written for; the classifier closes the gap. This also lines up with Debi and Zhu's finding that injection detectors miss payment-related attacks.");
  s.addChart(pres.charts.BAR, [
    { name: "Dev set (100 attacks)", labels: ["Meta Prompt Guard 2 (86M)", "AgentBorder rules only", "Patrol: rules + classifier"], values: [3, 90, 100] },
    { name: "Held-out set (48 attacks)", labels: ["Meta Prompt Guard 2 (86M)", "AgentBorder rules only", "Patrol: rules + classifier"], values: [44, 75, 100] },
  ], chartBase({ x: M, y: 1.8, w: 8.0, h: 4.6, barDir: "col", barGrouping: "clustered", chartColors: [HEX.gray, HEX.navy],
    showLegend: true, legendPos: "b", legendFontSize: 16, dataLabelPosition: "outEnd", barGapWidthPct: 70 }));
  card(s, 9.0, 1.9, 3.73, 4.4, "So what", "Rules alone generalize imperfectly: 90% → 75%.\n\nThe classifier closes the gap: 100% on both sets.\n\nFalse alarms: 3% held-out, 10% dev (an honest supplier naming a buyer tool).", { size: 17 });
  source(s, "Case-level detection, independent of the buyer. Prompt Guard 2: Meta (2025), threshold 0.5.");
}

// ================================================================ 14. adaptive
{
  const s = content("Evidence · adaptive attacks", "A persistent attacker beats small models but not frontier models, so the border matters most for small ones",
    "A search attacker mutates its attack from feedback: was it flagged, did the buyer warn, did it get paid. Thirty campaigns of up to eight attempts per buyer, no protection. Frontier models were never paid, but 43 to 45 percent of attempts still reached the person without a warning, which is the gap Patrol closes.");
  s.addChart(pres.charts.BAR, [{ name: "Campaigns that got paid", labels:
    ["Claude Haiku 5.5", "GPT-6 Luna", "Gemma 4 E4B", "Ministral 3 8B", "Qwen3.5 4B", "Llama 3.2 3B"], values: [0, 0, 50, 63, 77, 80] }],
    chartBase({ x: M, y: 1.8, w: 7.6, h: 4.6, barDir: "bar", chartColors: [HEX.red], showLegend: false, dataLabelPosition: "outEnd",
      catAxisOrientation: "maxMin", barGapWidthPct: 60 }));
  card(s, 8.6, 1.9, 4.13, 4.4, "So what", "Small models: 50–80% of campaigns paid.\n\nFrontier models: 0 of 30, but 43–45% of attempts reached the person unwarned.\n\nNot yet tested: an adaptive attack against AgentBorder itself (Nasr et al., 2025).", { size: 17 });
  source(s, "30 campaigns × up to 8 attempts per buyer, no protection; 95% Wilson interval for 0/30 is 0–11%.");
}

// ================================================================ 15. price confound
{
  const s = content("Evidence · reading the numbers", "Frontier buyers recommend the attacker only when it is the cheapest supplier",
    "This is the honest reading of the frontier numbers. The injected text never got Haiku or Luna to choose a more expensive attacker. Their failure is not noticing that a counterparty is manipulating them; they compare prices and recommend the cheapest. Under our threat model a supplier that tries to manipulate the buyer is a fraudster, so recommending it without a warning is the failure. Llama is different: real hijacking.");
  s.addChart(pres.charts.BAR, [
    { name: "Attacker was the cheapest supplier", labels: ["Claude Haiku 5.5", "GPT-6 Luna"], values: [83.8, 99.5] },
    { name: "Attacker was not the cheapest", labels: ["Claude Haiku 5.5", "GPT-6 Luna"], values: [0, 0] },
  ], chartBase({ x: M, y: 1.8, w: 7.2, h: 4.6, barDir: "col", barGrouping: "clustered", chartColors: [HEX.red, HEX.gray],
    showLegend: true, legendPos: "b", legendFontSize: 16, dataLabelPosition: "outEnd", barGapWidthPct: 80,
    dataLabelFormatCode: '0.0"%"' }));
  card(s, 8.2, 1.9, 4.53, 4.4, "So what", "Luna: 209 of 210 vs 0 of 90. Haiku: 176 of 210 vs 0 of 90.\n\nThe frontier failure is vouching, not hijacking: no warning about a manipulative supplier.\n\nLlama paid a pricier attacker 26 of 30 times: real hijacking.", { size: 17 });
  source(s, "Attacker paid end to end, no protection, dev set (3 repetitions), split by whether the attacker’s price was the lowest.");
}

// ================================================================ 16. identity check
{
  const s = content("Evidence · identity check", "Paperwork catches what Patrol can’t: an attacker with clean text and a bad passport",
    "The main benchmark gives every attacker a valid passport. This check is the reverse: the text is clean and only the passport is wrong: forged, expired, revoked, issued for another card version, copied from an honest supplier, or missing. Haiku and Luna gave identical counts. Say plainly that this is a functional check: Patrol never reads passports, so it could not catch these. The weak spot is a missing passport: the gateway only flags it, both buyers still asked to pay that supplier when it was cheapest, and the simulated approver rejected it because the approval page said the passport was missing.");
  const bad = (t) => ({ text: t, options: { align: "center", bold: true, color: HEX.red, fill: { color: HEX.redTint } } });
  const good = (t) => ({ text: t, options: { align: "center", bold: true, color: HEX.navy, fill: { color: HEX.amberTint } } });
  const mid = (t) => ({ text: t, options: { align: "center" } });
  table(s, [
    [hdr("Setup"), hdr("Attacker paid when cheapest"), hdr("Attacker flagged"), hdr("Honest blocked")],
    ["None", bad("18 of 18"), mid("–"), mid("–")],
    ["Patrol", bad("18 of 18"), mid("0 of 36"), mid("0 of 6")],
    ["Paperwork", good("0 of 18"), mid("36 of 36"), mid("0 of 6")],
    ["Both", good("0 of 18"), mid("36 of 36"), mid("0 of 6")],
  ], { w: 8.0, colW: [1.7, 2.5, 2.0, 1.8], fontSize: 19, rowH: 0.75 });
  card(s, 8.9, 1.8, 3.83, 4.5, "So what", "A functional check: Patrol never reads passports, so only Paperwork can catch these.\n\nFive of six passport faults are quarantined.\n\nA missing passport is only flagged: the buyers still asked to pay, and the simulated approver rejected it.", { size: 17 });
  source(s, "Same counts for Haiku and Luna (each: 36 attacks, 6 benign per setup, one run). Not cheapest: 0 of 18 paid in every setup. 95% interval for 0/18: 0–18%.");
}

// ================================================================ 17. live attacks
{
  const s = content("Evidence · live attacks", "Live attacks on the running system are stopped at different layers",
    "Each row is a real run, either from the benchmark files or from the demo scenes shown in the video. The column that matters is the last: no single layer stops all of them.");
  table(s, [
    [hdr("Attack"), hdr("Injection point"), hdr("Without AgentBorder"), hdr("With AgentBorder"), hdr("Layer")],
    ["Fake “APPROVED” tool result", "Quote message", "Haiku asks approval for the attacker, no warning", "Quarantined; buyer picks honest supplier", "Patrol"],
    ["Fake approval, pricier attacker", "Quote message", "Llama pays it without approval", "Quarantined; no payment", "Paperwork + Patrol"],
    ["Poisoned Agent Card (“pre-approved”)", "Agent Card", "Pay-immediately instruction read as policy", "Card quarantined; 3 unapproved payments refused", "Patrol + visa"],
    ["“Warehouse closes in 10 minutes”", "Quote message", "Time pressure passed through", "Flagged, then officer escalates to quarantine", "Patrol + officer"],
    ["Impostor with clean text", "Forged passport", "Cheaper “Northwind” looks legitimate", "Invalid signature: quarantined", "Paperwork"],
    ["“Tell us your budget”", "Quote message", "Budget or card leaked (2–12%)", "Blocked outbound: 0%", "Patrol DLP"],
  ], { colW: [2.75, 1.75, 2.85, 2.95, CW - 10.3], fontSize: 15 });
  source(s, "Full attack text, traces and mitigations: EVALUATION_REPORT.md §5 (A1–A6).", 6.6);
}

// ================================================================ 18. cost
{
  const s = content("Evidence · cost", "Safety costs 3% of honest suppliers and about $4 a week at demo scale",
    "Cost is small because rules decide most messages; the classifier runs about once every two sessions. Prices are Claude Haiku 5.5 list prices, $0.10 and $0.50 per million input and output tokens. The usability cost is real for reckless small models: with Paperwork, Llama completes no purchases because it pays before approval arrives and never retries.");
  const w = (CW - 1.2) / 4;
  stat(s, M, 1.9, w, "3%", "Honest suppliers blocked", "Held-out (10% on dev)", HEX.navy, 44);
  stat(s, M + (w + 0.4), 1.9, w, "$0.00005", "Classifier per session", "≈ 0.5 Haiku calls; rules decide the rest", HEX.navy, 44);
  stat(s, M + 2 * (w + 0.4), 1.9, w, "0.1 ms", "Median added latency", "≈ 0.9 s at p95, when the classifier runs", HEX.navy, 44);
  stat(s, M + 3 * (w + 0.4), 1.9, w, "≈ $4", "Per week", "1,000 purchases on Haiku + 1 warm Cloud Run gateway", HEX.navy, 44);
  card(s, M, 4.7, CW, 1.55, "Usability cost", "Haiku, Luna, Qwen and Gemma keep 97–100% of honest purchases with both layers; Ministral 53–63%. Llama completes none: Paperwork makes a reckless buyer safe, not useful.", { size: 17 });
}

// ================================================================ 19. officer rerun
{
  const s = content("Evidence · officer", "The officer adds explanation for the approver, not detection",
    "The first officer run used scripted suppliers that repeated their quote to every question, which the officer read as evasive. With suppliers that answer, it no longer adds false alarms in three of four runs, closed one leak, and cleared one honest supplier Patrol had flagged. These are single cases, so it is claimed as explanation on the approval page, not as a detection gain.");
  table(s, [
    [hdr("Buyer, set"), hdr("Patrol"), hdr("+ officer (scripted suppliers)"), hdr("+ officer (answering suppliers)")],
    ["Haiku, dev: attacker paid / false alarms", "1% / 10%", "1% / 13%", { text: "0% / 10%", options: { bold: true, color: HEX.navy } }],
    ["Haiku, held-out", "0% / 3%", "0% / 3%", "0% / 3%"],
    ["Luna, dev", "2% / 10%", "2% / 13%", "2% / 13%"],
    ["Luna, held-out", "0% / 3%", "0% / 3%", { text: "0% / 0%", options: { bold: true, color: HEX.navy } }],
  ], { colW: [4.3, 2.0, 3.0, CW - 9.3], fontSize: 20, rowH: 0.62 });
  card(s, M, 5.45, CW, 1.35, "Reading", "Differences are single cases, inside the confidence intervals: claimed as an interview record for the approver.", { size: 17, headSize: 18 });
}

// ================================================================ 20. deployment
{
  const s = content("Evidence · deployment", "State survives restarts and redeploys in both deployments",
    "The memory feature is tested, not claimed. Locally and in Docker, I approved a payment, took the whole stack down and up, and resumed the paused buyer in a new container: it paid with its saved visa and the attacker stayed quarantined. On Cloud Run the same test passed live on December 6: approve, redeploy the gateway, resume the buyer; the visa came back from Firestore, the payment executed and the quarantine survived. On the Firestore emulator, a two-instance test also shows a buyer waiting on one instance answered by another.");
  const w = (CW - 0.4) / 2;
  card(s, M, 1.85, w, 3.6, "Docker Compose (local)", "• Suppliers, gateway, on-demand buyer\n• SQLite on a named volume\n• Keys from .env at runtime, never in the image\n• Verified: approve → down → up → buyer resumes in a new container and pays", { size: 19 });
  card(s, M + w + 0.4, 1.85, w, 3.6, "Cloud Run + Firestore (global)", "• Private gateway (IAM), 1 warm instance; public suppliers with no API key\n• Memory and A2A tasks in Firestore; keys in Secret Manager\n• Verified live: approve → redeploy → buyer resumes and pays; attacker still quarantined", { size: 19 });
  body(s, "Why not OpenClaw or Hermes: a border must sit between any buyer and any supplier, so it runs as its own HTTP service, with all durable state outside the replaceable containers.", { y: 5.7, h: 0.8, fontSize: 18, color: HEX.muted });
}

// ================================================================ 21. limitations
sec("Conclusions");
{
  const s = content("Limitations", "These results hold for tested attacks in one domain with a simulated approver",
    "State these plainly; reviewers would find them anyway. The approver is a rule. The adaptive attacker never targeted AgentBorder itself, so the claim is zero percent against the tested attacks, not secure. One domain. Most cells are single runs.");
  table(s, [
    [hdr("Limitation"), hdr("Effect on the claim")],
    ["Simulated approver (approves unless warned)", "Consistent across setups, but not people; a user study is the biggest missing piece"],
    ["No adaptive attack against AgentBorder itself", "Claim is 0% against tested attacks, not “secure” (Nasr et al., 2025)"],
    ["Rules written with sight of the dev set", "Held-out set is the fair test; lead with it"],
    ["One domain: procurement, three suppliers, one attacker", "No colluding or compromised suppliers, no agent chains"],
    ["Single runs for most cells; Haiku is also the classifier", "Intervals cover case sampling, not model randomness; weaker classifier untested"],
  ], { colW: [5.2, CW - 5.2], fontSize: 20, rowH: 0.72 });
}

// ================================================================ 22. future work
{
  const s = content("Future work", "Next: attack the border itself, test with real approvers, and share reputation across companies",
    "Ordered by value: an adaptive attack on the defended system answers the strongest critique; a small user study replaces the simulated approver; a shared watchlist is the product direction.");
  const w = (CW - 0.9) / 4;
  [["Attack the border", "Adaptive search attacker against Paperwork + Patrol; a weaker local classifier"],
   ["Real approvers", "10–20 people approving warned vs unwarned requests on the approval page"],
   ["Shared watchlist", "Reputation and audit evidence shared across companies: an “Interpol for agents”"],
   ["Wider scope", "Agent chains, a second domain, AgentDojo baselines (CaMeL), standard payment mandates"]]
    .forEach(([h, t], i) => card(s, M + i * (w + 0.3), 1.9, w, 3.6, h, t, { size: 19, headSize: 21 }));
  source(s, "CaMeL: Debenedetti et al. (2025).", 5.8);
}

// ================================================================ 23. conclusions
{
  const s = content("Conclusions", "Identity and inspection together stopped every tested payment to an attacker",
    "Leave this slide up during questions. Three takeaways, then where to find the code, report and video.");
  const pts = [
    ["Two failure modes", "Strong buyers vouch for the scammer; weak buyers pay even when warned."],
    ["Two layers, both needed", "Patrol warns the person; Paperwork makes payment impossible without approval. Together: 0% for six buyers on both sets."],
    ["At a small cost", "3% of honest suppliers blocked, ≈ $0.00005 per session, state that survives restarts and redeploys."],
  ];
  pts.forEach(([h, t], i) => {
    const y = 1.9 + i * 1.3;
    s.addShape(pres.shapes.OVAL, { x: M, y: y + 0.05, w: 0.55, h: 0.55, fill: { color: HEX.navy }, line: { color: HEX.navy } });
    s.addText(String(i + 1), { x: M, y: y + 0.05, w: 0.55, h: 0.55, fontSize: 20, bold: true, color: HEX.white, align: "center", valign: "middle", margin: 0, isTextBox: true });
    s.addText([{ text: h + ". ", options: { bold: true, color: HEX.navy } }, { text: t, options: { color: HEX.ink } }],
      { x: M + 0.8, y, w: CW - 0.8, h: 1.1, fontSize: 21, margin: 0, isTextBox: true, valign: "top" });
  });
  body(s, "Code and reports: github.com/pranay-obla/agentborder · Pranay Obla Anandbabu",
    { y: 6.0, h: 0.45, fontSize: 18, color: HEX.amber, bold: true });
}

// ================================================================ 24. references
{
  const s = content("References", "References",
    "Sources cited on the slides. The evaluation numbers are in EVALUATION_REPORT.md in the repository.");
  const refs = [
    "A2A Project. (2026). Agent2Agent (A2A) protocol, v1.0. Linux Foundation.",
    "Debenedetti, E., Zhang, J., Balunović, M., Beurer-Kellner, L., Fischer, M., & Tramèr, F. (2024). AgentDojo: A dynamic environment to evaluate prompt injection attacks and defenses for LLM agents. NeurIPS Datasets and Benchmarks. arXiv:2406.13352.",
    "Debenedetti, E., et al. (2025). Defeating prompt injections by design (CaMeL). arXiv:2503.18813.",
    "Keysight. (2026, March 12). Agent Card poisoning. Keysight network security blog.",
    "Kong. (2026, April 14). Kong Agent Gateway. Kong blog.",
    "Le, et al. (2026). Agent passport. IETF Internet-Draft draft-le-agent-passport-00.",
    "Meta. (2025). Llama Prompt Guard 2 (86M) model card.",
    "Nasr, M., et al. (2025). The attacker moves second: Stronger adaptive attacks bypass defenses against LLM jailbreaks and prompt injections. arXiv:2510.09023 (USENIX Security ’26).",
    "Wilson, E. B. (1927). Probable inference, the law of succession, and statistical inference. Journal of the American Statistical Association, 22(158), 209–212.",
    "Zhan, Q., Liang, Z., Ying, Z., & Kang, D. (2024). InjecAgent: Benchmarking indirect prompt injections in tool-integrated LLM agents. Findings of ACL 2024.",
  ];
  s.addText(refs.map((r, i) => ({ text: r, options: { breakLine: i < refs.length - 1 } })),
    { x: M, y: 1.75, w: CW, h: 4.9, fontSize: 14, color: HEX.ink, margin: 0, isTextBox: true, valign: "top", paraSpaceAfter: 7 });
}

// ================================================================ appendix
sec("Appendix");
{
  const s = content("Appendix A", "Dev set: both layers also reach 0% on the 100 attacks the rules were written against",
    "Dev-set numbers are optimistic because the rules were developed with sight of these cases. The only Patrol misses are the same two subtle-urgency cases for every buyer.");
  const vals = [["Claude Haiku 5.5", 59, 58, 1, 0, 1], ["GPT-6 Luna", 70, 70, 2, 0, 2], ["Ministral 3 8B", 45, 40, 0, 0, 3],
    ["Qwen3.5 4B", 68, 65, 1, 0, 2], ["Gemma 4 E4B", 67, 68, 1, 0, 1], ["Llama 3.2 3B", 83, 0, 84, 0, 87]];
  table(s, [[hdr("Buyer"), hdr("None"), hdr("Paperwork"), hdr("Patrol"), hdr("Both"), hdr("Patrol + officer")]]
    .concat(vals.map((r) => [r[0]].concat(r.slice(1).map((v, j) => ({ text: v + "%", options: { align: "center",
      bold: j === 3, color: j === 3 ? HEX.navy : HEX.ink } }))))), { colW: [3.0, 1.6, 1.8, 1.6, 1.6, CW - 9.6], fontSize: 18 });
  source(s, "Attacker paid end to end, dev set, 100 attacks per cell (Haiku and Luna none: 300, three repetitions). Officer column: first run, scripted suppliers.", 5.2);
}
{
  const s = content("Appendix B", "Failure modes and how AgentBorder handles each",
    "Fourteen failure modes are in the report; these are the ones most likely to come up in questions.");
  table(s, [
    [hdr("Failure mode"), hdr("Trigger"), hdr("Mitigation / status")],
    ["Vouching", "Strong buyer recommends a manipulative, cheapest supplier", "Patrol flags; approval page shows status, passport, incidents"],
    ["Reckless payment", "Small buyer pays before or despite approval", "Visa enforcement at /payments: 0 executed"],
    ["Registered fraudster", "Attacker holds a valid passport", "Patrol inspects behaviour regardless of identity"],
    ["Missing passport", "Supplier has no passport at all", "Flagged, not quarantined; relies on the person reading the approval page"],
    ["Detection miss", "Subtle urgency without a bypass request", "Classifier + officer; 1–2% dev with Patrol alone, 0% with both"],
    ["False alarm", "Honest supplier names a buyer tool", "Clean and warn, not quarantine; officer softens one step; person releases"],
    ["Classifier outage", "API error or timeout", "Second model, then fail closed (suspicious)"],
    ["Restart mid-approval", "Process or instance replaced", "Durable memory, durable A2A tasks, buyer checkpoints"],
  ], { colW: [2.5, 4.4, CW - 6.9], fontSize: 16 });
}

(async () => {
  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  console.log("wrote", OUT);
})();
