// The voice view's sky: soft nebulae painted once, spiral galaxies and black holes drawn once and then slowly
// turned, and dust and sparks that follow what the orb is doing. Plain 2D canvas, 30 frames a second, nothing
// drawn while the window is minimized.
(() => {
  const canvas = document.getElementById("space");
  const stage = document.getElementById("orbstage");
  if (!canvas || !stage) return;
  const ctx = canvas.getContext("2d", { alpha: false });
  const sky = document.createElement("canvas");
  const TAU = Math.PI * 2, FRAME = 1000 / 30;
  // per orb state: speed, brightness, dust pull (<1 = drawn in), sparks (+ out, - in)
  const MOOD = {
    idle: [0.05, 0.45, 1.0, 0], listening: [0.16, 0.9, 0.94, -1], thinking: [0.55, 0.75, 0.8, 0],
    speaking: [0.22, 1.0, 1.06, 1], connecting: [0.3, 0.6, 1, 0], error: [0.03, 0.4, 1, 0], disabled: [0.01, 0.2, 1, 0],
  };
  let w = 0, h = 0, last = 0, speed = 0.05, light = 0.45, pull = 1, level = 0, flow = 0, spin = 0;
  let galaxies = [], holes = [];
  const rnd = (a, b) => a + Math.random() * (b - a);
  const bell = () => (Math.random() + Math.random() + Math.random() - 1.5) / 1.5;
  const dust = Array.from({ length: 260 }, () => ({
    a: rnd(0, TAU), r: rnd(0.75, 1.65), tilt: rnd(-0.04, 0.04), size: rnd(0.5, 1.5), v: rnd(0.6, 1.4),
    color: Math.random() < 0.7 ? "#8b6cf0" : "#c26ad9",
  }));
  const sparks = Array.from({ length: 110 }, () => ({ a: rnd(0, TAU), p: Math.random(), v: rnd(0.6, 1.4), size: rnd(0.6, 1.6) }));

  function glow(c, x, y, r, color) {
    const g = c.createRadialGradient(x, y, 0, x, y, r);
    g.addColorStop(0, color); g.addColorStop(1, "rgba(0,0,0,0)");
    c.fillStyle = g; c.fillRect(x - r, y - r, r * 2, r * 2);
  }
  const sprite = (size) => { const s = document.createElement("canvas"); s.width = s.height = Math.max(2, Math.round(size)); return s; };

  // a spiral galaxy seen from above: glowing core, winding arms of fine dust
  function makeGalaxy(R, core, arm, arms) {
    const s = sprite(R * 2.2), c = s.getContext("2d"), m = s.width / 2;
    c.globalCompositeOperation = "lighter";
    glow(c, m, m, R, `rgba(${arm},.16)`);
    for (let i = 0; i < 3400; i++) {
      const t = Math.pow(Math.random(), 0.75), a = (i % arms) * (TAU / arms) + t * 5.2 + bell() * (0.55 - t * 0.2);
      const r = t * R * 0.95 + bell() * R * 0.05, x = m + Math.cos(a) * r, y = m + Math.sin(a) * r;
      c.globalAlpha = (1 - t) * 0.6 + 0.08;
      c.fillStyle = `rgb(${t < 0.28 ? core : arm})`;
      c.fillRect(x, y, 1.1, 1.1);
      if (i % 28 === 0) { c.globalAlpha = 1; glow(c, x, y, R * rnd(0.06, 0.13), `rgba(${arm},${(0.16 * (1 - t) + 0.04).toFixed(3)})`); }
    }
    c.globalAlpha = 1;
    glow(c, m, m, R * 0.34, `rgba(${core},.85)`);
    glow(c, m, m, R * 0.12, "rgba(255,244,235,.9)");
    return s;
  }

  // the accretion disk of a black hole, seen from above: hot inner edge, fading streaks
  function makeDisk(r) {
    const s = sprite(r * 7), c = s.getContext("2d"), m = s.width / 2;
    c.globalCompositeOperation = "lighter";
    for (let i = 0; i < 520; i++) {
      const t = Math.pow(Math.random(), 1.7), radius = r * (1.25 + t * 2.1), a = rnd(0, TAU);
      c.strokeStyle = t < 0.14 ? "rgb(255,232,214)" : t < 0.4 ? "rgb(255,158,94)" : t < 0.7 ? "rgb(214,90,190)" : "rgb(110,70,230)";
      c.globalAlpha = (1 - t) * 0.5 + 0.05; c.lineWidth = rnd(0.6, r * 0.09);
      c.beginPath(); c.arc(m, m, radius, a, a + rnd(0.3, 1.7)); c.stroke();
    }
    return s;
  }

  // draw half of the tilted disk (back half goes behind the hole, front half over it)
  function disk(hole, front) {
    const { x, y, r, tilt, art, turn } = hole, m = art.width / 2;
    ctx.save();
    ctx.translate(x, y); ctx.rotate(tilt);
    ctx.beginPath(); ctx.rect(-m, front ? 0 : -m, m * 2, m); ctx.clip();
    ctx.scale(1, 0.26); ctx.rotate(turn);
    ctx.drawImage(art, -m, -m);
    ctx.restore();
  }
  function blackHole(hole) {
    const { x, y, r, tilt } = hole;
    ctx.globalCompositeOperation = "lighter"; ctx.globalAlpha = 1;
    glow(ctx, x, y, r * 3, "rgba(190,90,170,.22)");
    disk(hole, false);
    ctx.save(); ctx.translate(x, y); ctx.rotate(tilt);       // light bent over and under the hole
    for (const [from, to, width, alpha] of [[Math.PI, TAU, 0.34, 0.55], [Math.PI, TAU, 0.1, 0.8], [0, Math.PI, 0.1, 0.35]]) {
      ctx.strokeStyle = `rgba(255,168,112,${alpha})`; ctx.lineWidth = r * width;
      ctx.beginPath(); ctx.arc(0, 0, r * 1.22, from, to); ctx.stroke();
    }
    ctx.restore();
    ctx.globalCompositeOperation = "source-over";
    ctx.fillStyle = "#000"; ctx.beginPath(); ctx.arc(x, y, r, 0, TAU); ctx.fill();
    ctx.strokeStyle = "rgba(255,226,200,.85)"; ctx.lineWidth = Math.max(1, r * 0.035);
    ctx.beginPath(); ctx.arc(x, y, r * 1.02, 0, TAU); ctx.stroke();
    ctx.globalCompositeOperation = "lighter";
    disk(hole, true);
  }

  function paintSky() {
    w = canvas.width = canvas.clientWidth || 1;
    h = canvas.height = canvas.clientHeight || 1;
    sky.width = w; sky.height = h;
    const c = sky.getContext("2d"), big = Math.max(w, h), small = Math.min(w, h);
    c.fillStyle = "#030308"; c.fillRect(0, 0, w, h);
    glow(c, w * 0.16, h * 0.22, big * 0.38, "rgba(99,28,239,.18)");
    glow(c, w * 0.86, h * 0.78, big * 0.42, "rgba(69,4,87,.45)");
    glow(c, w * 0.80, h * 0.12, big * 0.26, "rgba(30,64,175,.14)");
    const clouds = ["99,28,239", "168,85,247", "157,23,120", "37,99,235"];
    for (let i = 0; i < 60; i++) {                            // faint gas drifting across
      const t = rnd(-0.1, 1.1), off = bell() * small * 0.3;
      glow(c, t * w + off * 0.35, h * (0.92 - 0.84 * t) + off, rnd(0.06, 0.18) * small, `rgba(${clouds[i % 4]},${rnd(0.025, 0.07).toFixed(3)})`);
    }
    galaxies = [
      { x: w * 0.15, y: h * 0.26, art: makeGalaxy(small * 0.17, "255,214,190", "150,120,255", 2), tilt: -0.45, flat: 0.5, turn: 0, rate: 0.045 },
      { x: w * 0.84, y: h * 0.76, art: makeGalaxy(small * 0.22, "250,200,235", "190,90,220", 3), tilt: 0.4, flat: 0.42, turn: 2, rate: -0.03 },
      { x: w * 0.64, y: h * 0.07, art: makeGalaxy(small * 0.07, "230,225,255", "90,150,240", 2), tilt: 0.9, flat: 0.55, turn: 4, rate: 0.07 },
    ];
    holes = [
      { x: w * 0.85, y: h * 0.23, r: small * 0.052, tilt: -0.28, turn: 0, rate: 0.7 },
      { x: w * 0.13, y: h * 0.74, r: small * 0.028, tilt: 0.38, turn: 1, rate: 1.0 },
    ].map((o) => ({ ...o, art: makeDisk(o.r) }));
  }

  function draw(now) {
    requestAnimationFrame(draw);
    if (now - last < FRAME - 1 || !canvas.clientWidth) return;
    const dt = Math.min(0.1, (now - last) / 1000); last = now;
    if (canvas.clientWidth !== w || canvas.clientHeight !== h) paintSky();
    const orb = stage.firstElementChild;
    const mood = MOOD[(orb && orb.dataset.state) || "idle"] || MOOD.idle;
    const k = Math.min(1, dt * 3);                           // ease between moods
    speed += (mood[0] - speed) * k; light += (mood[1] - light) * k; pull += (mood[2] - pull) * k;
    flow += (mood[3] - flow) * k;
    level += (((orb && parseFloat(orb.style.getPropertyValue("--orb-level"))) || 0) - level) * Math.min(1, dt * 10);
    spin = 1 + speed * 3;                                    // everything turns faster while he is busy

    const cx = w / 2, cy = h * 0.46, R = (stage.dataset.size ? +stage.dataset.size : Math.min(w, h) * 0.7) * 0.34;
    ctx.globalCompositeOperation = "source-over"; ctx.globalAlpha = 1;
    ctx.drawImage(sky, 0, 0);
    ctx.globalCompositeOperation = "lighter";
    for (const g of galaxies) {
      g.turn += dt * g.rate * spin;
      ctx.save(); ctx.translate(g.x, g.y); ctx.rotate(g.tilt); ctx.scale(1, g.flat); ctx.rotate(g.turn);
      ctx.drawImage(g.art, -g.art.width / 2, -g.art.height / 2);
      ctx.restore();
    }
    for (const hole of holes) { hole.turn += dt * hole.rate * spin; blackHole(hole); }
    ctx.globalAlpha = 1;
    glow(ctx, cx, cy, R * (2.0 + level * 0.7), `rgba(99,28,239,${0.20 + light * 0.10 + level * 0.18})`);

    const strength = Math.min(1, Math.abs(flow));            // sparks: out while he talks, in while he listens
    if (strength > 0.02) {
      ctx.fillStyle = "#a78bfa";
      for (const p of sparks) {
        p.p = (p.p + dt * p.v * (0.22 + level * 0.4) * Math.sign(flow) + 1) % 1;
        const r = R * (1.05 + p.p * 1.3);
        ctx.globalAlpha = Math.sin(p.p * Math.PI) * strength * (0.3 + level * 0.5);
        ctx.beginPath(); ctx.arc(cx + Math.cos(p.a) * r, cy + Math.sin(p.a) * r, p.size, 0, TAU); ctx.fill();
      }
    }
    for (const d of dust) {                                  // dust on a tilted ring around the orb
      d.a = (d.a + dt * speed * d.v) % TAU;
      const r = R * d.r * pull * (1 + level * 0.12);
      const x = cx + Math.cos(d.a) * r * 1.35;
      const y = cy + Math.sin(d.a) * r * 0.38 + Math.cos(d.a) * r * 0.22 + d.tilt * R * 4;
      const behind = Math.sin(d.a) < 0;
      if (behind && Math.hypot(x - cx, y - cy) < R) continue;  // hidden behind the orb
      ctx.globalAlpha = Math.min(1, light * (behind ? 0.3 : 0.7) * (0.7 + level));
      ctx.fillStyle = d.color;
      ctx.beginPath(); ctx.arc(x, y, d.size, 0, TAU); ctx.fill();
    }
  }
  paintSky();
  requestAnimationFrame(draw);
})();
