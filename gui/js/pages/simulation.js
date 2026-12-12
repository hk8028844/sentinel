import { api } from "../api.js";
import { esc, empty } from "./util.js";
export default {
  id: "simulation", title: "Live Simulation", icon: '<path d="M4 2v12l9-6z"/>',
  async render(el, ctx, sub) {
    el.innerHTML = `<div class="grid2"><div class="panel"><h2>Configure and run an episode</h2><p class="k">Runs the real EpisodeRunner with the chosen policy. A full 500-step episode takes about 15–60 s; the first run also loads CybORG.</p>
      <div id="cy"></div><label class="f">Policy (from the policies folder)</label><select id="pol"></select>
      <div class="row"><div style="flex:1"><label class="f">Seed (≥ 0)</label><input id="seed" type="number" value="1234" min="0"></div><div style="flex:1"><label class="f">Episode length (≥ 3)</label><input id="steps" type="number" value="500" min="3"></div><div style="flex:1"><label class="f">Workers (1–4)</label><input id="wk" type="number" value="1" min="1" max="4"></div></div>
      <label class="f"><input type="checkbox" id="base" checked style="width:auto"> Also run the Sleep baseline on the same seed (paired comparison)</label>
      <p><button class="primary" id="go">Start simulation</button> <span class="k" id="msg"></span></p>
      <p class="k">There is no cancel button: a running CybORG episode cannot be stopped safely, so the run always finishes.</p><div id="prog"></div></div>
      <div class="panel"><h2>Saved episodes</h2><p class="k">Open a saved file; no simulator is needed.</p><div id="saved"></div></div></div>`;
    const pol = el.querySelector("#pol"), msg = el.querySelector("#msg");
    try { const ps = await api.policies(); pol.innerHTML = ps.map(p => `<option ${p.file === "defender_rules.sentinel" ? "selected" : ""}>${esc(p.file)}</option>`).join(""); } catch (e) { pol.innerHTML = ""; msg.textContent = "backend unreachable: " + e.message; }
    const draw = () => {
      const cy = ctx.status?.cyborg;
      el.querySelector("#cy").innerHTML = cy && !cy.available ? `<div class="err"><b>Simulator environment not loaded</b><br>CybORG is missing or not reachable from this Python. Start the GUI with the CybORG interpreter:<br><code class="mono">cage-challenge-4\\venv\\Scripts\\python.exe scripts\\serve_gui.py</code><br>Saved episodes can still be opened.</div>` : "";
      el.querySelector("#go").disabled = !!cy && !cy.available || ["starting", "running"].includes(ctx.job?.state);
      const j = ctx.job || {}, p = el.querySelector("#prog");
      if (j.state === "idle" || !j.state) p.innerHTML = "";
      else { const pct = j.total_steps ? Math.round(100 * j.step / j.total_steps) : 0;
        p.innerHTML = j.state === "error" ? `<div class="err"><b>${j.kind === "cyborg_unavailable" ? "Simulator unavailable" : "Run failed"}</b><br><span class="mono">${esc(j.error)}</span></div>`
          : `<h3>${j.state === "done" ? "Completed" : esc(j.phase)}</h3><div class="bar"><i style="width:${j.state === "done" ? 100 : pct}%"></i></div>
          <p class="mono">step ${j.step} / ${j.total_steps} (${j.state === "done" ? 100 : pct}%)${j.state === "done" ? "" : ` · ${esc(j.phase_name)} running score ${(+j.team_total).toFixed(0)} · last reward ${(+j.last_reward).toFixed(0)}`}<br>${Object.entries(j.scores || {}).map(([k, v]) => `final team score <b>${esc(k)}</b>: ${v}`).join(" · ")}<br>policy ${esc(j.policy)} · seed ${j.seed} · workers ${j.workers}</p>${j.state === "starting" || (j.state === "running" && !j.step) ? '<p class="k">Loading the simulator (the first CybORG import can take a minute)…</p>' : ""}`; }
      const s = el.querySelector("#saved"); s.innerHTML = ctx.list.length ? `<table><tr><th>file</th><th>policy</th><th>seed</th><th>steps</th><th>team total</th></tr>${ctx.list.map(e => `<tr class="click ${e.file === ctx.name ? "sel" : ""}" data-f="${esc(e.file)}"><td>${esc(e.file)}</td><td>${esc(e.policy)}</td><td>${e.seed}</td><td>${e.steps}</td><td>${e.team_total}</td></tr>`).join("")}</table>` : empty("No saved episodes", "Run a simulation to create one.");
    };
    el.querySelector("#saved").onclick = async e => { const r = e.target.closest("tr[data-f]"); if (r) { await ctx.open(r.dataset.f); ctx.go("network"); } };
    el.querySelector("#go").onclick = async () => { msg.textContent = ""; try { ctx.job = await api.start({ policy: pol.value, seed: +el.querySelector("#seed").value, steps: +el.querySelector("#steps").value, workers: +el.querySelector("#wk").value, baseline: el.querySelector("#base").checked }); ctx.emit("job"); } catch (e) { msg.textContent = e.message; msg.style.color = "var(--red)"; } };
    let opened = ctx.job?.files?.join();
    sub("job", async () => { draw(); if (ctx.job.state === "done" && ctx.job.files.join() !== opened) { opened = ctx.job.files.join(); await ctx.refresh(); await ctx.open(ctx.job.files[0]); draw(); } });
    sub("status", draw); sub("episode", draw); draw();
  } };
