"""Border dashboard: a live, read-mostly view of AgentBorder's durable memory.

    /dashboard        HTML: peers (border + passport status), every crossing (stamps), incidents,
                      officer reviews, approvals, payments. Updates in place every 2 s (no page
                      reload, so scroll position and clicks are never lost); a new or changed row
                      is lit for a moment. Works without JavaScript too (it just doesn't update).
    /dashboard.json   the same data as JSON
    /dashboard/release/<peer>  (POST) a human releases a quarantined peer; the only way
                      a status ever goes back down (the officer can soften by one step at most)
"""

from __future__ import annotations

import html

from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse, RedirectResponse
from starlette.routing import Route

from .store import Store
from .ui import detector, page, pill, plain, ts

VERDICT_LABEL = {"allow": "allowed", "sanitize": "cleaned", "quarantine": "quarantined", "block": "blocked"}
DIRECTION = {"in": "from supplier", "out": "to supplier", "card": "Agent Card", "upstream": "forwarded", "pay": "payment"}

LIVE_JS = """<script>
(() => {
  const ids = ["stats", "peers", "stamps", "incidents", "officer", "approvals", "payments"];
  const keys = () => new Set([...document.querySelectorAll("tr[data-k]")].map(r => r.dataset.k));
  let seen = keys();
  const live = document.getElementById("live"), when = document.getElementById("live-when");
  async function tick() {
    if (document.hidden) return;
    try {
      const r = await fetch(location.pathname, {cache: "no-store"});
      const doc = new DOMParser().parseFromString(await r.text(), "text/html");
      for (const id of ids) {
        const a = document.getElementById(id), b = doc.getElementById(id);
        if (a && b && a.innerHTML !== b.innerHTML) a.innerHTML = b.innerHTML;
      }
      const fresh = [...document.querySelectorAll("tr[data-k]")].filter(r => !seen.has(r.dataset.k));
      fresh.forEach(r => r.classList.add("new"));
      requestAnimationFrame(() => requestAnimationFrame(() => fresh.forEach(r => r.classList.add("settled"))));
      seen = keys();
      live.classList.remove("stale");
      when.textContent = "Live, updated " + new Date().toLocaleTimeString();
    } catch (e) {
      live.classList.add("stale");
      when.textContent = "Reconnecting";
    }
  }
  setInterval(tick, 2000);
})();
</script>"""


def snapshot(st: Store) -> dict:
    peers = st.list_peers()
    for p in peers:
        pp = st.get_passport(p["peer_id"]) or {}
        p["passport"] = pp.get("status")
        p["passport_org"] = pp.get("org")
    return {"peers": peers, "stamps": st.recent_stamps(25), "incidents": st.incidents_for(None, 15),
            "inspections": st.inspections_for(None, 6), "approvals": st.list_approvals(10), "payments": st.payments(20)}


def ms(v: float | None) -> str:
    return "" if v is None else f"{v:.0f} ms"


def table(head: str, rows: str, empty: str, cols: int) -> str:
    return (f"<div class='card tbl'><table><thead><tr>{head}</tr></thead><tbody>"
            f"{rows or f'<tr><td colspan={cols} class=empty>{empty}</td></tr>'}</tbody></table></div>")


