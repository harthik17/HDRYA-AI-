/* HṚDAYA AI (हृदय) — Interactive 3D Engine (Deep Navy / Indigo / Electric Blue; zero radium colours) */
(function () {
  const prefersReduced = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const isTouch = window.matchMedia && window.matchMedia("(pointer: coarse)").matches;

  function initAmbient3DCanvas() {
    if (prefersReduced) return;
    let canvas = document.getElementById("bg-3d-canvas");
    if (!canvas) {
      canvas = document.createElement("canvas");
      canvas.id = "bg-3d-canvas";
      canvas.setAttribute("aria-hidden", "true");
      document.body.prepend(canvas);
    }
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    let w = (canvas.width = window.innerWidth);
    let h = (canvas.height = window.innerHeight);
    window.addEventListener("resize", () => {
      w = canvas.width = window.innerWidth;
      h = canvas.height = window.innerHeight;
    });

    // 3D Octahedron + Cube wireframe nodes floating gently in space
    const particles = Array.from({ length: 28 }, (_, i) => ({
      x: (Math.random() - 0.5) * 1600,
      y: (Math.random() - 0.5) * 1000,
      z: 200 + Math.random() * 900,
      r: 1.5 + Math.random() * 2.5,
      vx: (Math.random() - 0.5) * 0.25,
      vy: (Math.random() - 0.5) * 0.2,
      vz: (Math.random() - 0.5) * 0.4,
      hue: i % 3 === 0 ? "99,102,241" : (i % 3 === 1 ? "59,130,246" : "139,92,246")
    }));

    const cubeVerts = [
      [-1, -1, -1], [1, -1, -1], [1, 1, -1], [-1, 1, -1],
      [-1, -1, 1], [1, -1, 1], [1, 1, 1], [-1, 1, 1]
    ];
    const cubeEdges = [
      [0, 1], [1, 2], [2, 3], [3, 0],
      [4, 5], [5, 6], [6, 7], [7, 4],
      [0, 4], [1, 5], [2, 6], [3, 7]
    ];

    let angle = 0;
    let pointerX = 0;
    let pointerY = 0;
    window.addEventListener("mousemove", e => {
      pointerX = (e.clientX / Math.max(1, w) - 0.5) * 0.4;
      pointerY = (e.clientY / Math.max(1, h) - 0.5) * 0.4;
    }, { passive: true });

    function drawWireCube(cx, cy, size, rx, ry, color) {
      const cosX = Math.cos(rx), sinX = Math.sin(rx);
      const cosY = Math.cos(ry), sinY = Math.sin(ry);
      const projected = cubeVerts.map(([vx, vy, vz]) => {
        const y1 = vy * cosX - vz * sinX;
        const z1 = vy * sinX + vz * cosX;
        const x2 = vx * cosY + z1 * sinY;
        const z2 = -vx * sinY + z1 * cosY;
        const scale = 3.2 / (4.4 + z2);
        return [cx + x2 * size * scale, cy + y1 * size * scale];
      });
      ctx.strokeStyle = color;
      ctx.lineWidth = 1;
      ctx.beginPath();
      cubeEdges.forEach(([a, b]) => {
        ctx.moveTo(projected[a][0], projected[a][1]);
        ctx.lineTo(projected[b][0], projected[b][1]);
      });
      ctx.stroke();
    }

    function tick() {
      ctx.clearRect(0, 0, w, h);
      const alphaScale = 0.42;
      angle += 0.0045;

      // Two subtle 3D rotating polyhedra in background corners
      drawWireCube(w * 0.14, h * 0.24, 95, angle + pointerY, angle * 1.2 + pointerX, `rgba(99, 102, 241, ${0.14 * alphaScale})`);
      drawWireCube(w * 0.86, h * 0.76, 115, -angle * 0.9 + pointerY, angle + pointerX, `rgba(59, 130, 246, ${0.13 * alphaScale})`);

      particles.forEach(p => {
        p.x += p.vx;
        p.y += p.vy;
        p.z += p.vz;
        if (p.z < 120 || p.z > 1100) p.vz *= -1;
        if (p.x < -900 || p.x > 900) p.vx *= -1;
        if (p.y < -600 || p.y > 600) p.vy *= -1;

        const fov = 560 / Math.max(80, p.z);
        const sx = w * 0.5 + (p.x + pointerX * 140) * fov;
        const sy = h * 0.5 + (p.y + pointerY * 140) * fov;
        const rad = Math.max(0.8, p.r * fov);
        if (sx < -20 || sx > w + 20 || sy < -20 || sy > h + 20) return;

        ctx.fillStyle = `rgba(${p.hue}, ${Math.min(0.45, fov * 0.45) * alphaScale})`;
        ctx.beginPath();
        ctx.arc(sx, sy, rad, 0, Math.PI * 2);
        ctx.fill();
      });

      requestAnimationFrame(tick);
    }
    requestAnimationFrame(tick);
  }

  function bindTilt(root = document) {
    if (prefersReduced || isTouch) return;
    const targets = root.querySelectorAll(".tilt-3d");
    targets.forEach(el => {
      if (el.dataset.tiltBound === "1") return;
      el.dataset.tiltBound = "1";
      let rafId = null;
      const maxDeg = parseFloat(el.dataset.tiltMax || "6");

      el.addEventListener("mousemove", e => {
        if (rafId) cancelAnimationFrame(rafId);
        rafId = requestAnimationFrame(() => {
          const rect = el.getBoundingClientRect();
          if (!rect.width || !rect.height) return;
          const px = (e.clientX - rect.left) / rect.width;
          const py = (e.clientY - rect.top) / rect.height;
          const rx = (0.5 - py) * (maxDeg * 2);
          const ry = (px - 0.5) * (maxDeg * 2);
          el.style.setProperty("--mx", `${(px * 100).toFixed(1)}%`);
          el.style.setProperty("--my", `${(py * 100).toFixed(1)}%`);
          el.style.transform = `perspective(1000px) rotateX(${rx.toFixed(2)}deg) rotateY(${ry.toFixed(2)}deg) translateZ(8px)`;
        });
      });

      el.addEventListener("mouseleave", () => {
        if (rafId) cancelAnimationFrame(rafId);
        el.style.transform = "";
      });
    });
  }

  function triggerShake(el) {
    if (!el) return;
    el.classList.remove("shake-3d");
    void el.offsetWidth;
    el.classList.add("shake-3d");
  }

  function navigateWithZoom(url) {
    document.body.classList.add("page-exit-3d");
    setTimeout(() => { window.location.href = url; }, 260);
  }

  document.addEventListener("DOMContentLoaded", () => {
    initAmbient3DCanvas();
    bindTilt();
  });

  window.Hrdaya3D = { bindTilt, triggerShake, navigateWithZoom };
})();
