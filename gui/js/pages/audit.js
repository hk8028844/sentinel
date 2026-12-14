import { auditRows, filterAudit, AGENTS, ACTION_LABEL, describe } from "../model.js";
import { NOEP, esc } from "./util.js";
export default {
  id: "audit", title: "Audit Trail", icon: '<path d="M3 2h10v12H3zM5 5h6M5 8h6M5 11h4"/>',
  render(el, ctx, sub) {
    if (!ctx.ep) { el.innerHTML = NOEP; return; }
    const rows = auditRows(ctx.ep), q = { text: "", agent: "", action: "", flag: "", from: 0, to: ctx.ep.frames.length - 1 }; let sort = 1, page = 0, open = null; const PER = 200;
    el.innerHTML = `<div class="panel"><div class="row"><input id="tx" placeholder="Search agent, action, target, reason" style="flex:1"><select id="ag"><option value="">all defenders</option>${AGENTS.map(a => `<option>${a}</option>`).join("")}</select>
      <select id="ac"><option value="">all actions</option>${Object.keys(ACTION_LABEL).map(a => `<option value="${a}">${ACTION_LABEL[a]}</option>`).join("")}</select><select id="fl"><option value="">all decisions</option><option value="executed">executed only</option><option value="skipped">skipped (busy)</option><option value="replaced">replaced</option></select>
      step <input id="f" type="number" min="0" value="0" style="width:70px"> – <input id="t" type="number" min="0" value="${q.to}" style="width:70px"><button id="so">Sort: step ↑</button></div><p class="k mono" id="cnt"></p>
      <div style="max-height:62vh;overflow:auto"><table><thead><tr><th>step</th><th>defender</th><th>action</th><th>target</th><th>reason</th><th>flags</th></tr></thead><tbody id="tb"></tbody></table></div><div class="row" style="margin-top:8px"><button id="pv">◀</button><button id="nx">▶</button></div></div>`;
    const draw = () => { const f = filterAudit(rows, q).sort((a, b) => sort * (a.step - b.step || a.agent.localeCompare(b.agent))), pages = Math.max(1, Math.ceil(f.length / PER)); page = Math.min(page, pages - 1);
      el.querySelector("#cnt").textContent = `${f.length} of ${rows.length} decisions · page ${page + 1}/${pages} · audit entries come from the real AuditLog (one per defender per step)`;
      el.querySelector("#tb").innerHTML = f.slice(page * PER, page * PER + PER).map((r, i) => { const id = r.step + r.agent; return `<tr class="click ${r.step === ctx.t && r.agent === ctx.sel.agent ? "sel" : ""}" data-t="${r.step}" data-a="${r.agent}" data-h="${esc(r.target || "")}" data-id="${id}"><td>${r.step}</td><td>${r.agent.replace("blue_", "")}</td><td class="c-${r.action}">${ACTION_LABEL[r.action]}</td><td>${esc(r.target || "–")}</td><td>${esc(r.reason)}</td><td>${r.skipped ? "SKIPPED" : r.replaced ? "REPLACED" : ""}</td></tr>${open === id ? `<tr><td colspan="6" class="k">decision: ${esc(describe(r))} · requested action recorded by the AuditLog · reason text is supplied by the runner, not hidden reasoning. Red/green positions at this step: ${ctx.ep.state_available ? (ctx.ep.frames[r.step].red || []).length + " red-held hosts (god view)" : "not recorded"}.</td></tr>` : ""}`; }).join(""); };
    const bind = (id, k, fn = v => v) => el.querySelector(id).oninput = e => { q[k] = fn(e.target.value); page = 0; draw(); };
    bind("#tx", "text"); bind("#ag", "agent"); bind("#ac", "action"); bind("#fl", "flag"); bind("#f", "from", v => +v || 0); bind("#t", "to", v => v === "" ? Infinity : +v);
    el.querySelector("#so").onclick = e => { sort *= -1; e.target.textContent = "Sort: step " + (sort > 0 ? "↑" : "↓"); draw(); };
    el.querySelector("#pv").onclick = () => { page = Math.max(0, page - 1); draw(); }; el.querySelector("#nx").onclick = () => { page++; draw(); };
    el.querySelector("#tb").onclick = e => { const r = e.target.closest("tr[data-t]"); if (!r) return; open = open === r.dataset.id ? null : r.dataset.id; ctx.setFrame(+r.dataset.t); ctx.select({ agent: r.dataset.a, host: r.dataset.h || undefined }); draw(); };
    draw(); sub("frame", draw);
  } };
