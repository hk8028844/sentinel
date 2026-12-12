// Application shell: router, single source of truth (episode + step), replay dock, status.
import { api } from "./api.js";
import { normalise, markers, ACTION_COLOR } from "./model.js";
import { Network3D } from "./network3d.js";
import * as P from "./pages/pages.js";

const $ = id => document.getElementById(id);
const bus = {};
export const ctx = {
  ep: null, t: 0, list: [], status: null, job: { state: "idle" }, playing: false, speed: 2, net: null, sel: {}, god: true, offline: false,
  on(ev, fn) { (bus[ev] ??= new Set()).add(fn); return () => bus[ev].delete(fn); },
  emit(ev) { (bus[ev] || []).forEach(f => f(ctx)); },
  go(page) { location.hash = page; },
  setFrame(t) { if (!ctx.ep) return; ctx.t = Math.max(0, Math.min(ctx.ep.frames.length - 1, t)); ctx.net?.setFrame(ctx.t); dock(); ctx.emit("frame"); },
  select(sel) { ctx.sel = sel; ctx.net?.select(sel); if (sel.host) ctx.net?.focusHost(sel.host); ctx.emit("select"); },
  setEpisode(ep, name) { ctx.ep = normalise(ep); ctx.name = name; ctx.t = 0; ctx.playing = false; ctx.net?.load(ctx.ep); markDock(); ctx.setFrame(0); topbar(); ctx.emit("episode"); },
  async open(file) { ctx.setEpisode(await api.episode(file), file); },
  mountStage(el) { if (ctx.net && !ctx.net.dead) el.appendChild(ctx.net.el); else if (ctx.net) el.appendChild(ctx.net.el); },
  async refresh() {
    try { const s = await api.status(); ctx.status = s; ctx.job = s.job; ctx.offline = false; } catch { ctx.offline = true; }
    try { ctx.list = await api.episodes(); } catch { ctx.list = []; }
    topbar(); ctx.emit("status");
  },
};

const PAGES = P.pages;
$("nav").innerHTML = PAGES.map(p => `<a data-p="${p.id}" title="${p.title}" aria-label="${p.title}" tabindex="0" role="link"><svg viewBox="0 0 16 16">${p.icon}</svg>${p.title}</a>`).join("");
$("nav").onkeydown = e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); e.target.closest("a")?.click(); } };
$("nav").onclick = e => { const a = e.target.closest("a"); if (a) ctx.go(a.dataset.p); };

let cleanup = [];
function route() {
  const id = location.hash.slice(1) || "command", page = PAGES.find(p => p.id === id) || PAGES[0];
  cleanup.forEach(f => f()); cleanup = [];
  document.querySelectorAll("#nav a").forEach(a => a.classList.toggle("on", a.dataset.p === page.id));
  $("c-page").textContent = page.title; const el = $("page"); el.innerHTML = "";
  const sub = (ev, fn) => cleanup.push(ctx.on(ev, fn)); page.render(el, ctx, sub); topbar();
}
addEventListener("hashchange", route);

export function topbar() {
  const j = ctx.job || {}, st = ctx.offline ? "SERVER OFFLINE" : j.state === "running" || j.state === "starting" ? "SIMULATION RUNNING" : j.state === "error" ? (j.kind === "cyborg_unavailable" ? "SIMULATOR UNAVAILABLE" : "SYSTEM ERROR") : ctx.ep ? "SIMULATION COMPLETED (loaded)" : "SYSTEM READY";
  $("c-status").textContent = st; ctx.statusText = st;
  $("c-policy").textContent = ctx.ep?.policy || "–"; $("c-seed").textContent = ctx.ep?.seed ?? "–";
  const ok = !ctx.offline, cy = ctx.status?.cyborg?.available;
  $("c-conn").className = ok ? (cy ? "ok" : "warn") : "bad"; $("c-conn").querySelector("span").textContent = ok ? (cy ? "backend connected · CybORG available" : "backend connected · CybORG not loaded") : "backend unreachable (saved files only if opened locally)";
  $("sysdot").className = $("c-conn").className; $("sysdot").querySelector("span").textContent = ok ? (cy ? "Simulator ready" : "Replay only") : "Offline";
}

// ---- replay dock ----
let timer = null, last = 0;
function dock() {
  $("dock").hidden = !ctx.ep; if (!ctx.ep) return;
  $("d-slider").value = ctx.t; $("d-step").textContent = `${ctx.t} / ${ctx.ep.frames.length - 1}`;
  $("d-play").textContent = ctx.playing ? "❚❚ Pause" : "▶ Play";
}
function markDock() {
  const s = $("d-slider"), c = $("d-marks"); s.max = ctx.ep.frames.length - 1; c.width = c.clientWidth * 2 || 1200; c.style.width = "100%";
  const g = c.getContext("2d"), n = ctx.ep.frames.length; g.clearRect(0, 0, c.width, 28);
  const col = { SKIP: "#60728B", REPLACED: "#FF5364" }; ACTION_COLOR && Object.entries(ACTION_COLOR).forEach(([k, v]) => col[k] = "#" + v.toString(16).padStart(6, "0"));
  for (const m of markers(ctx.ep)) { if (m.type === "SKIP") continue; g.fillStyle = col[m.type] || "#fff"; g.fillRect(m.t / n * c.width, 0, 2, 28); }
}
function play(on) { ctx.playing = on; last = performance.now(); dock(); }
setInterval(() => { if (!ctx.playing || !ctx.ep) return; const now = performance.now(), per = 1000 / (4 * ctx.speed), n = Math.floor((now - last) / per); if (n >= 1) { last = now; const end = ctx.ep.frames.length - 1; if (ctx.t >= end) play(false); else ctx.setFrame(Math.min(end, ctx.t + n)); } }, 30);
$("d-play").onclick = () => play(!ctx.playing); $("d-prev").onclick = () => { play(false); ctx.setFrame(ctx.t - 1); }; $("d-next").onclick = () => { play(false); ctx.setFrame(ctx.t + 1); };
$("d-restart").onclick = () => { play(false); ctx.setFrame(0); }; $("d-slider").oninput = e => ctx.setFrame(+e.target.value); $("d-speed").onchange = e => ctx.speed = +e.target.value;
$("d-marks").onclick = e => { const r = e.target.getBoundingClientRect(); ctx.setFrame(Math.round((e.clientX - r.left) / r.width * (ctx.ep.frames.length - 1))); };
addEventListener("keydown", e => { if (/INPUT|TEXTAREA|SELECT/.test(e.target.tagName)) return; if (e.key === " ") { e.preventDefault(); play(!ctx.playing); } if (e.key === "ArrowRight") ctx.setFrame(ctx.t + 1); if (e.key === "ArrowLeft") ctx.setFrame(ctx.t - 1); });

// ---- start ----
ctx.net = new Network3D(Object.assign(document.createElement("div"), { className: "stage" }), $("tip"));
ctx.net.onPick = host => ctx.select({ host, agent: ctx.sel.agent });
route();
(async () => {
  await ctx.refresh();
  setInterval(async () => { const busy = ["starting", "running"].includes(ctx.job?.state); try { const j = await api.job(); const was = ctx.job?.state; ctx.job = j; ctx.offline = false; if (was !== j.state || busy) { if (was !== j.state && j.state === "done") await ctx.refresh(); topbar(); ctx.emit("job"); } } catch { if (!ctx.offline) { ctx.offline = true; topbar(); } } }, 1000);
  try { await ctx.open("latest.json"); } catch { /* no saved episode yet: pages show an empty state */ }
  ctx.emit("status");
})();
