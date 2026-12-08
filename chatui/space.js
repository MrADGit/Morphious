// The voice view's sky: nebula and stars drawn once, then a little moving dust around the orb that follows
// what the orb is doing. Plain 2D canvas, 30 frames a second, nothing drawn while the window is minimized.
(() => {
  const canvas = document.getElementById("space");
  const stage = document.getElementById("orbstage");
  if (!canvas || !stage) return;
  const ctx = canvas.getContext("2d", { alpha: false });
  const sky = document.createElement("canvas");
  const TAU = Math.PI * 2, DUST = 220, FRAME = 1000 / 30;
  // per orb state: orbit speed, dust brightness, ring pull (<1 = drawn in), ripple direction (+ out, - in)
  const MOOD = {
    idle: [0.05, 0.45, 1.0, 0], listening: [0.16, 0.9, 0.94, -1], thinking: [0.55, 0.75, 0.8, 0],
    speaking: [0.22, 1.0, 1.06, 1], connecting: [0.3, 0.6, 1, 0], error: [0.03, 0.4, 1, 0], disabled: [0.01, 0.2, 1, 0],
  };
  let w = 0, h = 0, last = 0, speed = 0.05, light = 0.45, pull = 1, level = 0, ripple = 0, dir = 1;
  const rnd = (a, b) => a + Math.random() * (b - a);
  const dust = Array.from({ length: DUST }, () => ({
    a: rnd(0, TAU), r: rnd(0.72, 1.7), tilt: rnd(-0.045, 0.045), size: rnd(0.6, 2.2), v: rnd(0.6, 1.4),
    color: Math.random() < 0.7 ? "#9d7bff" : Math.random() < 0.5 ? "#e879f9" : "#7dd3fc",
  }));

  function glow(c, x, y, r, color) {
    const g = c.createRadialGradient(x, y, 0, x, y, r);
    g.addColorStop(0, color); g.addColorStop(1, "rgba(0,0,0,0)");
    c.fillStyle = g; c.fillRect(x - r, y - r, r * 2, r * 2);
  }
  function paintSky() {
    w = canvas.width = canvas.clientWidth || 1;
    h = canvas.height = canvas.clientHeight || 1;
    sky.width = w; sky.height = h;
    const c = sky.getContext("2d");
    c.fillStyle = "#04040a"; c.fillRect(0, 0, w, h);
    glow(c, w * 0.16, h * 0.22, Math.max(w, h) * 0.38, "rgba(99,28,239,.20)");
    glow(c, w * 0.86, h * 0.78, Math.max(w, h) * 0.42, "rgba(69,4,87,.50)");
    glow(c, w * 0.80, h * 0.12, Math.max(w, h) * 0.22, "rgba(30,64,175,.16)");
    const stars = Math.round((w * h) / 2600);
    for (let i = 0; i < stars; i++) {
      c.globalAlpha = rnd(0.12, 0.75); c.fillStyle = "#dcd6ff";
      const s = Math.random() < 0.03 ? 2 : 1;
      c.fillRect(rnd(0, w), rnd(0, h), s, s);
    }
    c.globalAlpha = 1;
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
    if (mood[3]) dir = mood[3];
    ripple = (ripple + dt * 0.45) % 1;

    const cx = w / 2, cy = h * 0.46, R = (stage.dataset.size ? +stage.dataset.size : Math.min(w, h) * 0.7) * 0.34;
    ctx.globalCompositeOperation = "source-over"; ctx.globalAlpha = 1;
    ctx.drawImage(sky, 0, 0);
    ctx.globalCompositeOperation = "lighter";
    glow(ctx, cx, cy, R * (2.0 + level * 0.7), `rgba(99,28,239,${0.20 + light * 0.10 + level * 0.18})`);

    if (mood[3]) {                                           // rings: outward while he talks, inward while he listens
      ctx.strokeStyle = "#8b5cf6"; ctx.lineWidth = 1.5;
      for (let i = 0; i < 3; i++) {
        const p = (ripple + i / 3) % 1, q = dir > 0 ? p : 1 - p;
        ctx.globalAlpha = (1 - q) * (0.18 + level * 0.35);
        ctx.beginPath(); ctx.arc(cx, cy, R * (1.1 + q * 1.1), 0, TAU); ctx.stroke();
      }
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
