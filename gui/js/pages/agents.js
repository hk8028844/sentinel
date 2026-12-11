import { AGENTS, counts, agentState, describe, auditRows, ACTION_LABEL } from "../model.js";
import { NOEP, esc, fmt } from "./util.js";
const COL = { ANALYSE: "#32D5F5", DEPLOY_DECOY: "#FFB84D", REMOVE: "#FF8A3D", RESTORE: "#A78BFA", BLOCK_TRAFFIC: "#fff", ALLOW_TRAFFIC: "#9CC4FF", SLEEP: "#1a2a40" };
export default {
  id: "agents", title: "Defender Agents", icon: '<path d="M8 2 3 4v4c0 3 2 5 5 6 3-1 5-3 5-6V4z"/>',
  render(el, ctx, sub) {
    if (!ctx.ep) { el.innerHTML = NOEP; return; }
    el.innerHTML = `<div class="row" id="cards"></div><div class="panel" style="margin-top:12px"><h3>Concurrent decisions: five parallel tracks around the selected step (±20)</h3><div id="tracks"></div>
      <p class="k">Colour = action sent; dark = Sleep; grey hatch = skipped (busy); red = replaced. This shows that all five decisions are made for every step; Python threads are not claimed to be faster (measured: no speed-up).</p></div><div class="panel" style="margin-top:12px" id="insp"></div>`;
    const rows = auditRows(ctx.ep), draw = () => {
      const c = counts(ctx.ep, ctx.t); el.querySelector("#cards").innerHTML = AGENTS.map(a => { const A = c.byAgent[a], st = agentState(ctx.ep, a, ctx.t), subs = [...new Set(rows.filter(r => r.agent === a && r.target).map(r => r.target.split("_subnet")[0]))];
        return `<div class="panel agent ${ctx.sel.agent === a ? "sel" : ""}" data-a="${a}" style="flex:1;min-width:200px"><h3>${a.replace("_agent_", " ").toUpperCase()} <span class="pill ${st === "ACTIVE" ? "run" : st === "BUSY" ? "warn" : st === "COMPLETED" ? "ok" : ""}">${st}</span></h3><div class="mono k">${esc(subs.join(", ") || "no actions recorded")}</div>
        <p class="mono">last: ${A.last ? `<span class="c-${A.last.action}">${ACTION_LABEL[A.last.action]}</span> @${A.last.step}` : "–"}<br>executed ${A.executed} · skipped ${A.skipped} · replaced ${A.replaced}</p></div>`; }).join("");
      const lo = Math.max(0, ctx.t - 20), hi = Math.min(ctx.ep.frames.length - 1, ctx.t + 20), cw = 14;
      let svg = `<svg width="${(hi - lo + 1) * cw + 80}" height="${AGENTS.length * 20 + 16}"><defs><pattern id="h" width="4" height="4" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="4" height="4" fill="#223552"/><line y2="4" stroke="#60728B"/></pattern></defs>`;
      AGENTS.forEach((a, i) => { svg += `<text x="0" y="${i * 20 + 13}">${a.replace("blue_agent_", "agent ")}</text>`; for (let t = lo; t <= hi; t++) { const b = (ctx.ep.frames[t].blue || []).find(x => x.agent === a); if (!b) continue;
        svg += `<rect data-t="${t}" data-a="${a}" x="${70 + (t - lo) * cw}" y="${i * 20}" width="${cw - 2}" height="16" fill="${b.skipped ? "url(#h)" : b.replaced ? "#FF5364" : COL[b.action]}"><title>step ${t} · ${esc(describe(b))}</title></rect>`; } });
      svg += `<rect x="${70 + (ctx.t - lo) * cw - 1}" y="-2" width="${cw}" height="${AGENTS.length * 20 + 2}" fill="none" stroke="#438CFF"/></svg>`; el.querySelector("#tracks").innerHTML = `<div style="overflow:auto">${svg}</div>`;
      inspect();
    };
    const inspect = () => { const a = ctx.sel.agent, p = el.querySelector("#insp"); if (!a) { p.innerHTML = '<span class="k">Select an agent to inspect its recorded decisions.</span>'; return; }
      const mine = rows.filter(r => r.agent === a && (r.action !== "SLEEP" || r.skipped || r.replaced)), c = counts(ctx.ep).byAgent[a];
      p.innerHTML = `<h3>${a} · whole episode</h3><p class="mono">executed ${c.executed} · skipped ${c.skipped} · replaced ${c.replaced} · ${Object.entries(c.types).map(([k, v]) => `${ACTION_LABEL[k]} ${v}`).join(", ")}</p>
        <div style="max-height:260px;overflow:auto"><table><tr><th>step</th><th>decision</th><th>reason</th></tr>${mine.slice(0, 400).map(r => `<tr class="click" data-t="${r.step}"><td>${r.step}</td><td class="c-${r.action}">${esc(describe(r))}</td><td>${esc(r.reason)}</td></tr>`).join("")}</table></div>${mine.length > 400 ? `<p class=k>first 400 of ${mine.length} shown; see Audit Trail for all</p>` : ""}`; };
    el.onclick = e => { const a = e.target.closest("[data-a]"), t = e.target.closest("[data-t]"); if (t) ctx.setFrame(+t.dataset.t); if (a) ctx.select({ agent: a.dataset.a }); };
    draw(); sub("frame", draw); sub("select", draw);
  } };
