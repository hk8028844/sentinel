import { api } from "../api.js";
import { line, bars } from "./charts.js";
import { counts, AGENTS, pairWithSleep, ACTION_LABEL } from "../model.js";
import { SEEDS, SLEEP, RULES, STATS } from "./evaluation_data.js";
import { NOEP } from "./util.js";
export default {
  id: "analytics", title: "Analytics & Evaluation", icon: '<path d="M2 13V3M2 13h12M5 10V7M8 10V4M11 10V8"/>',
  async render(el, ctx) {
    const hist = `<div class="panel"><h2>Recorded evaluation: Sleep baseline vs Sentinel rules (10 seeds)</h2><p class="k">Historical results from docs/evaluation_results.md. Rewards are penalties, so <b>higher (closer to 0) is better</b>. Not a guarantee for other scenarios, and not a claim that the rules are optimal.</p>
      <div class="row mono"><span>Sleep mean ${STATS.sleep.mean} (sd ${STATS.sleep.std})</span><span>Rules mean ${STATS.rules.mean} (sd ${STATS.rules.std})</span><span>gain +${STATS.gain}</span><span>rules better on ${STATS.wins} seeds</span></div></div>
      <div class="grid2" style="margin-top:12px">${bars("Mean team score ± std dev (recorded)", ["mean"], [{ name: "Sleep", color: "#60728B", v: [STATS.sleep.mean], err: [STATS.sleep.std] }, { name: "Rules", color: "#438CFF", v: [STATS.rules.mean], err: [STATS.rules.std] }], "policy", "team score")}
      ${bars("Team score per seed (recorded)", SEEDS.map(String), [{ name: "Sleep", color: "#60728B", v: SLEEP }, { name: "Rules", color: "#438CFF", v: RULES }], "seed", "team score")}</div>`;
    if (!ctx.ep) { el.innerHTML = hist + NOEP; return; }
    const ep = ctx.ep, c = counts(ep), cum = ep.frames.map(f => f.total), rew = ep.frames.map(f => f.reward), types = Object.keys(c.byType).sort();
    const charts = [line("Team reward per step", [{ name: ep.policy, color: "#438CFF", v: rew }], "simulation step", "reward (penalty)", t => ctx.setFrame(t)), line("Cumulative team score", [{ name: ep.policy, color: "#32D5F5", v: cum }], "simulation step", "team score", t => ctx.setFrame(t))];
    el.innerHTML = hist + `<h2 style="margin:16px 0 8px">This episode: ${ep.policy}, seed ${ep.seed}, team total ${ep.team_total}</h2><div class="grid2" id="g1">${charts.map(x => x.html).join("")}</div>
      <div class="grid2" style="margin-top:12px">${bars("Actions executed by type", types.map(t => ACTION_LABEL[t]), [{ name: "actions", color: "#32D5F5", v: types.map(t => c.byType[t]) }], "action type", "count")}
      ${bars("Replaced vs skipped decisions per defender", AGENTS.map(a => a.replace("blue_agent_", "agent ")), [{ name: "skipped (busy)", color: "#FFB84D", v: AGENTS.map(a => c.byAgent[a].skipped) }, { name: "replaced", color: "#FF5364", v: AGENTS.map(a => c.byAgent[a].replaced) }], "defender", "decisions")}</div>
      <div class="panel" style="margin-top:12px"><h3>Defender action distribution</h3><table><tr><th>defender</th>${types.map(t => `<th>${ACTION_LABEL[t]}</th>`).join("")}<th>skipped</th><th>replaced</th></tr>${AGENTS.map(a => `<tr><td>${a}</td>${types.map(t => `<td>${c.byAgent[a].types[t] || 0}</td>`).join("")}<td>${c.byAgent[a].skipped}</td><td>${c.byAgent[a].replaced}</td></tr>`).join("")}</table></div><div id="pair" class="panel" style="margin-top:12px"></div>`;
    charts.forEach(x => x.bind(el));
    const pair = el.querySelector("#pair"), mate = ep.policy === "sleep" ? null : pairWithSleep(ctx.list.map(e => ({ ...e, steps: e.steps + 1 })), { ...ep, steps: ep.steps });
    if (ep.policy === "sleep") pair.innerHTML = "<h3>Paired comparison</h3><span class=k>This is the Sleep baseline itself. Open a policy episode to compare.</span>";
    else if (!mate) pair.innerHTML = `<h3>Paired comparison</h3><p class="k">No Sleep episode with seed ${ep.seed} and the same length is saved. Comparing against any other episode would not be a paired experiment.</p><button class="primary" onclick="location.hash='simulation'">Run policy + Sleep baseline on seed ${ep.seed}</button>`;
    else { const s = await api.episode(mate.file), a = s.frames.map(f => f.total), g = line("Cumulative team score: paired on the same seed", [{ name: "sleep", color: "#60728B", v: a }, { name: ep.policy, color: "#438CFF", v: cum }], "simulation step", "team score");
      pair.innerHTML = `<h3>Paired comparison (seed ${ep.seed}, same length, run through the same simulator)</h3><p class="mono">sleep ${s.team_total} · ${ep.policy} ${ep.team_total} · gain ${(ep.team_total - s.team_total).toFixed(0)} (higher is better)</p>${g.html}`; g.bind(pair); }
  } };
