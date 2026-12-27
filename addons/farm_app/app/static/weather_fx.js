/* Offline HTML5 Canvas atmospheric sky backdrop driven by the next 3-6 hours of forecast.
 * Scenes: rain, storm, sunny, partlycloudy, cloudy, fog, heat, clear_night.
 * Pauses automatically when tab is hidden and respects prefers-reduced-motion.
 */

(function () {
  const SKY_GRADIENTS = {
    rain: ["#0a1526", "#132943", "#0b1322"],
    storm: ["#070d1a", "#172038", "#090f1d"],
    sunny: ["#0b2538", "#12424d", "#0b1320"],
    partlycloudy: ["#0d1f38", "#173452", "#0b1220"],
    cloudy: ["#111a2a", "#1e2c42", "#0b1220"],
    fog: ["#152130", "#263649", "#0d1522"],
    heat: ["#29170b", "#3d2410", "#0f131f"],
    clear_night: ["#050a18", "#0d1833", "#070c18"]
  };

  let canvas = null;
  let ctx = null;
  let currentScene = "partlycloudy";
  let particles = [];
  let rafId = null;
  let flashAlpha = 0;
  let lastTs = 0;
  let reducedMotion = false;

  function initParticles(w, h) {
    particles = [];
    if (currentScene === "rain" || currentScene === "storm") {
      const count = currentScene === "storm" ? 130 : 85;
      for (let i = 0; i < count; i++) {
        particles.push({
          x: Math.random() * (w + 200) - 100,
          y: Math.random() * h,
          len: 14 + Math.random() * 18,
          speed: (currentScene === "storm" ? 680 : 500) + Math.random() * 240,
          vx: currentScene === "storm" ? -120 : -65,
          alpha: 0.16 + Math.random() * 0.28
        });
      }
    } else if (currentScene === "cloudy" || currentScene === "partlycloudy" || currentScene === "fog") {
      const count = currentScene === "fog" ? 10 : 7;
      for (let i = 0; i < count; i++) {
        particles.push({
          x: Math.random() * w,
          y: currentScene === "fog" ? h * (0.15 + Math.random() * 0.75) : h * (0.04 + Math.random() * 0.42),
          rx: 130 + Math.random() * 220,
          ry: currentScene === "fog" ? 55 + Math.random() * 65 : 36 + Math.random() * 44,
          speed: (currentScene === "fog" ? 10 : 16) + Math.random() * 14,
          alpha: currentScene === "fog" ? 0.08 + Math.random() * 0.07 : 0.06 + Math.random() * 0.06
        });
      }
    } else if (currentScene === "clear_night") {
      for (let i = 0; i < 65; i++) {
        particles.push({
          x: Math.random() * w,
          y: Math.random() * (h * 0.65),
          r: 0.7 + Math.random() * 1.5,
          phase: Math.random() * Math.PI * 2,
          speed: 0.9 + Math.random() * 1.6
        });
      }
    } else if (currentScene === "sunny" || currentScene === "heat") {
      for (let i = 0; i < 18; i++) {
        particles.push({
          x: Math.random() * w,
          y: Math.random() * (h * 0.7),
          r: 1.5 + Math.random() * 2.5,
          vy: -8 - Math.random() * 10,
          alpha: 0.08 + Math.random() * 0.12,
          phase: Math.random() * Math.PI * 2
        });
      }
    }
  }

  function resize() {
    if (!canvas) return;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const w = window.innerWidth;
    const h = window.innerHeight;
    canvas.width = Math.floor(w * dpr);
    canvas.height = Math.floor(h * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    initParticles(w, h);
    drawFrame(0);
  }

  function drawSkyGradient(w, h) {
    const stops = SKY_GRADIENTS[currentScene] || SKY_GRADIENTS.partlycloudy;
    const g = ctx.createLinearGradient(0, 0, 0, h);
    g.addColorStop(0, stops[0]);
    g.addColorStop(0.48, stops[1]);
    g.addColorStop(1, stops[2]);
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, w, h);

    // Subtle atmospheric sun / moon / heat glow
    if (currentScene === "sunny" || currentScene === "heat") {
      const gx = w * 0.82;
      const gy = h * 0.12;
      const rad = Math.max(w, h) * 0.48;
      const rg = ctx.createRadialGradient(gx, gy, 10, gx, gy, rad);
      if (currentScene === "heat") {
        rg.addColorStop(0, "rgba(251, 146, 60, 0.28)");
        rg.addColorStop(0.45, "rgba(245, 158, 11, 0.10)");
        rg.addColorStop(1, "rgba(245, 158, 11, 0)");
      } else {
        rg.addColorStop(0, "rgba(253, 224, 71, 0.22)");
        rg.addColorStop(0.4, "rgba(16, 185, 129, 0.09)");
        rg.addColorStop(1, "rgba(16, 185, 129, 0)");
      }
      ctx.fillStyle = rg;
      ctx.fillRect(0, 0, w, h);
    } else if (currentScene === "clear_night") {
      const rg = ctx.createRadialGradient(w * 0.82, h * 0.14, 6, w * 0.82, h * 0.14, 180);
      rg.addColorStop(0, "rgba(186, 230, 253, 0.18)");
      rg.addColorStop(1, "rgba(186, 230, 253, 0)");
      ctx.fillStyle = rg;
      ctx.fillRect(0, 0, w, h);
    }
  }

  function drawFrame(dt) {
    if (!ctx || !canvas) return;
    const w = window.innerWidth;
    const h = window.innerHeight;
    drawSkyGradient(w, h);

    if (currentScene === "rain" || currentScene === "storm") {
      ctx.strokeStyle = "rgba(147, 197, 253, 0.42)";
      ctx.lineWidth = 1.25;
      ctx.beginPath();
      for (const p of particles) {
        p.x += p.vx * dt;
        p.y += p.speed * dt;
        if (p.y > h + 20) {
          p.y = -20 - Math.random() * 60;
          p.x = Math.random() * (w + 200) - 50;
        }
        ctx.moveTo(p.x, p.y);
        ctx.lineTo(p.x + p.vx * 0.025, p.y + p.len);
      }
      ctx.stroke();

      if (currentScene === "storm") {
        if (flashAlpha > 0) {
          ctx.fillStyle = `rgba(219, 234, 254, ${flashAlpha.toFixed(3)})`;
          ctx.fillRect(0, 0, w, h);
          flashAlpha = Math.max(0, flashAlpha - dt * 1.4);
        } else if (Math.random() < dt * 0.16) {
          flashAlpha = 0.22;
        }
      }
    } else if (currentScene === "cloudy" || currentScene === "partlycloudy" || currentScene === "fog") {
      for (const c of particles) {
        c.x += c.speed * dt;
        if (c.x - c.rx > w + 40) c.x = -c.rx - 40;
        const rg = ctx.createRadialGradient(c.x, c.y, c.ry * 0.2, c.x, c.y, c.rx);
        const col = currentScene === "fog" ? "226, 232, 240" : "148, 163, 184";
        rg.addColorStop(0, `rgba(${col}, ${c.alpha})`);
        rg.addColorStop(1, `rgba(${col}, 0)`);
        ctx.fillStyle = rg;
        ctx.beginPath();
        ctx.ellipse(c.x, c.y, c.rx, c.ry, 0, 0, Math.PI * 2);
        ctx.fill();
      }
    } else if (currentScene === "clear_night") {
      for (const s of particles) {
        s.phase += s.speed * dt;
        const a = 0.22 + 0.55 * (0.5 + 0.5 * Math.sin(s.phase));
        ctx.fillStyle = `rgba(224, 242, 254, ${a.toFixed(2)})`;
        ctx.beginPath();
        ctx.arc(s.x, s.y, s.r, 0, Math.PI * 2);
        ctx.fill();
      }
    } else if (currentScene === "sunny" || currentScene === "heat") {
      const col = currentScene === "heat" ? "251, 191, 36" : "110, 231, 183";
      for (const d of particles) {
        d.phase += dt * 1.1;
        d.y += d.vy * dt;
        if (d.y < -10) {
          d.y = h * 0.72;
          d.x = Math.random() * w;
        }
        ctx.fillStyle = `rgba(${col}, ${(d.alpha * (0.6 + 0.4 * Math.sin(d.phase))).toFixed(3)})`;
        ctx.beginPath();
        ctx.arc(d.x + Math.sin(d.phase) * 8, d.y, d.r, 0, Math.PI * 2);
        ctx.fill();
      }
    }
  }

  function tick(ts) {
    if (!lastTs) lastTs = ts;
    const dt = Math.min(0.05, (ts - lastTs) / 1000);
    lastTs = ts;
    drawFrame(dt);
    rafId = requestAnimationFrame(tick);
  }

  function startLoop() {
    if (rafId !== null) cancelAnimationFrame(rafId);
    lastTs = 0;
    if (reducedMotion) {
      drawFrame(0);
      return;
    }
    rafId = requestAnimationFrame(tick);
  }

  window.WeatherFX = {
    init(canvasId) {
      canvas = document.getElementById(canvasId);
      if (!canvas) return;
      ctx = canvas.getContext("2d");
      reducedMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      window.addEventListener("resize", resize);
      document.addEventListener("visibilitychange", () => {
        if (document.hidden && rafId !== null) {
          cancelAnimationFrame(rafId);
          rafId = null;
        } else if (!document.hidden && !reducedMotion) {
          startLoop();
        }
      });
      resize();
      startLoop();
    },
    setScene(scene) {
      const next = SKY_GRADIENTS[scene] ? scene : "partlycloudy";
      if (next === currentScene && particles.length > 0) return;
      currentScene = next;
      if (canvas) {
        initParticles(window.innerWidth, window.innerHeight);
        drawFrame(0);
      }
    }
  };
})();
