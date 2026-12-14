import { $, esc, kpiStrip, stage, NOEP, empty } from "./util.js";
import { activity, describe } from "../model.js";
export default {
  id: "command", title: "Command Centre", icon: '<path d="M2 3h12v8H2zM5 14h6"/>',
  render(el, ctx, sub) {
    const pill = () => { const s = ctx.statusText || "", c = /READY/.test(s) ? "ok" : /RUNNING/.test(s) ? "run" : /COMPLETED/.test(s) ? "ok" : "bad"; return `<span class="pill ${c}">${s}</span>`; };
    el.innerHTML = `<div class="hero"><div><h1>SENTINEL DEFENCE COMMAND</h1><small>Multi-Agent Cyber Defence | CAGE Challenge 4 · rule-based defenders with a custom policy language</small></div><div class="grow"></div><span id="pill"></span><button class="primary" id="init">INITIALISE SIMULATION</button></div><div class="grid2"><div class="col"><div id="kp"></div><div id="st"></div></div><div class="col"><div class="panel"><h3>Recent activity (recorded)</h3><div class="feed" id="feed"></div></div>
    <div class="panel"><h3>Quick actions</h3><div class="row"><button id="q1">Start simulation</button><button id="q2">Open latest episode</button><button id="q3">View network</button><button id="q4">Compare policies</button><button id="q5">Inspect audit trail</button></div></div></div></div>
    <p class="k">* Red/green counts are the simulator's internal state (god view); the defenders never see them. Rewards are penalties: higher (closer to 0) is better.</p>`;
    stage(ctx, el.querySelector("#st"));
    const go = (id, p) => el.querySelector(id).onclick = () => ctx.go(p);
    go("#init", "simulation"); go("#q1", "simulation"); go("#q3", "network"); go("#q4", "analytics"); go("#q5", "audit");
    el.querySelector("#q2").onclick = () => ctx.open("latest.json").catch(() => ctx.go("simulation"));
    const upd = () => { el.querySelector("#pill").innerHTML = pill(); el.querySelector("#kp").innerHTML = ctx.ep ? kpiStrip(ctx) : NOEP;
      const f = el.querySelector("#feed"); f.innerHTML = ctx.ep ? activity(ctx.ep, ctx.t, 30).map(a => `<div data-t="${a.step}" data-a="${a.agent}"><span class="k">${a.step}</span> <span class="c-${a.action}">${esc(a.agent.replace("_agent_", " "))}</span> ${esc(describe(a))}</div>`).join("") || `<span class=k>no actions yet at this step</span>` : empty("Nothing recorded", "Events appear here from real episode data."); };
    el.querySelector("#feed").onclick = e => { const d = e.target.closest("div[data-t]"); if (d) { ctx.setFrame(+d.dataset.t); ctx.select({ agent: d.dataset.a }); } };
    upd(); ["frame", "episode", "status", "job"].forEach(e => sub(e, upd));
  } };
