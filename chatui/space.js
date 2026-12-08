// The voice view's sky: galaxy, nebulae, stars and two far planets drawn once; then dust, a small moon,
// twinkling and shooting stars, and a stream of sparks that follows what the orb is doing. Plain 2D canvas, 30 frames a second, nothing drawn while the window is minimized.
(() => {
  const canvas = document.getElementById("space");
  const stage = document.getElementById("orbstage");
  if (!canvas || !stage) return;
  const ctx = canvas.getContext("2d", { alpha: false });
  const sky = document.createElement("canvas");
  const TAU = Math.PI * 2, DUST = 340, FRAME = 1000 / 30;
  // per orb state: orbit speed, dust brightness, ring pull (<1 = drawn in), sparks (+ out, - in)
  const MOOD = {
    idle: [0.05, 0.45, 1.0, 0], listening: [0.16, 0.9, 0.94, -1], thinking: [0.55, 0.75, 0.8, 0],
    speaking: [0.22, 1.0, 1.06, 1], connecting: [0.3, 0.6, 1, 0], error: [0.03, 0.4, 1, 0], disabled: [0.01, 0.2, 1, 0],
  };
  let w = 0, h = 0, last = 0, speed = 0.05, light = 0.45, pull = 1, level = 0, flow = 0, moonA = 2.4, time = 0;
  let twinkle = [], shooting = null, nextShot = 3;
  const rnd = (a, b) => a + Math.random() * (b - a);
  const dust = Array.from({ length: DUST }, () => ({
    a: rnd(0, TAU), r: rnd(0.72, 1.7), tilt: rnd(-0.045, 0.045), size: rnd(0.6, 2.2), v: rnd(0.6, 1.4),
    color: Math.random() < 0.7 ? "#9d7bff" : Math.random() < 0.5 ? "#e879f9" : "#7dd3fc",
  }));

  const sparks = Array.from({ length: 90 }, () => ({ a: rnd(0, TAU), p: Math.random(), v: rnd(0.6, 1.4), size: rnd(0.8, 2) }));

  function glow(c, x, y, r, color) {
    const g = c.createRadialGradient(x, y, 0, x, y, r);
    g.addColorStop(0, color); g.addColorStop(1, "rgba(0,0,0,0)");
    c.fillStyle = g; c.fillRect(x - r, y - r, r * 2, r * 2);
  }
  // a far planet: shaded ball, optional soft stripes, craters and ring
  function planet(c, x, y, r, lit, dark, { stripes = false, craters = 0, ring = false } = {}) {
    const ringHalf = (front) => {
      c.save(); c.translate(x, y); c.rotate(-0.35);
      for (const [k, width, alpha] of [[1.55, 0.16, 0.5], [1.85, 0.1, 0.32], [2.05, 0.04, 0.22]]) {
        c.strokeStyle = `rgba(190,170,255,${alpha})`; c.lineWidth = r * width;
        c.beginPath(); c.ellipse(0, 0, r * k, r * k * 0.3, 0, front ? 0 : Math.PI, front ? Math.PI : TAU); c.stroke();
      }
      c.restore();
    };
    if (ring) ringHalf(false);
    glow(c, x, y, r * 1.7, "rgba(124,77,255,.16)");
    const toX = Math.sign(w / 2 - x), toY = Math.sign(h / 2 - y);     // lit from the side facing the orb
    const g = c.createRadialGradient(x + toX * r * 0.45, y + toY * r * 0.45, r * 0.1, x, y, r * 1.15);
    g.addColorStop(0, lit); g.addColorStop(1, dark);
    c.save(); c.beginPath(); c.arc(x, y, r, 0, TAU); c.fillStyle = g; c.fill(); c.clip();
    if (stripes) {
      for (let i = -5; i <= 5; i++) {
        c.strokeStyle = i % 2 ? "rgba(255,255,255,.07)" : "rgba(0,0,0,.16)"; c.lineWidth = r * rnd(0.07, 0.15);
        c.beginPath(); c.ellipse(x, y + i * r * 0.2 + r * 1.3, r * 1.9, r * 1.35, -0.35, Math.PI, TAU); c.stroke();
      }
    }
    for (let i = 0; i < craters; i++) {
      const a = rnd(0, TAU), d = Math.sqrt(Math.random()) * r * 0.85, cr = rnd(0.04, 0.17) * r;
      const px = x + Math.cos(a) * d, py = y + Math.sin(a) * d;
      c.fillStyle = "rgba(0,0,0,.28)"; c.beginPath(); c.arc(px, py, cr, 0, TAU); c.fill();
      c.strokeStyle = "rgba(255,255,255,.10)"; c.lineWidth = 1; c.beginPath(); c.arc(px, py, cr, 0, Math.PI); c.stroke();
    }
    c.restore();
    if (ring) ringHalf(true);
  }

  function paintSky() {
    w = canvas.width = canvas.clientWidth || 1;
    h = canvas.height = canvas.clientHeight || 1;
    sky.width = w; sky.height = h;
    const c = sky.getContext("2d"), big = Math.max(w, h), small = Math.min(w, h);
    const bell = () => (Math.random() + Math.random() + Math.random() - 1.5) / 1.5;
    const star = (x, y, size, alpha, color) => { c.globalAlpha = alpha; c.fillStyle = color; c.fillRect(x, y, size, size); };
    c.fillStyle = "#04040a"; c.fillRect(0, 0, w, h);
    glow(c, w * 0.16, h * 0.22, big * 0.38, "rgba(99,28,239,.22)");
    glow(c, w * 0.86, h * 0.78, big * 0.42, "rgba(69,4,87,.55)");
    glow(c, w * 0.80, h * 0.12, big * 0.24, "rgba(30,64,175,.22)");
    glow(c, w * 0.12, h * 0.85, big * 0.24, "rgba(13,116,144,.14)");

    // the galaxy: a diagonal band of clouds, dark lanes and thousands of faint stars
    const onBand = (spread) => {
      const t = rnd(-0.1, 1.1), off = bell() * small * spread;
      return [t * w + off * 0.35, h * (0.92 - 0.84 * t) + off];
    };
    const clouds = ["99,28,239", "168,85,247", "219,39,119", "37,99,235", "13,148,136"];
    for (let i = 0; i < 90; i++) {
      const [x, y] = onBand(0.28);
      glow(c, x, y, rnd(0.04, 0.16) * small, `rgba(${clouds[i % clouds.length]},${rnd(0.04, 0.11).toFixed(3)})`);
    }
    for (let i = 0; i < 40; i++) {
      const [x, y] = onBand(0.1);
      glow(c, x, y, rnd(0.02, 0.07) * small, "rgba(2,2,8,.38)");
    }
    c.globalAlpha = 1;
    for (let i = 0; i < (w * h) / 450; i++) {
      const [x, y] = onBand(0.3);
      star(x, y, 1, rnd(0.08, 0.55), "#e8e0ff");
    }
    for (let i = 0; i < (w * h) / 1300; i++) {
      star(rnd(0, w), rnd(0, h), Math.random() < 0.05 ? 2 : 1, rnd(0.15, 0.85), ["#dcd6ff", "#ffffff", "#bae6fd", "#fbcfe8"][i % 4]);
    }
    for (let i = 0; i < 14; i++) {                            // bright stars with a little cross of light
      const x = rnd(0, w), y = rnd(0, h), len = rnd(5, 13);
      c.globalAlpha = 1; glow(c, x, y, len, "rgba(200,190,255,.55)");
      c.globalAlpha = 0.5; c.fillStyle = "#fff"; c.fillRect(x - len, y, len * 2, 1); c.fillRect(x, y - len, 1, len * 2);
    }
    c.globalAlpha = 1;
    planet(c, w * 0.86, h * 0.20, small * 0.075, "#8b6be8", "#120a2e", { stripes: true, ring: true });
    planet(c, w * 0.10, h * 0.76, small * 0.052, "#8a93b8", "#0d0f1e", { craters: 16 });

    twinkle = Array.from({ length: 70 }, () => ({ x: rnd(0, w), y: rnd(0, h), s: rnd(0.7, 1.8), f: rnd(0.8, 2.6), o: rnd(0, TAU) }));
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
    level += (((orb && parseFloat(orb.style.getPropertyValue("--orb-level"))) || 0) - level) * Math.min(1, dt * 10);
    flow += (mood[3] - flow) * k; time += dt;

    const cx = w / 2, cy = h * 0.46, R = (stage.dataset.size ? +stage.dataset.size : Math.min(w, h) * 0.7) * 0.34;
    ctx.globalCompositeOperation = "source-over"; ctx.globalAlpha = 1;
    ctx.drawImage(sky, 0, 0);
    ctx.globalCompositeOperation = "lighter";
    glow(ctx, cx, cy, R * (2.0 + level * 0.7), `rgba(99,28,239,${0.20 + light * 0.10 + level * 0.18})`);

    ctx.fillStyle = "#fff";
    for (const t of twinkle) {
      ctx.globalAlpha = 0.1 + 0.7 * Math.max(0, Math.sin(time * t.f + t.o)) ** 3;
      ctx.fillRect(t.x, t.y, t.s, t.s);
    }
    nextShot -= dt;                                          // a shooting star now and then
    if (!shooting && nextShot <= 0) shooting = { x: rnd(w * 0.1, w * 0.9), y: rnd(0, h * 0.35), vx: rnd(350, 700) * (Math.random() < 0.5 ? -1 : 1), vy: rnd(150, 300), age: 0 };
    if (shooting) {
      const m = shooting; m.age += dt;
      const x = m.x + m.vx * m.age, y = m.y + m.vy * m.age, tx = x - m.vx * 0.18, ty = y - m.vy * 0.18;
      const g = ctx.createLinearGradient(x, y, tx, ty);
      g.addColorStop(0, "rgba(255,255,255,.9)"); g.addColorStop(1, "rgba(139,92,246,0)");
      ctx.globalAlpha = Math.max(0, Math.sin(Math.min(1, m.age / 0.9) * Math.PI));
      ctx.strokeStyle = g; ctx.lineWidth = 1.6; ctx.beginPath(); ctx.moveTo(x, y); ctx.lineTo(tx, ty); ctx.stroke();
      if (m.age > 0.9) { shooting = null; nextShot = rnd(3, 8); }
    }
    const strength = Math.min(1, Math.abs(flow));            // sparks: out while he talks, in while he listens
    if (strength > 0.02) {
      ctx.strokeStyle = "#a78bfa";
      for (const p of sparks) {
        p.p = (p.p + dt * p.v * (0.28 + level * 0.5) * Math.sign(flow) + 1) % 1;
        const r0 = R * (1.05 + p.p * 1.5), r1 = r0 + R * (0.03 + level * 0.12);
        const ux = Math.cos(p.a), uy = Math.sin(p.a);
        ctx.globalAlpha = Math.sin(p.p * Math.PI) * strength * (0.35 + level * 0.65);
        ctx.lineWidth = p.size; ctx.lineCap = "round";
        ctx.beginPath(); ctx.moveTo(cx + ux * r0, cy + uy * r0); ctx.lineTo(cx + ux * r1, cy + uy * r1); ctx.stroke();
      }
    }
    moonA = (moonA + dt * (0.12 + speed * 0.8)) % TAU;       // a small moon circling the planet
    const moonX = cx + Math.cos(moonA) * R * 1.75, moonY = cy + Math.sin(moonA) * R * 0.5 - Math.cos(moonA) * R * 0.18;
    const moonR = R * (0.055 + 0.015 * Math.sin(moonA));
    if (!(Math.sin(moonA) < 0 && Math.hypot(moonX - cx, moonY - cy) < R)) {
      ctx.globalAlpha = 1; glow(ctx, moonX, moonY, moonR * 3, "rgba(167,139,250,.45)");
      ctx.fillStyle = "#c4b5fd"; ctx.beginPath(); ctx.arc(moonX, moonY, moonR, 0, TAU); ctx.fill();
    }
    for (const d of dust) {                                  // dust on a tilted ring, like around a planet
      d.a = (d.a + dt * speed * d.v) % TAU;
      const r = R * d.r * pull * (1 + level * 0.12);
      const x = cx + Math.cos(d.a) * r * 1.35;
      const y = cy + Math.sin(d.a) * r * 0.38 + Math.cos(d.a) * r * 0.22 + d.tilt * R * 4;
      const behind = Math.sin(d.a) < 0;
      if (behind && Math.hypot(x - cx, y - cy) < R) continue;  // hidden behind the planet
      ctx.globalAlpha = Math.min(1, light * (behind ? 0.35 : 0.85) * (0.7 + level));
      ctx.fillStyle = d.color;
      ctx.beginPath(); ctx.arc(x, y, d.size * (behind ? 0.7 : 1.1), 0, TAU); ctx.fill();
    }
  }
  paintSky();
  requestAnimationFrame(draw);
})();
