/* The pictures on the pretend channels, drawn in code so that no real broadcast is shown.
   Each scene takes a canvas context, its size and a time in seconds, and repeats every 12 seconds. */
(function (root) {
  const LOOP = 12, TAU = Math.PI * 2;
  const turn = (t, n = 1, p = 0) => Math.sin(((t / LOOP) * n + p) * TAU);
  const rnd = (i) => { const x = Math.sin(i * 127.1 + 11.7) * 43758.5453; return x - Math.floor(x); };
  const fade = (c, x0, y0, x1, y1, stops) => { const g = c.createLinearGradient(x0, y0, x1, y1); stops.forEach(([k, v]) => g.addColorStop(k, v)); return g; };

  function match(c, w, h, t) {
    const pan = turn(t, 1) * w * 0.05, u = h / 100;
    c.fillStyle = '#1d6b3a'; c.fillRect(0, 0, w, h);
    c.save(); c.translate(-pan, 0); c.transform(1, 0, -0.16, 1, h * 0.08, 0);
    for (let i = -2; i < 16; i++) if (i % 2) { c.fillStyle = '#227a43'; c.fillRect(i * w / 10, 0, w / 10, h); }
    c.strokeStyle = 'rgba(255,255,255,.72)'; c.lineWidth = u * 0.6;
    c.strokeRect(-w * 0.16, h * 0.09, w * 1.32, h * 0.84);
    c.beginPath(); c.moveTo(w / 2, h * 0.09); c.lineTo(w / 2, h * 0.93); c.stroke();
    c.beginPath(); c.ellipse(w / 2, h * 0.51, h * 0.17, h * 0.15, 0, 0, TAU); c.stroke();
    c.strokeRect(w * 0.98, h * 0.27, w * 0.2, h * 0.48); c.strokeRect(-w * 0.18, h * 0.27, w * 0.2, h * 0.48);
    const men = [];
    for (let i = 0; i < 20; i++) {
      const home = i % 2, row = Math.floor(i / 2);
      const bx = 0.12 + ((row % 5) + (home ? 0.25 : 0.7)) * 0.17, by = 0.2 + Math.floor(row / 5) * 0.36 + rnd(i) * 0.24;
      men.push({ home, x: (bx + turn(t, 1, rnd(i + 40) * 0.25) * 0.05) * w, y: (by + turn(t, 2, rnd(i + 80)) * 0.025) * h, step: turn(t, 18, rnd(i)) });
    }
    const pass = [3, 8, 13, 6, 11, 2, 3], k = (((t / LOOP) % 1) + 1) % 1 * 6, a = men[pass[Math.floor(k)]], b = men[pass[Math.floor(k) + 1]];
    let f = Math.min(1, (k % 1) / 0.62); f = f * f * (3 - 2 * f);
    const ball = { x: a.x + (b.x - a.x) * f + u * 2.4, y: a.y + (b.y - a.y) * f + u * 4.6, up: Math.sin(f * Math.PI) * u * 5 };
    men.sort((p, q) => p.y - q.y).forEach((m) => {
      c.fillStyle = 'rgba(0,0,0,.24)'; c.beginPath(); c.ellipse(m.x + u * 2.4, m.y + u * 5, u * 3.6, u * 1.1, 0, 0, TAU); c.fill();
      c.lineCap = 'round'; c.lineWidth = u * 1.25; c.strokeStyle = '#e8b796';
      c.beginPath(); c.moveTo(m.x - u * 0.6, m.y + u * 1.5); c.lineTo(m.x - u * (0.7 + m.step), m.y + u * 5); c.moveTo(m.x + u * 0.6, m.y + u * 1.5); c.lineTo(m.x + u * (0.7 + m.step), m.y + u * 5); c.stroke();
      c.fillStyle = m.home ? '#e0263c' : '#f3f1ea'; c.beginPath(); c.roundRect(m.x - u * 1.7, m.y - u * 2.6, u * 3.4, u * 4.2, u); c.fill();
      c.fillStyle = m.home ? '#fff' : '#1c2f5e'; c.fillRect(m.x - u * 1.6, m.y + u * 0.9, u * 3.2, u * 1.4);
      c.fillStyle = '#e0ab88'; c.beginPath(); c.arc(m.x, m.y - u * 3.9, u * 1.35, 0, TAU); c.fill();
      c.fillStyle = '#33211b'; c.beginPath(); c.arc(m.x, m.y - u * 4.3, u * 1.3, Math.PI, TAU); c.fill();
    });
    c.fillStyle = 'rgba(0,0,0,.28)'; c.beginPath(); c.ellipse(ball.x, ball.y + u * 0.7, u * 1.1, u * 0.5, 0, 0, TAU); c.fill();
    c.fillStyle = '#fff'; c.beginPath(); c.arc(ball.x, ball.y - ball.up, u * 1.05, 0, TAU); c.fill();
    c.restore();
    c.fillStyle = fade(c, 0, 0, 0, h, [[0, 'rgba(0,0,0,.28)'], [0.3, 'rgba(0,0,0,0)'], [1, 'rgba(0,0,0,.16)']]); c.fillRect(0, 0, w, h);
    const x = u * 6, y = u * 6; c.font = `700 ${u * 4}px Inter, sans-serif`; c.textBaseline = 'middle'; c.textAlign = 'center';
    c.fillStyle = '#111015'; c.beginPath(); c.roundRect(x, y, u * 58, u * 8, u * 1.6); c.fill();
    c.fillStyle = '#e0263c'; c.fillRect(x + u * 16, y + u * 1.8, u * 0.9, u * 4.4); c.fillStyle = '#f3f1ea'; c.fillRect(x + u * 41, y + u * 1.8, u * 0.9, u * 4.4);
    c.fillStyle = '#fff'; c.fillText('HAR', x + u * 9, y + u * 4.2); c.fillText('2 – 1', x + u * 29, y + u * 4.2); c.fillText('OAK', x + u * 49.5, y + u * 4.2);
    c.fillStyle = 'rgba(17,16,21,.82)'; c.beginPath(); c.roundRect(x + u * 59.5, y, u * 15, u * 8, u * 1.6); c.fill();
    c.fillStyle = '#fff'; c.font = `600 ${u * 3.8}px Inter, sans-serif`; c.fillText('88:' + String(10 + Math.floor(((t % LOOP) + LOOP) % LOOP)).padStart(2, '0'), x + u * 67, y + u * 4.2);
  }

  function sea(c, w, h, t) {
    const u = h / 100;
    c.fillStyle = fade(c, 0, 0, 0, h, [[0, '#1a8fae'], [0.5, '#0c4f7a'], [1, '#07243f']]); c.fillRect(0, 0, w, h);
    c.save(); c.globalCompositeOperation = 'screen';
    for (let i = 0; i < 6; i++) {
      const x = w * (0.05 + i * 0.18) + turn(t, 1, i * 0.17) * u * 6;
      c.fillStyle = fade(c, 0, 0, 0, h * 0.85, [[0, `rgba(150,235,240,${0.2 + 0.05 * turn(t, 2, i * 0.3)})`], [1, 'rgba(150,235,240,0)']]);
      c.beginPath(); c.moveTo(x, 0); c.lineTo(x + u * 14, 0); c.lineTo(x - u * 14, h * 0.85); c.lineTo(x - u * 46, h * 0.85); c.fill();
    }
    c.restore();
    c.fillStyle = '#06203a'; c.beginPath(); c.moveTo(0, h); for (let i = 0; i <= 24; i++) c.lineTo(i * w / 24, h * (0.86 - 0.06 * Math.sin(i * 0.8) - 0.03 * Math.sin(i * 2.1))); c.lineTo(w, h); c.fill();
    c.lineCap = 'round';
    for (let i = 0; i < 26; i++) {
      const x = rnd(i) * w, l = u * (8 + rnd(i + 9) * 17); c.strokeStyle = ['#0f6b62', '#12806a', '#c2445b', '#0b4c5a'][i % 4]; c.lineWidth = u * (0.9 + rnd(i + 4));
      c.beginPath(); c.moveTo(x, h); c.quadraticCurveTo(x + turn(t, 2, rnd(i)) * u * 2, h - l * 0.6, x + turn(t, 2, rnd(i) + 0.1) * u * 5, h - l); c.stroke();
    }
    const fish = (x, y, s, body, fin, p) => {
      c.save(); c.translate(x, y); c.rotate(turn(t, 2, p) * 0.06);
      const wag = turn(t, 14, p) * s * 0.22; c.fillStyle = fin;
      c.beginPath(); c.moveTo(-s * 0.8, 0); c.quadraticCurveTo(-s * 1.2, -s * 0.2 + wag, -s * 1.6, -s * 0.55 + wag); c.quadraticCurveTo(-s * 1.35, wag, -s * 1.6, s * 0.55 + wag); c.quadraticCurveTo(-s * 1.2, s * 0.2 + wag, -s * 0.8, 0); c.fill();
      c.beginPath(); c.moveTo(-s * 0.4, -s * 0.4); c.quadraticCurveTo(0, -s * 0.95, s * 0.4, -s * 0.4); c.fill();
      c.fillStyle = body; c.beginPath(); c.moveTo(s, 0); c.quadraticCurveTo(s * 0.3, -s * 0.72, -s * 0.95, 0); c.quadraticCurveTo(s * 0.3, s * 0.72, s, 0); c.fill();
      c.fillStyle = 'rgba(255,255,255,.22)'; c.beginPath(); c.ellipse(0, s * 0.16, s * 0.6, s * 0.1, 0, 0, TAU); c.fill();
      c.fillStyle = '#fff'; c.beginPath(); c.arc(s * 0.58, -s * 0.08, s * 0.1, 0, TAU); c.fill(); c.fillStyle = '#111'; c.beginPath(); c.arc(s * 0.61, -s * 0.08, s * 0.055, 0, TAU); c.fill();
      c.restore();
    };
    const span = w + u * 60, cross = (n, p) => ((((t / LOOP) * n + p) % 1 + 1) % 1) * span - u * 30;
    for (let i = 0; i < 16; i++) fish(cross(1, 0.1 + rnd(i) * 0.2), h * (0.24 + rnd(i + 30) * 0.2), u * 2.6, '#8fd3d8', '#5fa9bb', rnd(i));
    fish(cross(1, 0.62), h * 0.55 + turn(t, 1) * u * 3, u * 13, '#ff8a3c', '#e0263c', 0.2);
    fish(cross(1, 0.42), h * 0.68 + turn(t, 1, 0.3) * u * 2, u * 8, '#ffd15c', '#e79a26', 0.5);
    fish(cross(1, 0.86), h * 0.36 + turn(t, 1, 0.6) * u * 2, u * 6.5, '#b9a2ff', '#7657d6', 0.8);
    c.strokeStyle = 'rgba(210,245,255,.5)'; c.lineWidth = u * 0.3;
    for (let i = 0; i < 18; i++) { const k = ((t / LOOP) * (1 + (i % 2)) + rnd(i + 5)) % 1; c.beginPath(); c.arc(w * rnd(i + 60) + turn(t, 3, rnd(i)) * u, h * (1 - k), u * (0.5 + rnd(i + 2) * 1.2), 0, TAU); c.stroke(); }
  }

  function hills(c, w, h, t) {
    const u = h / 100;
    c.fillStyle = fade(c, 0, 0, 0, h, [[0, '#1b1440'], [0.42, '#6b2a63'], [0.66, '#e0605a'], [0.8, '#f9b271']]); c.fillRect(0, 0, w, h);
    for (let i = 0; i < 70; i++) { c.fillStyle = `rgba(255,255,255,${0.25 + 0.3 * (1 + turn(t, 2, rnd(i))) * rnd(i + 3)})`; c.beginPath(); c.arc(rnd(i + 1) * w, rnd(i + 7) * h * 0.42, u * (0.14 + rnd(i) * 0.24), 0, TAU); c.fill(); }
    const g = c.createRadialGradient(w * 0.68, h * 0.56, 0, w * 0.68, h * 0.56, h * 0.5); g.addColorStop(0, 'rgba(255,225,170,.75)'); g.addColorStop(1, 'rgba(255,190,130,0)'); c.fillStyle = g; c.fillRect(0, 0, w, h);
    c.fillStyle = '#ffeac2'; c.beginPath(); c.arc(w * 0.68, h * 0.56, u * 9, 0, TAU); c.fill();
    [['#a5486a', 0.62, 1, 0.07], ['#6d2f5b', 0.7, 2, 0.08], ['#3b1d45', 0.79, 3, 0.08], ['#170f26', 0.9, 5, 0.06]].forEach(([col, y, n, amp], j) => {
      const off = (t / LOOP) * n * TAU / 5 * 5; c.fillStyle = col; c.beginPath(); c.moveTo(0, h);
      for (let i = 0; i <= 120; i++) { const p = (i / 120) * (3 + j) + off / 4 * 0; const q = p + (t / LOOP) * TAU * (j < 1 ? 0 : 1) * (j > 2 ? 2 : 1); c.lineTo(i * w / 120, h * (y - amp * (Math.sin(q) + 0.45 * Math.sin(q * 2 + j) + 0.2 * Math.sin(q * 5 + j * 2)))); }
      c.lineTo(w, h); c.fill();
    });
    // A lone rider on the nearest ridge.
    const x = w * 0.32, q = (0.32 * 6) + (t / LOOP) * TAU * 2, y = h * (0.9 - 0.06 * (Math.sin(q) + 0.45 * Math.sin(q * 2 + 3) + 0.2 * Math.sin(q * 5 + 6))), s = u * 5;
    c.fillStyle = '#170f26'; c.strokeStyle = '#170f26'; c.lineCap = 'round'; c.lineWidth = s * 0.17;
    c.beginPath(); c.ellipse(x, y - s * 1.25, s * 0.95, s * 0.38, 0, 0, TAU); c.fill();
    c.beginPath(); c.moveTo(x + s * 0.6, y - s * 1.35); c.lineTo(x + s * 1.2, y - s * 2.2); c.lineTo(x + s * 1.75, y - s * 1.95); c.lineTo(x + s * 1.6, y - s * 1.72); c.lineTo(x + s * 1.2, y - s * 1.75); c.lineTo(x + s * 0.9, y - s * 1.05); c.fill();
    [-0.7, -0.45, 0.45, 0.7].forEach((d, i) => { c.beginPath(); c.moveTo(x + d * s, y - s); c.lineTo(x + (d + 0.35 * turn(t, 16, i * 0.27)) * s, y + s * 0.15); c.stroke(); });
    c.beginPath(); c.roundRect(x - s * 0.3, y - s * 2.55, s * 0.55, s * 1.2, s * 0.2); c.fill(); c.beginPath(); c.arc(x, y - s * 2.85, s * 0.3, 0, TAU); c.fill(); c.fillRect(x - s * 0.55, y - s * 3.05, s * 1.1, s * 0.13);
    c.fillStyle = '#000'; c.fillRect(0, 0, w, h * 0.07); c.fillRect(0, h * 0.93, w, h * 0.07);
  }

  function road(c, w, h, t) {
    const u = h / 100, hz = h * 0.46, mid = w / 2 + turn(t, 1) * w * 0.04;
    c.fillStyle = fade(c, 0, 0, 0, hz, [[0, '#8fc9ec'], [1, '#e9f2ea']]); c.fillRect(0, 0, w, hz);
    c.fillStyle = '#9db7c9'; c.beginPath(); c.moveTo(0, hz); for (let i = 0; i <= 40; i++) c.lineTo(i * w / 40, hz - u * (7 + 6 * Math.sin(i * 0.7 + 1) + 3 * Math.sin(i * 1.9))); c.lineTo(w, hz); c.fill();
    c.fillStyle = '#5a9a57'; c.fillRect(0, hz, w, h - hz);
    const run = (t / LOOP) * 48;
    for (let y = Math.ceil(hz); y < h; y++) {
      const k = (y - hz) / (h - hz), z = 1 / (k + 0.04), odd = Math.floor(z * 1.6 + run) % 2 === 0, half = w * (0.03 + 0.47 * k), x = mid + (1 - k) * (1 - k) * turn(t, 1, 0.2) * w * 0.12;
      if (odd) { c.fillStyle = '#64a660'; c.fillRect(0, y, w, 1); }
      c.fillStyle = odd ? '#f4f4f4' : '#e0263c'; c.fillRect(x - half * 1.12, y, half * 2.24, 1);
      c.fillStyle = '#4a4b52'; c.fillRect(x - half, y, half * 2, 1);
      if (odd) { c.fillStyle = '#e9e9ea'; c.fillRect(x - half * 0.02, y, half * 0.04, 1); }
    }
    const car = (x, y, s, col, num) => {
      c.fillStyle = 'rgba(0,0,0,.3)'; c.beginPath(); c.ellipse(x, y + s * 0.5, s * 1.35, s * 0.16, 0, 0, TAU); c.fill();
      c.fillStyle = '#15151a'; c.beginPath(); c.roundRect(x - s * 1.25, y - s * 0.12, s * 0.5, s * 0.66, s * 0.12); c.roundRect(x + s * 0.75, y - s * 0.12, s * 0.5, s * 0.66, s * 0.12); c.fill();
      c.fillStyle = col; c.beginPath(); c.roundRect(x - s * 0.8, y - s * 0.25, s * 1.6, s * 0.6, s * 0.2); c.fill(); c.beginPath(); c.roundRect(x - s * 0.36, y - s * 0.62, s * 0.72, s * 0.6, s * 0.2); c.fill();
      c.fillStyle = '#15151a'; c.beginPath(); c.arc(x, y - s * 0.55, s * 0.2, 0, TAU); c.fill(); c.fillStyle = col; c.fillRect(x - s * 1.05, y - s * 0.95, s * 2.1, s * 0.22);
      c.fillStyle = '#fff'; c.font = `800 ${s * 0.4}px Inter, sans-serif`; c.textAlign = 'center'; c.textBaseline = 'middle'; c.fillText(num, x, y + s * 0.08); c.fillStyle = '#ff3b3b'; c.fillRect(x - s * 0.1, y + s * 0.24, s * 0.2, s * 0.08);
    };
    car(mid + turn(t, 1, 0.15) * w * 0.05, h * 0.57, u * 4.5, '#2f6fde', '7'); car(mid - w * 0.07 + turn(t, 2) * w * 0.03, h * 0.65, u * 7, '#f2b63a', '22'); car(mid + w * 0.08 + turn(t, 1, 0.4) * w * 0.06, h * 0.83, u * 13, '#e0263c', '41');
    c.fillStyle = 'rgba(17,16,21,.86)'; c.beginPath(); c.roundRect(u * 6, u * 6, u * 35, u * 8, u * 1.6); c.fill(); c.fillStyle = '#fff'; c.font = `700 ${u * 4}px Inter, sans-serif`; c.fillText('LAP 41 / 52', u * 23.5, u * 10.2);
  }
  root.Scenes = { LOOP, match, sea, hills, road };
})(typeof window === 'undefined' ? globalThis : window);
