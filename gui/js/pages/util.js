import { kpis } from "../model.js";
export const $ = (s, r = document) => r.querySelector(s);
export const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
export const fmt = v => v == null ? "N/A" : Number.isInteger(v) ? String(v) : v.toFixed(1);
export const empty = (title, text, btn) => `<div class="empty"><b>${title}</b>${text}${btn ? `<br><br>${btn}` : ""}</div>`;
export const NOEP = empty("No episode loaded", "Start a simulation, or open a saved episode from the Live Simulation page.", `<button class="primary" onclick="location.hash='simulation'">Open Live Simulation</button>`);
export function kpiStrip(ctx) {
  const k = ctx.ep ? kpis(ctx.ep, ctx.t) : {}, d = [["Team score", k.total], ["Step", k.step], ["Episode steps", k.last == null ? null : k.last + 1], ["Defenders", ctx.ep ? 5 : null],
    ["Red hosts*", k.red], ["Green hosts*", k.green], ["Actions executed", k.executed], ["Skipped", k.skipped], ["Replaced", k.replaced]];
  return `<div class="kpis">${d.map(([n, v]) => `<div class="kpi"><b>${fmt(v)}</b><span>${n}</span></div>`).join("")}</div>`;
}
export function stage(ctx, el, full) { const s = document.createElement("div"); s.className = "slot" + (full ? " full" : ""); el.appendChild(s); ctx.mountStage(s); ctx.net.el.style.height = "100%"; ctx.net._size?.(); return s; }
export const tip = (el, html) => { const t = document.getElementById("tip"); el.onmouseenter = e => { t.innerHTML = html; t.hidden = false; t.style.left = e.clientX + 12 + "px"; t.style.top = e.clientY + 12 + "px"; }; el.onmouseleave = () => t.hidden = true; };
