// Tiny SVG charts (no library): axis titles, ticks, legend, hover tooltips.
const W = 560, H = 250, M = { l: 54, r: 12, t: 14, b: 58 };
const nice = (a, b) => { const r = b - a || 1, s = 10 ** Math.floor(Math.log10(r / 4)), st = [1, 2, 5, 10].map(x => x * s).find(x => r / x <= 5) || s * 10; return { lo: Math.floor(a / st) * st, hi: Math.ceil(b / st) * st, st }; };
const legend = ser => ser.map((s, i) => `<g transform="translate(${M.l + i * 120},${H - 5})"><rect width="10" height="3" y="-4" fill="${s.color}"/><text x="14">${s.name}</text></g>`).join("");
const axes = (xt, yt, y) => { let o = ""; for (let v = y.lo; v <= y.hi + 1e-9; v += y.st) { const py = M.t + (H - M.t - M.b) * (1 - (v - y.lo) / (y.hi - y.lo)); o += `<line x1="${M.l}" x2="${W - M.r}" y1="${py}" y2="${py}" stroke="#16263a"/><text x="${M.l - 6}" y="${py + 3}" text-anchor="end">${+v.toFixed(2)}</text>`; }
  return o + `<text x="${(W + M.l) / 2}" y="${H - 20}" text-anchor="middle">${xt}</text><text transform="translate(12,${H / 2}) rotate(-90)" text-anchor="middle">${yt}</text>`; };
export function line(title, ser, xt, yt, onX) {
  const n = Math.max(...ser.map(s => s.v.length)), all = ser.flatMap(s => s.v), y = nice(Math.min(...all, 0), Math.max(...all, 0));
  const px = i => M.l + (W - M.l - M.r) * i / Math.max(1, n - 1), py = v => M.t + (H - M.t - M.b) * (1 - (v - y.lo) / (y.hi - y.lo));
  const paths = ser.map(s => `<path d="${s.v.map((v, i) => (i ? "L" : "M") + px(i).toFixed(1) + " " + py(v).toFixed(1)).join("")}" fill="none" stroke="${s.color}" stroke-width="1.4"/>`).join("");
  const id = "c" + Math.random().toString(36).slice(2, 7);
  const html = `<div class="panel" id="${id}"><h3>${title}</h3><svg viewBox="0 0 ${W} ${H}" width="100%">${axes(xt, yt, y)}${paths}<line class="cur" y1="${M.t}" y2="${H - M.b}" stroke="#438CFF" opacity="0"/>${legend(ser)}<rect class="hit" x="${M.l}" y="${M.t}" width="${W - M.l - M.r}" height="${H - M.t - M.b}" fill="transparent"/></svg><div class="mono k rd" style="min-height:16px"></div></div>`;
  return { html, bind(root) { const e = root.querySelector("#" + id), r = e.querySelector(".hit"), c = e.querySelector(".cur"), rd = e.querySelector(".rd");
    r.onmousemove = ev => { const b = r.getBoundingClientRect(), i = Math.round((ev.clientX - b.left) / b.width * (n - 1)); c.setAttribute("x1", px(i)); c.setAttribute("x2", px(i)); c.setAttribute("opacity", 1); rd.textContent = `step ${i}: ` + ser.map(s => `${s.name} ${(s.v[i] ?? 0).toFixed(1)}`).join(" · "); };
    r.onclick = ev => { const b = r.getBoundingClientRect(); onX?.(Math.round((ev.clientX - b.left) / b.width * (n - 1))); }; } };
}
export function bars(title, groups, series, xt, yt) { // groups: [label]; series: [{name,color,v:[..], err?:[..]}]
  const all = series.flatMap(s => s.v.map((v, i) => v + Math.sign(v || 1) * (s.err?.[i] || 0))), y = nice(Math.min(...all, 0), Math.max(...all, 0)), gw = (W - M.l - M.r) / groups.length, bw = Math.min(26, gw / (series.length + 1));
  const py = v => M.t + (H - M.t - M.b) * (1 - (v - y.lo) / (y.hi - y.lo)), z = py(0); let b = "";
  groups.forEach((g, gi) => { series.forEach((s, si) => { const x = M.l + gi * gw + gw / 2 + (si - series.length / 2) * bw, v = s.v[gi];
    b += `<rect x="${x}" y="${Math.min(z, py(v))}" width="${bw - 2}" height="${Math.abs(py(v) - z)}" fill="${s.color}"><title>${s.name} · ${g}: ${(+v).toFixed(1)}${s.err ? " ± " + s.err[gi].toFixed(1) : ""}</title></rect>`;
    if (s.err) b += `<line x1="${x + bw / 2 - 1}" x2="${x + bw / 2 - 1}" y1="${py(v - s.err[gi])}" y2="${py(v + s.err[gi])}" stroke="#E7EDF7"/>`; });
    b += `<text x="${M.l + gi * gw + gw / 2}" y="${H - M.b + 12}" text-anchor="middle">${g.length > 12 ? g.slice(0, 11) + "…" : g}</text>`; });
  return `<div class="panel"><h3>${title}</h3><svg viewBox="0 0 ${W} ${H}" width="100%">${axes(xt, yt, y)}${b}${legend(series)}</svg></div>`;
}
