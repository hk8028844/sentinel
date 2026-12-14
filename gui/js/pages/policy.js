import { api } from "../api.js";
import { esc } from "./util.js";
// Rule list is parsed from text for DISPLAY only; validation is done by the Python ANTLR parser.
function rules(text) {
  const out = []; let desc = "";
  for (const line of text.split("\n")) {
    const c = line.match(/^#\s*\d+\.\s*(.*)/); if (c) { desc = c[1]; continue; }
    const m = line.match(/^\s*rule\s+(\w+)\s*:\s*when\s+(.+?)\s+do\s+(.+?)\s*;/); if (m) { out.push({ name: m[1], cond: m[2], act: m[3], desc }); desc = ""; }
  }
  return out;
}
export default {
  id: "policy", title: "Policy Studio", icon: '<path d="M4 2h8v12H4zM6 5h4M6 8h4M6 11h2"/>',
  async render(el, ctx) {
    el.innerHTML = `<div class="grid2"><div class="col"><div class="panel"><div class="row"><h2>Sentinel policy (.sentinel)</h2><div class="grow"></div><select id="pf"></select><button class="primary" id="val">VALIDATE POLICY</button></div>
      <div class="editor" style="margin-top:8px"><div class="gut" id="gut"></div><textarea id="ed" spellcheck="false"></textarea></div><div id="res"></div>
      <p class="k">Validation runs the real Python PolicyParser (ANTLR lexer/parser, syntax tree builder, semantic checks). Edits here are for checking only; they are not written to disk.</p></div>
      <div class="panel"><h2>Rules in execution order</h2><p class="k">First matching rule wins. The engine does not record which rule fired for a decision, so none is highlighted.</p><div id="rules"></div></div></div>
      <div class="col"><div class="panel"><h2>From file to action</h2><div class="flow">${[["Policy file", "plain text, .sentinel"], ["ANTLR lexer / parser", "grammar Sentinel.g4 → parse tree; syntax errors with line and column"], ["Immutable syntax tree", "frozen Rule / Condition / ActionSpec objects"], ["Policy validator", "action names, arguments, reachability against the action catalog"], ["Policy engine", "tries rules top to bottom with the defender's observation and marks"], ["Defender action", "sent to CybORG through the ActionCatalog"]].map(([a, b], i, r) => `<div class="st"><b>${a}</b><br><span class="k">${b}</span></div>${i < r.length - 1 ? '<div class="ar">↓</div>' : ""}`).join("")}</div></div>
      <div class="panel"><h3>Safety</h3><p>The language can only express conditions over observations and the defender actions (seven in this language). It cannot run operating-system commands or Python code, and policies never touch a real network.</p></div></div></div>`;
    const ed = el.querySelector("#ed"), gut = el.querySelector("#gut"), res = el.querySelector("#res"), pf = el.querySelector("#pf");
    let pols = []; try { pols = await api.policies(); } catch (e) { res.innerHTML = `<div class="issue">backend unreachable: ${esc(e.message)}</div>`; return; }
    pf.innerHTML = pols.map(p => `<option>${esc(p.file)}</option>`).join("");
    const lines = () => { gut.innerHTML = ed.value.split("\n").map((_, i) => `<div data-l="${i + 1}">${i + 1}</div>`).join(""); gut.scrollTop = ed.scrollTop; };
    const list = () => { el.querySelector("#rules").innerHTML = rules(ed.value).map((r, i) => `<div class="rule"><div class="n">${i + 1}</div><div><b>${esc(r.name)}</b> <span class="k">${esc(r.desc)}</span><br><code>when ${esc(r.cond)}</code> → <code>${esc(r.act)}</code></div></div>`).join("") || '<span class="k">no rules found</span>'; };
    const load = () => { ed.value = pols.find(p => p.file === pf.value)?.text.replace(/\r\n/g, "\n") || ""; lines(); list(); res.innerHTML = ""; };
    ed.oninput = () => { lines(); list(); }; ed.onscroll = () => gut.scrollTop = ed.scrollTop; pf.onchange = load;
    el.querySelector("#val").onclick = async () => {
      try {
        const r = await api.validate(ed.value);
        res.innerHTML = r.ok ? `<div class="issue" style="border-color:var(--green)">Valid policy: ${r.rules} rules parsed by the Sentinel parser.</div>` : r.issues.map(i => `<div class="issue ${i.kind === "semantic" ? "sem" : ""}" data-l="${i.line}">${i.kind} error · line ${i.line}, column ${i.column}: ${esc(i.message)}</div>`).join("");
        gut.querySelectorAll("div").forEach(d => d.style.color = r.issues.some(i => i.line === +d.dataset.l) ? "var(--red)" : "");
      } catch (e) { res.innerHTML = `<div class="issue">${esc(e.message)}</div>`; }
    };
    res.onclick = e => { const l = e.target.closest("[data-l]")?.dataset.l; if (l) { ed.focus(); const pos = ed.value.split("\n").slice(0, l - 1).join("\n").length + (l > 1 ? 1 : 0); ed.setSelectionRange(pos, pos); ed.scrollTop = (l - 3) * 18; } };
    load();
  }
};