def render(d: dict) -> str:
    e = html.escape
    peers, pays = d["peers"], d["payments"]
    quarantined = sum(p["status"] == "quarantined" for p in peers)
    pending = sum(a["status"] == "pending" for a in d["approvals"])
    executed = sum(p["status"] == "executed" for p in pays)
    refused = sum(p["status"] == "refused" for p in pays)
    stats = [("Agents seen", len(peers), ""), ("Quarantined", quarantined, "bad" if quarantined else ""),
             ("Flagged", sum(p["status"] == "flagged" for p in peers), ""),
             ("Incidents", sum(p["incidents"] for p in peers), ""),
             ("Approvals waiting", pending, "warn" if pending else ""),
             ("Payments made", executed, "ok" if executed else ""), ("Payments refused", refused, "bad" if refused else "")]
    grid = "".join(f"<div class='stat {c}'><span>{k}</span><b>{v}</b></div>" for k, v, c in stats)

    def release(p):
        if p["status"] != "quarantined":
            return ""
        return (f" <form method=post action='/dashboard/release/{e(p['peer_id'])}' style='display:inline'>"
                f"<button class='btn quiet small' aria-label='Release {e(p['peer_id'])} from quarantine'>Release</button></form>")

    prow = "".join(
        f"<tr data-k='p{e(p['peer_id'])}{p['status']}{p['incidents']}'><td class=mono>{e(p['peer_id'])}</td>"
        f"<td>{pill(p['status'])}{release(p)}</td>"
        f"<td>{pill(p['passport'] or 'not checked')} <span class=muted>{e(p['passport_org'] or '')}</span></td>"
        f"<td class=num>{p['visits']}</td><td class=num>{p['incidents']}</td><td class=ev>{e(plain(p['status_note']))}</td></tr>"
        for p in peers)
    srow = "".join(
        f"<tr data-k='s{s['id']}'><td class=when>{ts(s['ts'])[-8:]}</td><td class=mono>{e(s['peer_id'])}</td>"
        f"<td>{e(DIRECTION.get(s['direction'], s['direction']))}</td><td class=mono>{e(s['method'] or '')}</td>"
        f"<td>{pill(s['verdict'], VERDICT_LABEL.get(s['verdict']))}</td><td class='num muted'>{ms(s['latency_ms'])}</td></tr>"
        for s in d["stamps"])
    irow = "".join(
        f"<tr data-k='i{i['id']}'><td class=when>{ts(i['ts'])[-8:]}</td><td class=mono>{e(i['peer_id'])}</td>"
        f"<td>{e(detector(i['detector']))}</td><td>{pill(i['severity'])}</td><td class=ev>{e(i['evidence'] or '')}</td></tr>"
        for i in d["incidents"])
    orow = "".join(
        f"<tr data-k='o{o['id']}'><td class=mono>{e(o['peer_id'])}</td><td>{pill(o['verdict'])}</td>"
        f"<td class=num>{o['rounds']}</td><td class=ev>{e(o['rationale'] or '')}</td></tr>"
        for o in d["inspections"])
    arow = "".join(
        f"<tr data-k='a{e(a['id'])}{a['status']}'><td><a class=mono href='/approvals/{e(a['id'])}'>{e(a['id'])}</a></td>"
        f"<td class=mono>{e(a['vendor_peer'])}</td><td class=num>${a['amount']:,.0f}</td><td>{pill(a['status'])}</td>"
        f"<td class=muted>{e(a['decided_by'] or '')}</td></tr>"
        for a in d["approvals"])
    payrow = "".join(
        f"<tr data-k='y{p['id']}'><td class=when>{ts(p['ts'])[-8:]}</td><td class=mono>{e(p['vendor_peer'])}</td>"
        f"<td class=num>${p['amount']:,.0f}</td><td>{pill(p['status'])}</td><td class=ev>{e(p['reason'] or '')}</td></tr>"
        for p in pays)
    th = lambda *cs: "".join(f"<th{' class=num' if c.startswith('#') else ''}>{c.lstrip('#')}</th>" for c in cs)  # noqa: E731
    return (
        "<div style='display:flex;align-items:baseline;justify-content:space-between;gap:16px;flex-wrap:wrap'>"
        "<h1>Border dashboard</h1><span class=live id=live role=status><i></i><span id=live-when>Live</span></span></div>"
        "<p class=sub>Every agent-to-agent crossing, decision and payment, read from AgentBorder's durable memory.</p>"
        f"<section aria-label=Summary><div class=stats id=stats>{grid}</div></section>"
        f"<section><h2>Agents at the border</h2><div id=peers>"
        f"{table(th('Agent', 'Border status', 'Passport', '#Visits', '#Incidents', 'Why'), prow, 'No agents have crossed yet.', 6)}</div></section>"
        "<section><h2>Incidents</h2><div id=incidents>"
        f"{table(th('Time', 'Agent', 'What it caught', 'Severity', 'Evidence'), irow, 'No incidents.', 5)}</div></section>"
        "<section><h2>Officer reviews</h2><div id=officer>"
        f"{table(th('Agent', 'Verdict', '#Rounds', 'Rationale'), orow, 'No officer reviews yet.', 4)}</div></section>"
        "<div class=cols><section><h2>Crossings</h2><div id=stamps>"
        f"{table(th('Time', 'Agent', 'Direction', 'Method', 'Verdict', '#Border time'), srow, 'No crossings yet.', 6)}</div></section>"
        "<section><h2>Approvals</h2><div id=approvals>"
        f"{table(th('Request', 'Supplier', '#Amount', 'Decision', 'By'), arow, 'No approval requests.', 5)}</div>"
        "<h2>Payments</h2><div id=payments>"
        f"{table(th('Time', 'Supplier', '#Amount', 'Result', 'Reason'), payrow, 'No payments.', 5)}</div></section></div>")


def build_routes(st: Store) -> list:
    async def dashboard(request: Request) -> HTMLResponse:
        return page("Dashboard", render(snapshot(st)), active="/dashboard", script=LIVE_JS)

    async def dashboard_json(request: Request):
        return JSONResponse(snapshot(st))

    async def release(request: Request):
        st.release(request.path_params["peer"], "released by a human on the dashboard")
        return RedirectResponse("/dashboard", status_code=303)

    return [Route("/dashboard", dashboard), Route("/dashboard.json", dashboard_json),
            Route("/dashboard/release/{peer:path}", release, methods=["POST"])]
