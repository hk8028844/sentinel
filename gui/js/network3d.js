// Three.js network view. Topology, ownership and effects all come from the loaded episode.
import { AGENTS, ACTION_COLOR, subnetOwners, describe } from "./model.js";
const V3 = (...a) => new THREE.Vector3(...a);

// Labels keep a fixed size on screen (sizeAttenuation off) and are drawn on top, so they stay readable at any zoom.
function label(text, size = 1, color = "#C8D8EE") {
  const c = document.createElement("canvas"), x = c.getContext("2d");
  c.width = 1024; c.height = 64; x.font = "600 38px Inter,Segoe UI,sans-serif"; x.fillStyle = color; x.textAlign = "center"; x.shadowColor = "#000"; x.shadowBlur = 6; x.fillText(text, 512, 46);
  const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: new THREE.CanvasTexture(c), transparent: true, depthWrite: false, depthTest: false, sizeAttenuation: false }));
  s.scale.set(16 * .034 * size, .034 * size, 1); s.renderOrder = 10; return s;
}

export class Network3D {
  constructor(el, tip) {
    this.el = el; this.tip = tip; this.ep = null; this.frame = 0; this.god = true; this.fx = {}; this.visible = true; this.onPick = null;
    this.hosts = {}; this.towers = {}; this.subs = {}; this.world = null; this.sel = {}; this.want = null;
    el.classList.add("stage");
    if (!window.THREE || !this._gl()) { el.innerHTML = `<div class="nogl"><b>3D view unavailable.</b><br>WebGL or the Three.js library (loaded from a CDN, so internet is needed) could not start. All other pages still work with the same data.</div>`; this.dead = true; return; }
    this.R = new THREE.WebGLRenderer({ antialias: true, powerPreference: "low-power" });
    this.R.setPixelRatio(Math.min(devicePixelRatio, 1.5)); el.appendChild(this.R.domElement);
    this.S = new THREE.Scene(); this.S.background = new THREE.Color(0x080605); this.S.fog = new THREE.Fog(0x080605, 140, 300);
    this.C = new THREE.PerspectiveCamera(48, 1, .1, 1000); this.C.position.set(0, 80, 120);
    this.O = new THREE.OrbitControls(this.C, this.R.domElement); this.O.enableDamping = true; this.O.maxPolarAngle = 1.48; this.O.autoRotateSpeed = .35; this.autoFit = true; this.O.addEventListener("start", () => { this.autoFit = false; });
    this.S.add(new THREE.AmbientLight(0xaa8c78, .75)); const L = new THREE.DirectionalLight(0xffffff, .85); L.position.set(30, 90, 40); this.S.add(L);
    const g = new THREE.GridHelper(500, 100, 0x3a2418, 0x1a110c); g.position.y = -.05; this.S.add(g);
    this.ray = new THREE.Raycaster(); this.mouse = new THREE.Vector2(); this.now = () => performance.now() / 1000;
    this._tools(); this._events(); this._loop();
  }
  _gl() { try { const c = document.createElement("canvas"); return !!(c.getContext("webgl") || c.getContext("experimental-webgl")); } catch { return false; } }
  _tools() {
    const t = document.createElement("div"); t.className = "tools";
    t.innerHTML = `<button data-a="reset">Reset</button><button data-a="rot">Auto-rotate</button><button data-a="god" title="Simulator internal state">God view: on</button><button data-a="full">Full screen</button><select data-a="subnet"><option value="">Focus subnet…</option></select>`;
    this.el.appendChild(t); this.toolbar = t;
    this.badge = document.createElement("div"); this.badge.className = "badge"; this.el.appendChild(this.badge); this._badge();
    t.addEventListener("click", e => {
      const a = e.target.dataset.a; if (a === "reset") this.reset(); if (a === "rot") this.O.autoRotate = !this.O.autoRotate;
      if (a === "god") this.setGod(!this.god); if (a === "full") (document.fullscreenElement ? document.exitFullscreen() : this.el.requestFullscreen?.());
    });
    t.querySelector("select").onchange = e => e.target.value && this.focusSubnet(e.target.value);
  }
  _badge() { this.badge.className = "badge" + (this.god ? "" : " def"); this.badge.textContent = this.god ? "SIMULATOR GOD VIEW · INTERNAL STATE (defenders cannot see red/green)" : "DEFENDER PERSPECTIVE · only recorded defender actions"; this.toolbar.querySelector('[data-a=god]').textContent = "God view: " + (this.god ? "on" : "off"); }
  _events() {
    new ResizeObserver(() => this._size()).observe(this.el);
    new IntersectionObserver(es => { this.visible = es[0].isIntersecting; }).observe(this.el);
    this.R.domElement.addEventListener("mousemove", e => this._hover(e));
    this.R.domElement.addEventListener("mouseleave", () => { this.tip.hidden = true; });
    let d = null; this.R.domElement.addEventListener("pointerdown", e => d = [e.clientX, e.clientY]);
    this.R.domElement.addEventListener("pointerup", e => { if (d && Math.hypot(e.clientX - d[0], e.clientY - d[1]) < 4) { const h = this._pick(e); if (h && this.onPick) this.onPick(h); } });
  }
  _size() { if (this.dead) return; const w = this.el.clientWidth || 600, h = this.el.clientHeight || 400; this.R.setSize(w, h, false); this.C.aspect = w / h; this.C.updateProjectionMatrix(); if (this.autoFit && this.rad) this._fit(true); }
  _pick(e) {
    const r = this.R.domElement.getBoundingClientRect(); this.mouse.set((e.clientX - r.left) / r.width * 2 - 1, -(e.clientY - r.top) / r.height * 2 + 1);
    this.ray.setFromCamera(this.mouse, this.C); const hit = this.ray.intersectObjects(Object.values(this.hosts).map(o => o.m))[0]; return hit && hit.object.userData.name;
  }
  _hover(e) {
    const n = this._pick(e); if (!n) { this.tip.hidden = true; return; }
    const f = this.ep.frames[this.frame], o = this.hosts[n], acts = (f.blue || []).filter(b => b.target === n);
    const rows = [`<b>${n}</b>`, `<span class=k>subnet</span> ${o.subnet}`, `<span class=k>step</span> ${this.frame}`];
    if (this.god && this.ep.state_available) rows.push(`<span class=k>red session</span> ${(f.red || []).includes(n) ? "<span style='color:#FF5364'>recorded</span>" : "none"}`, `<span class=k>green session</span> ${(f.green || []).includes(n) ? "<span style='color:#39D98A'>recorded</span>" : "none"}`, `<span class=k>(god view, not visible to defenders)</span>`);
    rows.push(acts.length ? acts.map(b => `${b.agent.replace("_agent_", " ")}: ${describe(b)}`).join("<br>") : `<span class=k>no defender action on it this step</span>`);
    this.tip.innerHTML = rows.join("<br>"); this.tip.hidden = false; this.tip.style.left = Math.min(e.clientX + 14, innerWidth - 340) + "px"; this.tip.style.top = e.clientY + 14 + "px";
  }
  _dispose() {
    if (!this.world) return; this.S.remove(this.world);
    this.world.traverse(o => { o.geometry?.dispose(); const m = o.material; if (m) { m.map?.dispose(); m.dispose(); } });
  }
  load(ep) {
    if (this.dead) return; this._dispose(); this.ep = ep; this.hosts = {}; this.towers = {}; this.subs = {}; this.fx = {};
    const w = this.world = new THREE.Group(); this.S.add(w);
    const { owner, own } = subnetOwners(ep), all = [...new Set(ep.hosts.map(h => h.subnet))].sort(), order = [];
    AGENTS.forEach(a => all.filter(s => owner[s] === a).forEach(s => order.push(s))); all.filter(s => !owner[s]).forEach(s => order.push(s));
    const n = order.length, rad = Math.max(46, n * 7), ang = {};
    const mat = (c, e, m = .5, r = .5) => new THREE.MeshStandardMaterial({ color: c, emissive: e, metalness: m, roughness: r });
    const core = new THREE.Mesh(new THREE.CylinderGeometry(4, 5.2, 6, 8), mat(0x5a2a14, 0x3a1a0a, .6, .3)); core.position.y = 3; w.add(core);
    const cl = label("core router", .8); cl.position.set(0, 8, 0); w.add(cl); this.packets = [];
    order.forEach((s, i) => {
      const a = i / n * Math.PI * 2; ang[s] = a; const p = V3(Math.cos(a) * rad, 0, Math.sin(a) * rad); this.subs[s] = p;
      const plat = new THREE.Mesh(new THREE.CylinderGeometry(11.5, 12, 1, 6), mat(0x1f1712, 0x0e0907, .4, .6)); plat.position.copy(p); w.add(plat);
      const ring = new THREE.Mesh(new THREE.TorusGeometry(12.1, .13, 6, 6), new THREE.MeshBasicMaterial({ color: owner[s] ? 0xc2410c : 0x6a4d1d })); ring.rotation.x = Math.PI / 2; ring.position.set(p.x, .6, p.z); w.add(ring);
      const lb = label(s.replace(/_/g, " ") + (owner[s] ? `  [${owner[s].replace("_agent_", " ")}]` : "  [no defender]"), 1, owner[s] ? "#C8D8EE" : "#FFB84D"); lb.position.set(p.x * 1.3, 3, p.z * 1.3); w.add(lb);
      const line = new THREE.Line(new THREE.BufferGeometry().setFromPoints([V3(0, 1, 0), V3(p.x, 1, p.z)]), new THREE.LineDashedMaterial({ color: 0x8a4a2a, dashSize: 1.5, gapSize: 1 })); line.computeLineDistances(); w.add(line);
      this.packets.push({ from: V3(0, 1.4, 0), to: V3(p.x, 1.4, p.z), t: Math.random(), v: .12 + Math.random() * .1 });
      const hs = ep.hosts.filter(h => h.subnet === s), cols = Math.ceil(Math.sqrt(hs.length));
      hs.forEach((h, j) => {
        const srv = /server/.test(h.name), rt = /router/.test(h.name), hgt = srv ? 4.5 : rt ? 1.6 : 2.6;
        const m = new THREE.Mesh(new THREE.BoxGeometry(srv ? 2.4 : 2, hgt, srv ? 2.4 : 2), mat(srv ? 0xb8aca0 : rt ? 0x8a6f5a : 0x9a8a7c, 0x000000, .5, .4));
        m.position.set(p.x + (j % cols - (cols - 1) / 2) * 3.7, .5 + hgt / 2, p.z + (Math.floor(j / cols) - (cols - 1) / 2) * 3.7); m.userData.name = h.name; w.add(m);
        const red = new THREE.Mesh(new THREE.ConeGeometry(.9, 1.8, 4), new THREE.MeshBasicMaterial({ color: 0xFF5364 })); red.position.set(m.position.x, m.position.y + hgt / 2 + 1.6, m.position.z); red.rotation.x = Math.PI; red.visible = false; w.add(red);
        const grn = new THREE.Mesh(new THREE.SphereGeometry(.45, 10, 10), new THREE.MeshBasicMaterial({ color: 0x39D98A })); grn.position.set(m.position.x + 1.3, m.position.y + hgt / 2 + .5, m.position.z + 1.3); grn.visible = false; w.add(grn); const gy = grn.position.y;
        this.hosts[h.name] = { m, red, grn, gy, subnet: s, hgt };
      });
    });
    const pg = new THREE.BufferGeometry(); pg.setAttribute("position", new THREE.BufferAttribute(new Float32Array(this.packets.length * 3), 3));
    this.pts = new THREE.Points(pg, new THREE.PointsMaterial({ color: 0xFFA070, size: 1.1, transparent: true, opacity: .75 })); w.add(this.pts);
    AGENTS.forEach(a => {
      const ss = order.filter(s => owner[s] === a); if (!ss.length) return;
      const ma = ss.reduce((x, s) => x + ang[s], 0) / ss.length, b = V3(Math.cos(ma) * rad * .62, 0, Math.sin(ma) * rad * .62);
      const tw = new THREE.Mesh(new THREE.CylinderGeometry(1.2, 2.1, 12, 8), mat(0xb8400f, 0x5a1d08, .6, .4)); tw.position.set(b.x, 6, b.z);
      const top = new THREE.Mesh(new THREE.SphereGeometry(1.8, 16, 16), mat(0xF0501A, 0xc23a0a)); top.position.set(b.x, 13, b.z);
      const beam = new THREE.Line(new THREE.BufferGeometry().setFromPoints([top.position.clone(), top.position.clone()]), new THREE.LineBasicMaterial({ color: 0xFF7A45, transparent: true })); beam.visible = false;
      const tag = label(a.replace("_agent_", " ").toUpperCase(), .85, "#FFA070"); tag.position.set(b.x, 17, b.z); w.add(tw, top, beam, tag);
      ss.forEach(s => w.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints([V3(b.x, .3, b.z), V3(this.subs[s].x, .3, this.subs[s].z)]), new THREE.LineBasicMaterial({ color: 0xF0501A, transparent: true, opacity: .3 }))));
      this.towers[a] = { top, beam, tw };
    });
    const sel = this.toolbar.querySelector("select"); sel.innerHTML = `<option value="">Focus subnet…</option>` + order.map(s => `<option>${s}</option>`).join("");
    this.rad = rad; this.reset(true); this.setFrame(0);
  }
  setGod(g) { if (this.dead) return; this.god = g; this._badge(); if (this.ep) this.setFrame(this.frame, true); }
  setFrame(t, quiet) {
    if (this.dead || !this.ep) return; this.frame = t; const f = this.ep.frames[t], red = new Set(this.god ? f.red || [] : []), grn = new Set(this.god ? f.green || [] : []);
    for (const [n, o] of Object.entries(this.hosts)) { o.red.visible = red.has(n); o.grn.visible = grn.has(n); o.m.material.emissive.setHex(red.has(n) ? 0x5a0a12 : 0); }
    for (const [a, tw] of Object.entries(this.towers)) {
      const b = (f.blue || []).find(x => x.agent === a), o = b && b.target && this.hosts[b.target];
      if (o && !b.skipped && !b.replaced && ACTION_COLOR[b.action] !== undefined) {
        tw.beam.geometry.setFromPoints([tw.top.position.clone(), o.m.position.clone().add(V3(0, o.hgt / 2 + 1, 0))]); tw.beam.material.color.setHex(ACTION_COLOR[b.action]);
        this.fx[a] = { t0: this.now(), host: b.target, color: ACTION_COLOR[b.action] }; tw.beam.visible = true;
      } else { tw.beam.visible = false; delete this.fx[a]; }
    }
    this._applySel();
  }
  select(sel) { if (this.dead) return; this.sel = sel || {}; this._applySel(); }
  _applySel() { for (const [a, tw] of Object.entries(this.towers)) tw.top.scale.setScalar(this.sel.agent === a ? 1.5 : 1); }
  _fit(instant) { // back the camera off until every platform edge and tower label is inside the panel
    const e = .7, target = V3(0, 2, 0), cam = this.C.clone(), pts = [];
    for (const p of Object.values(this.subs)) { const r = Math.hypot(p.x, p.z) || 1; for (const k of [-15, 15]) for (const y of [0, 16]) pts.push(V3(p.x * (1 + k / r), y, p.z * (1 + k / r))); }
    let d = this.rad * 2;
    for (let i = 0; i < 12; i++) {
      cam.position.set(0, d * Math.sin(e), d * Math.cos(e)); cam.lookAt(target); cam.updateMatrixWorld(); cam.updateProjectionMatrix();
      const worst = Math.max(...pts.map(q => { const v = q.clone().project(cam); return Math.max(Math.abs(v.x), Math.abs(v.y)); }));
      if (worst > .9) d *= worst / .86; else if (worst < .78) d *= worst / .86; else break;
    }
    this.goto(V3(0, d * Math.sin(e), d * Math.cos(e)), target, instant);
  }
  reset(instant) { if (this.dead) return; this.autoFit = true; this._fit(instant); }
  focusSubnet(s) { if (this.dead) return; this.autoFit = false; const p = this.subs[s]; if (p) this.goto(V3(p.x * 1.15, 32, p.z * 1.15 + 18), p); }
  focusHost(n) { if (this.dead) return; this.autoFit = false; const o = this.hosts[n]; if (o) this.goto(o.m.position.clone().add(V3(10, 12, 14)), o.m.position.clone()); }
  goto(pos, look, instant) { if (this.dead) return; if (instant) { this.C.position.copy(pos); this.O.target.copy(look); this.want = null; } else this.want = { pos, look }; }
  _loop() {
    requestAnimationFrame(() => this._loop()); if (!this.visible || !this.R.domElement.isConnected) return;
    const time = this.now();
    if (!this.ep) { this.O.update(); this.R.render(this.S, this.C); return; }
    if (this.want) { this.C.position.lerp(this.want.pos, .08); this.O.target.lerp(this.want.look, .08); if (this.C.position.distanceTo(this.want.pos) < .3) this.want = null; }
    const fr = this.ep.frames[this.frame], tint = new THREE.Color();
    for (const [a, fx] of Object.entries(this.fx)) {
      const k = Math.max(0, 1 - (time - fx.t0) / 1.6), o = this.hosts[fx.host]; this.towers[a].beam.material.opacity = .25 + .75 * k;
      if (o) { o.m.material.emissive.setHex(this.god && (fr.red || []).includes(fx.host) ? 0x5a0a12 : 0); o.m.material.emissive.lerp(tint.setHex(fx.color).multiplyScalar(.45), k * .6); }
    }
    for (const o of Object.values(this.hosts)) { if (o.red.visible) o.red.rotation.y = time * 3; if (o.grn.visible) o.grn.position.y = o.gy + Math.sin(time * 3 + o.m.position.x) * .12; }
    if (this.pts) { const pa = this.pts.geometry.attributes.position; this.packets.forEach((p, i) => { p.t = (p.t + p.v * .016) % 1; pa.setXYZ(i, p.from.x + (p.to.x - p.from.x) * p.t, p.from.y, p.from.z + (p.to.z - p.from.z) * p.t); }); pa.needsUpdate = true; }
    this.O.autoRotate = this.O.autoRotate; this.O.update(); this.R.render(this.S, this.C);
  }
}
