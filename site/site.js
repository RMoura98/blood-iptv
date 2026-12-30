(() => {
  const $ = (s, el = document) => el.querySelector(s), $$ = (s, el = document) => [...el.querySelectorAll(s)];
  const REPO = 'https://github.com/RMoura98/blood-iptv', LATEST = REPO + '/releases/latest/download/', HERE = 'https://rmoura98.github.io/blood-iptv/';
  const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;

  // ---- Installing -----------------------------------------------------------------------------
  const systems = {
    mac: { cmd: `curl -fsSL ${HERE}mac.sh | bash`, hint: 'Paste it into Terminal. Needs Apple silicon and macOS 15 or newer.', label: 'Download for Mac', href: LATEST + 'Blood-IPTV-mac.zip', file: 'Blood-IPTV-mac.zip' },
    windows: { cmd: `irm ${HERE}windows.ps1 | iex`, sign: '>', hint: 'Paste it into PowerShell. Needs 64-bit Windows 10 or newer.', label: 'Download for Windows', href: LATEST + 'Blood-IPTV-windows.zip', file: 'Blood-IPTV-windows.zip' },
    linux: { cmd: 'curl -fsSL https://raw.githubusercontent.com/RMoura98/blood-iptv/main/install.sh | sh', hint: 'This is the server, for mpv, VLC and Kodi. The Linux app is still being made.', label: 'Download the Linux server', href: LATEST + 'blood-iptv-linux-x64.tar.gz', file: 'blood-iptv-linux-x64.tar.gz' },
  };
  // Takes over once a release has the Linux app in it.
  const linuxApp = { cmd: 'curl -fsSL https://raw.githubusercontent.com/RMoura98/blood-iptv/main/install-app.sh | sh', hint: 'Paste it into a terminal. Needs Ubuntu 24.04 or Debian 13, or newer.', label: 'Download for Linux', href: LATEST + 'Blood-IPTV-linux-x64.deb', file: 'Blood-IPTV-linux-x64.deb' };
  let release = null, os = 'mac', linux = 'server';
  function pick(next) {
    os = next; const s = systems[os];
    $$('[data-os]').forEach((b) => { const on = b.dataset.os === os; b.setAttribute('aria-selected', on); b.tabIndex = on ? 0 : -1; });
    $$('[data-for]').forEach((e) => { e.hidden = e.dataset.for !== os || (e.dataset.linux || linux) !== linux; });
    $('#cmd').textContent = s.cmd; $('.sign').textContent = s.sign || '$'; $('#hint').textContent = s.hint; $('#download').href = s.href; $('#download span').textContent = s.label;
    const size = release?.files?.[s.file]; $('#size').textContent = size ? `${(size / 1e6).toFixed(1)} MB download` : 'About 2 MB';
  }
  $$('[data-os]').forEach((b) => b.addEventListener('click', () => pick(b.dataset.os)));
  // Arrow keys move between tabs, as screen readers expect.
  $$('[role=tablist]').forEach((l) => l.addEventListener('keydown', (e) => { const d = { ArrowRight: 1, ArrowLeft: -1 }[e.key]; if (!d) return; const t = $$('[role=tab]', l), n = t[(t.indexOf(document.activeElement) + d + t.length) % t.length]; n.focus(); n.click(); e.preventDefault(); }));
  const agent = navigator.userAgent;
  pick(/Windows/.test(agent) ? 'windows' : /Linux|X11/.test(agent) && !/Android/.test(agent) ? 'linux' : 'mac');
  $('#copy').addEventListener('click', async () => {
    const label = $('#copy span');
    try { await navigator.clipboard.writeText($('#cmd').textContent); label.textContent = 'Copied'; } catch { getSelection().selectAllChildren($('#cmd')); label.textContent = 'Selected'; }
    setTimeout(() => { label.textContent = 'Copy'; }, 1800);
  });

  // ---- What the latest release has ------------------------------------------------------------
  const newer = (a, b) => { const x = a.split('.').map(Number), y = b.split('.').map(Number); for (let i = 0; i < 3; i++) if ((x[i] || 0) !== (y[i] || 0)) return (x[i] || 0) > (y[i] || 0); return true; };
  fetch('release.json').then((r) => r.json()).then((r) => {
    release = r;
    if (r.files[linuxApp.file]) { linux = 'app'; systems.linux = linuxApp; $('#onlinux').hidden = false; }
    $$('[data-version]').forEach((e) => { e.textContent = r.version; });
    $$('[data-since]').forEach((e) => { if (newer(r.version, e.dataset.since)) e.removeAttribute('data-since'); });
    $$('[data-until]').forEach((e) => { e.hidden = newer(r.version, e.dataset.until); });
    if (r.stars >= 10) { $('#stars').textContent = r.stars >= 1000 ? (r.stars / 1000).toFixed(1) + 'k' : r.stars; $('.stars').hidden = false; }
    pick(os);
  }).catch(() => {});

  // ---- Colours, scrolling, pictures -----------------------------------------------------------
  const root = document.documentElement;
  const mark = () => $$('[data-theme-set]').forEach((b) => b.setAttribute('aria-pressed', (root.dataset.theme || '') === b.dataset.themeSet));
  $$('[data-theme-set]').forEach((b) => b.addEventListener('click', () => { const v = b.dataset.themeSet; if (v) root.dataset.theme = v; else delete root.dataset.theme; try { v ? localStorage.theme = v : localStorage.removeItem('theme'); } catch {} mark(); })); mark();
  addEventListener('scroll', () => $('.totop').classList.toggle('in', scrollY > 700), { passive: true });
  const seen = new IntersectionObserver((all) => all.forEach((e) => { if (e.isIntersecting) { e.target.classList.add('in'); seen.unobserve(e.target); } }), { rootMargin: '0px 0px -8% 0px' });
  $$('main > section.wrap > *, .end > *').forEach((e) => { e.classList.add('see'); seen.observe(e); });
  const big = $('#big');
  $$('.gallery button').forEach((b) => b.addEventListener('click', () => { const i = $('img', b); $('img', big).src = i.src; $('img', big).alt = i.alt; $('p', big).textContent = $('span', b).textContent; big.showModal(); }));
  big.addEventListener('click', (e) => { if (e.target === big) big.close(); });

  // ---- The demo -------------------------------------------------------------------------------
  // Every picture of it is worked out from the feature and the seconds since it began.
  const { channels, films } = Pretend, one = channels[0];
  const app = $('.app'), side = $('#side'), ctx = $('#video').getContext('2d');
  const sections = (on) => `<div class="sections">${['TV', 'Movies', 'Series'].map((s) => `<span class="${s === on ? 'on' : ''}">${s}</span>`).join('')}</div>`;
  const top = (on, what) => sections(on) + `<div class="find">Search ${what}</div><div class="seg"><span class="on">All</span><span>Groups</span><span>Favourites</span></div>`;
  const list = (on) => top('TV', 'channels and programmes') + channels.map((c, i) => `<div class="ch ${i === on ? 'on' : ''}">${c.logo}<div><b>${c.name}</b><small>${c.shows[0]}</small></div><em>☆</em></div>`).join('');
  const guide = `<div class="head"><span class="chip">‹ Channels</span><b>${one.name}</b></div><div class="seg"><span class="on">Now and next</span><span>Earlier</span></div><div class="day">Today</div>` +
    ['19:00', '20:50', '21:20', '22:05', '23:05'].map((t, i) => `<div class="pg ${i ? '' : 'on'}"><time>${t}</time><b>${one.shows[i]}</b>${i ? '' : '<em>from start</em>'}</div>`).join('') + '<div class="day">Tomorrow</div>' + ['00:10', '02:00', '02:30', '03:15'].map((t, i) => `<div class="pg"><time>${t}</time><b>${one.shows[(i * 2 + 5) % 6]}</b></div>`).join('');
  const movies = top('Movies', 'movies') + films.map((f, i) => `<div class="pg ${i ? '' : 'on'}"><b>${f}</b><time>☆</time></div>`).join('');
  const clock = (s) => { s = Math.max(0, Math.floor(s)); const h = Math.floor(s / 3600), m = Math.floor(s / 60) % 60, z = String(s % 60).padStart(2, '0'); return h ? `${h}:${String(m).padStart(2, '0')}:${z}` : `${m}:${z}`; };
  const delay = (s) => 'Delay ' + (s < 60 ? `${Math.floor(s)} s` : clock(s));
  const at = (id, dx = 0.5) => () => { const e = typeof id === 'string' ? $(id) : id(); if (!e) return null; const a = app.getBoundingClientRect(), r = e.getBoundingClientRect(); return r.width ? [r.left - a.left + r.width * dx, r.top - a.top + r.height * 0.55] : null; };
  const button = (n) => () => $$('.keys svg')[n];
  const features = [
    { id: 'heal', name: 'Heals itself', icon: 'pulse', secs: 8, text: 'If a stream is cut, or freezes for 5 seconds, the next copy of the same channel takes over. You keep watching.',
      copies: ['4K', 'Full HD', 'HD', 'HD backup'],
      at: (t) => ({ side: list(0), delay: delay(7), pos: 0.97, quality: t < 3.3 ? 'Auto (4K)' : 'Auto (Full HD)', toast: t > 3.3 && t < 6.6 ? 'That stream died. Switched to another in Full HD.' : '', down: t > 2.4 ? [0] : [], up: t < 2.4 ? 0 : t > 3.3 ? 1 : -1 }) },
    { id: 'pause', name: 'Pause and rewind', icon: 'pausebtn', secs: 10, text: 'Pause any live channel, jump back 10 seconds, and return to live when you like. It keeps up to an hour while you watch.',
      at: (t) => { const paused = t > 1.6 && t < 4.6, held = Math.min(Math.max(t - 1.6, 0), 3), back = (t > 5.7) * 10 + (t > 6.4) * 10, live = t > 8.4; const behind = live ? 7 : 7 + held + back; return { side: list(0), paused, video: live ? t : t - held - back, delay: delay(behind), pos: live ? 0.97 : 0.97 - (held + back) * 0.012, live: behind < 9 }; },
      moves: [[0.6, at(button(1))], [5, at(button(0))], [7.4, at('#live')]], clicks: [1.6, 4.6, 5.7, 6.4, 8.4] },
    { id: 'rows', name: 'One row per channel', icon: 'rows', secs: 8, text: 'Your list says it five times. Blood IPTV says it once, and quality is a choice in the player.',
      copies: ['UK: Harbour Sports 1 4K', 'UK: Harbour Sports 1 FHD', 'HARBOUR SPORTS 1 HD', 'Harbour Sports 1 (Backup)'],
      at: (t) => { const open = t > 2 && t < 5; return { side: list(0), delay: delay(7), pos: 0.97, quality: t < 5 ? 'Auto (4K)' : 'HD', options: open ? ['Auto', '4K', 'Full HD', 'HD'] : null, up: t < 5 ? 0 : 2, down: [] }; },
      moves: [[0.8, at('#chips .q', 0.6)], [3.4, at('#chips .last', 0.6)]], clicks: [2, 5] },
    { id: 'guide', name: 'Guide', icon: 'guide', secs: 9, list: [1.5, 5.2], text: "See what's on now, next and earlier. Where your provider keeps an archive, start the programme from the beginning.",
      at: (t) => { const back = t > 4.6; return { side: t > 1.5 ? guide : list(0), delay: back ? delay(5298 - t) : delay(7), pos: back ? 0.012 + (t - 4.6) * 0.0015 : 0.97, live: !back, chips: t > 1.5 ? 'Hide guide' : 'Guide', video: back ? t + 5 : t }; },
      moves: [[0.4, at('#chips .g')], [2.8, at(() => $('#side .pg.on em'))]], clicks: [1.5, 4.6] },
    { id: 'films', name: 'Movies and series', icon: 'film', secs: 8, list: [0, 2.6], text: 'Films and episodes pick up where you left off, and the next episode follows by itself.',
      at: (t) => { const on = t > 2.4; return { side: on ? movies : movies.replace('pg on', 'pg'), scene: on ? 'hills' : 'match', title: on ? films[0] : one.name, show: on ? '' : one.shows[0], delay: on ? `${clock(2592 + t)} / 1:44:10` : delay(7), pos: on ? (2592 + t) / 6250 : 0.97, film: on, quality: on ? null : 'Auto (4K)' }; },
      moves: [[0.7, at(() => $$('#side .pg')[0], 0.35)]], clicks: [2.4] },
  ];
  const dock = $('#dock');
  dock.innerHTML = features.map((f) => `<button role="tab" aria-controls="caption" aria-label="${f.name}" title="${f.name}"><svg aria-hidden="true"><use href="#i-${f.icon}"/></svg><span>${f.name}</span><i></i></button>`).join('');
  const buttons = $$('button', dock), put = (el, html) => { if (el.dataset.now !== html) { el.dataset.now = html; el.innerHTML = html; } };
  let now = 0, began = 0, holding = false, visible = false;
  function choose(i, t) {
    now = i; began = t; const f = features[i];
    buttons.forEach((b, k) => { b.setAttribute('aria-selected', k === i); b.tabIndex = k === i ? 0 : -1; $('i', b).style.width = 0; });
    $('#caption h3').textContent = f.name; $('#caption p').textContent = f.text;
    $('#copies').innerHTML = (f.copies || []).map((c) => `<li>${c}</li>`).join('');
    $('#pointer').style.opacity = 0;
  }
  function paint(t) {
    const f = features[now], s = f.at(t);
    app.classList.toggle('list', !!f.list && t >= f.list[0] && t < f.list[1]);
    put(side, s.side); put($('#title'), s.title ?? one.name); put($('#show'), s.show ?? one.shows[0]);
    const chip = (x, k = '') => `<span class="chip ${k}">${x}</span>`;
    put($('#chips'), s.options ? s.options.map((o, i) => chip(o, i === 0 ? 'sel' : i === 3 ? 'last' : '')).join('') : s.film ? '' : chip('Watch from the start') + chip(s.chips || 'Guide', 'g') + chip('Quality: ' + (s.quality || 'Auto (4K)'), 'q last'));
    $('#playicon use').setAttribute('href', s.paused ? '#i-play' : '#i-pause');
    $('#fill').style.width = $('#knob').style.left = s.pos * 100 + '%';
    put($('#delay'), s.delay); $('#live').className = s.live === false || s.film ? 'off' : '';
    if (s.toast) $('#toast').textContent = s.toast; $('#toast').classList.toggle('in', !!s.toast);
    $$('#copies li').forEach((li, i) => { li.className = s.down?.includes(i) ? 'down' : s.up === i ? 'up' : ''; });
    ctx.save(); Scenes[s.scene || one.scene](ctx, 1280, 720, (s.video ?? t) + 24); ctx.restore();
    const p = $('#pointer'), move = (f.moves || []).filter(([m]) => t >= m).pop(), spot = move && move[1]();
    if (spot) { p.style.transform = `translate(${spot[0]}px, ${spot[1]}px)`; p.style.opacity = 1; } else p.style.opacity = 0;
    p.classList.toggle('press', (f.clicks || []).some((c) => t > c - 0.12 && t < c + 0.1));
    if (!calm) $('i', buttons[now]).style.width = holding ? '100%' : (t / f.secs) * 100 + '%';
  }
  // Someone who chooses a feature gets to stay on it; it just starts over.
  buttons.forEach((b, i) => b.addEventListener('click', () => { holding = true; choose(i, performance.now()); if (calm) paint(features[i].secs * 0.55); }));
  choose(0, performance.now());
  document.fonts.ready.then(() => paint(calm ? 4 : 0));
  if (!calm) {
    let last = 0, shownAt = began;
    const tick = (n) => {
      if (!visible) return;
      if (n - last > 30) { last = n; let t = (n - began) / 1000; if (t >= features[now].secs) { choose(holding ? now : (now + 1) % features.length, n); t = 0; } paint(Math.max(0, t)); }
      requestAnimationFrame(tick);
    };
    new IntersectionObserver(([e]) => { const was = visible; visible = e.isIntersecting; if (visible && !was) { began += performance.now() - shownAt; requestAnimationFrame(tick); } else if (!visible && was) shownAt = performance.now(); }).observe($('#stage'));
  }
})();
