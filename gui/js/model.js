// Pure data logic (no DOM): derives everything the pages show from the episode JSON.
// Handles format 1 (no replaced/skipped flags) and format 2 episodes.
export const AGENTS = [0, 1, 2, 3, 4].map(i => "blue_agent_" + i);
export const BUSY = "defender busy";
export const REPLACED = "not usable";
export const ACTION_COLOR = { ANALYSE: 0x32D5F5, DEPLOY_DECOY: 0xFFB84D, REMOVE: 0xFF8A3D, RESTORE: 0xA78BFA, BLOCK_TRAFFIC: 0xFFFFFF, ALLOW_TRAFFIC: 0x9CC4FF };
export const ACTION_LABEL = { ANALYSE: "Analyse", DEPLOY_DECOY: "DeployDecoy", REMOVE: "Remove", RESTORE: "Restore", BLOCK_TRAFFIC: "BlockTraffic", ALLOW_TRAFFIC: "AllowTraffic", SLEEP: "Sleep" };

export function normalise(ep) {
  if (!ep || !Array.isArray(ep.frames) || !Array.isArray(ep.hosts)) throw new Error("not a Sentinel episode file");
  for (const f of ep.frames) for (const b of f.blue || []) {
    if (b.skipped === undefined) b.skipped = (b.reason || "").startsWith(BUSY);
    if (b.replaced === undefined) b.replaced = (b.reason || "").includes(REPLACED);
  }
  ep.steps = ep.steps || ep.frames.length + 1;
  return ep;
}
export const isAction = b => b.action !== "SLEEP" && !b.skipped && !b.replaced;

// audit rows = every recorded decision (5 per step)
export function auditRows(ep) {
  const rows = [];
  for (const f of ep.frames) for (const b of f.blue || []) rows.push({ step: f.t, ...b });
  return rows;
}
export function subnetOwners(ep) {
  const sub = Object.fromEntries(ep.hosts.map(h => [h.name, h.subnet])), own = {};
  for (const f of ep.frames) for (const b of f.blue || []) if (b.target && sub[b.target]) (own[b.agent] ??= new Set()).add(sub[b.target]);
  const owner = {};
  for (const a of AGENTS) for (const s of own[a] || []) owner[s] ??= a;
  return { owner, own };
}
export function counts(ep, upTo = Infinity) {
  const c = { executed: 0, skipped: 0, replaced: 0, byType: {}, byAgent: {} };
  for (const a of AGENTS) c.byAgent[a] = { executed: 0, skipped: 0, replaced: 0, last: null, types: {} };
  for (const f of ep.frames) {
    if (f.t > upTo) break;
    for (const b of f.blue || []) {
      const A = c.byAgent[b.agent]; if (!A) continue;
      if (b.skipped) { c.skipped++; A.skipped++; } else if (b.replaced) { c.replaced++; A.replaced++; }
      else if (b.action !== "SLEEP") { c.executed++; A.executed++; c.byType[b.action] = (c.byType[b.action] || 0) + 1; A.types[b.action] = (A.types[b.action] || 0) + 1; A.last = { step: f.t, ...b }; }
    }
  }
  return c;
}
// ACTIVE: acting now; BUSY: decision skipped now; IDLE: sleeping; COMPLETED: last frame
export function agentState(ep, agent, t) {
  if (t >= ep.frames.length - 1) return "COMPLETED";
  const b = (ep.frames[t].blue || []).find(x => x.agent === agent);
  if (!b) return "IDLE";
  return b.skipped ? "BUSY" : b.action !== "SLEEP" && !b.replaced ? "ACTIVE" : "IDLE";
}
export function kpis(ep, t) {
  const f = ep.frames[t], c = counts(ep, t);
  return { total: f.total, reward: f.reward, step: t, last: ep.frames.length - 1, steps: ep.steps,
    red: ep.state_available ? (f.red || []).length : null, green: ep.state_available ? (f.green || []).length : null,
    executed: c.executed, skipped: c.skipped, replaced: c.replaced };
}
export function activity(ep, t, n = 40) {
  const out = [];
  for (let i = t; i >= 0 && out.length < n; i--) for (const b of ep.frames[i].blue || [])
    if (b.skipped || isAction(b)) out.push({ step: i, ...b });
  return out;
}
export function describe(b) {
  return b.skipped ? "busy: decision skipped (Sleep sent)" : b.replaced ? "action not usable: Sleep sent" : `${ACTION_LABEL[b.action] || b.action}${b.target ? " " + b.target : ""}`;
}
// pair a policy episode with a Sleep episode only when seed AND length match (never silently)
export function pairWithSleep(list, ep) {
  return list.find(e => e.policy === "sleep" && e.seed === ep.seed && e.steps === (ep.steps || e.steps) && e.file) || null;
}
export function markers(ep) {
  const m = [];
  for (const f of ep.frames) for (const b of f.blue || []) if (b.skipped || b.replaced || b.action !== "SLEEP") m.push({ t: f.t, type: b.skipped ? "SKIP" : b.replaced ? "REPLACED" : b.action });
  return m;
}
export function filterAudit(rows, q) {
  const s = (q.text || "").toLowerCase();
  return rows.filter(r => (!q.agent || r.agent === q.agent) && (!q.action || r.action === q.action)
    && r.step >= (q.from ?? 0) && r.step <= (q.to ?? Infinity)
    && (!q.flag || (q.flag === "skipped" ? r.skipped : q.flag === "replaced" ? r.replaced : !r.skipped && !r.replaced))
    && (!s || `${r.agent} ${r.action} ${r.target || ""} ${r.reason}`.toLowerCase().includes(s)));
}
