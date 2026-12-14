import { stage, kpiStrip, NOEP, esc } from "./util.js";
import { subnetOwners, describe } from "../model.js";
export default {
  id: "network", title: "3D Network", icon: '<circle cx="8" cy="8" r="2"/><circle cx="3" cy="3" r="1.4"/><circle cx="13" cy="3" r="1.4"/><circle cx="8" cy="14" r="1.4"/><path d="M8 8 3 3M8 8l5-5M8 8v6"/>',
  render(el, ctx, sub) {
    if (!ctx.ep) { el.innerHTML = NOEP; return; }
    el.innerHTML = `<div id="kp"></div><div class="grid2"><div id="st"></div><div class="col"><div class="panel"><h3>Selection</h3><div id="sel" class="mono"></div></div><div class="panel"><h3>Who guards what</h3><div id="own" class="mono"></div><p class="k">Ownership is derived from recorded defender actions, not assumed.</p></div>
    <div class="panel"><h3>Legend</h3><div class="mono"><span style="color:var(--blue)">▮</span> Defender tower (Blue team) · <span style="color:var(--red)">▼</span> red session · <span style="color:var(--green)">●</span> green session<br>Beams: <span class="c-ANALYSE">Analyse</span> <span class="c-DEPLOY_DECOY">Decoy</span> <span class="c-REMOVE">Remove</span> <span class="c-RESTORE">Restore</span> <span class="c-BLOCK_TRAFFIC">Block/Allow</span><br>Monitor runs automatically in CybORG and is not a policy action.</div></div></div></div>`;
    stage(ctx, el.querySelector("#st"), true);
    const { owner, own } = subnetOwners(ctx.ep);
    el.querySelector("#own").innerHTML = Object.entries(own).sort().map(([a, s]) => `<a style="cursor:pointer" data-a="${a}">${a.replace("_agent_", " ")}</a>: ${[...s].join(", ")}`).join("<br>") + "<br>no defender: " + ([...new Set(ctx.ep.hosts.map(h => h.subnet))].filter(s => !owner[s]).join(", ") || "none");
    el.querySelector("#own").onclick = e => { const a = e.target.dataset.a; if (a) ctx.select({ agent: a }); };
    const upd = () => { el.querySelector("#kp").innerHTML = kpiStrip(ctx); const s = ctx.sel, f = ctx.ep.frames[ctx.t];
      el.querySelector("#sel").innerHTML = (s.host ? `host ${esc(s.host)}<br>` + ((f.blue || []).filter(b => b.target === s.host).map(b => esc(b.agent) + ": " + esc(describe(b))).join("<br>") || "<span class=k>no defender action this step</span>") : "") + (s.agent ? `<br>agent ${esc(s.agent)}` : "") || '<span class="k">Click a host or a tower name.</span>'; };
    upd(); sub("frame", upd); sub("select", upd);
  } };
