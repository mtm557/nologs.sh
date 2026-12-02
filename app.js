{
const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
const picks = $$('.pick'), mx = $('#mx');
const calm = matchMedia('(prefers-reduced-motion: reduce)');

/* picks live only in the URL fragment (#use-max-chrome-gmail), which is never sent to a server */
function readHash() {
  const h = location.hash;
  if (!h.startsWith('#use')) return;
  const t = h.slice(5).split('-').filter(Boolean);
  mx.checked = t.includes('max');
  picks.forEach(p => { p.checked = t.includes(p.dataset.a) });
}
function writeHash() {
  const on = picks.filter(p => p.checked).map(p => p.dataset.a);
  const h = on.length || mx.checked ? '#use-' + [mx.checked && 'max', ...on].filter(Boolean).join('-') : location.pathname + location.search;
  history.replaceState(null, '', h);
}

/* the monologue answers back when you tick apps */
const M2 = $('#m2').textContent, M3 = $('#m3').textContent;
function narrate() {
  const on = picks.filter(p => p.checked);
  if (!on.length) { $('#m2').textContent = M2; $('#m3').textContent = M3; return }
  const list = a => a.length < 3 ? a.join(' and ') : a.slice(0, -1).join(', ') + ' and ' + a[a.length - 1];
  const names = on.map(p => p.dataset.n);
  $('#m2').textContent = 'You use ' + list(names) + '.';
  const by = {}, cap = t => t.charAt(0).toUpperCase() + t.slice(1);
  on.forEach(p => { const c = p.dataset.by; (by[c] = by[c] || []).push(p.dataset.s) });
  const bits = Object.keys(by).slice(0, 3).map(c => c + ' sees ' + [...new Set(by[c])].slice(0, 2).join(' and '));
  $('#m3').textContent = cap(bits.join('; ')) + (Object.keys(by).length > 3 ? '; and more' : '') + '. Hover any app name below for the full list, and here\u2019s what to switch to.';
}

/* CSS does the filtering; script only counts what is visible and hides empty groups */
function refresh() {
  let n = 0;
  const gs = $$('#list .grp');
  gs.forEach(g => g.hidden = false);
  gs.forEach(g => {
    const vis = [...g.querySelectorAll('.it:not(.nope)')].filter(it => it.getClientRects().length).length;
    n += vis;
    g.hidden = !vis && g.getClientRects().length > 0;
  });
  $('#n').textContent = n;
  $('#empty').hidden = n > 0;
  narrate();
}

picks.forEach(p => p.addEventListener('change', () => { mx.checked = false; writeHash(); refresh() }));
mx.addEventListener('change', () => { writeHash(); scrollTo({ top: 0, behavior: calm.matches ? 'auto' : 'smooth' }) });
$$('[name=cat],#f-open,#f-self,#f-free').forEach(i => i.addEventListener('change', () => {
  if (mx.checked) { mx.checked = false; writeHash() }
  refresh();
  if (i.name === 'cat') scrollTo({ top: 0 });
}));
$('#reset').addEventListener('click', () => {
  picks.forEach(p => p.checked = false);
  ['#f-open', '#f-self', '#f-free'].forEach(s => $(s).checked = false);
  mx.checked = false; $('#c-all').checked = true;
  writeHash(); refresh();
});

/* copy plan: whatever is on screen, as a checklist */
$('#copy').addEventListener('click', e => {
  const out = ['{{NAME}} plan', ''];
  if (mx.checked) {
    $$('#max .mxs').forEach(a => out.push('[ ] ' + a.querySelector('.io').textContent.trim() + ': ' + a.querySelector('h3').textContent));
  } else {
    $$('#list .grp:not([hidden])').forEach(g => {
      const its = [...g.querySelectorAll('.it:not(.nope)')].filter(it => it.getClientRects().length);
      if (!its.length) return;
      out.push(g.querySelector('h2 span').textContent);
      its.forEach(it => out.push('[ ] ' + it.querySelector('h3').textContent.trim()));
      out.push('');
    });
  }
  const b = e.currentTarget, done = t => { b.textContent = t; setTimeout(() => b.textContent = 'Copy plan', 1600) };
  (navigator.clipboard ? navigator.clipboard.writeText(out.join('\n').trim()) : Promise.reject()).then(() => done('Copied'), () => done('Copy failed'));
});

/* the logo always goes home, even from #use-... links */
$('.brand').addEventListener('click', e => {
  e.preventDefault();
  mx.checked = false;
  location.hash = 'switch';
  refresh();
  scrollTo({ top: 0, behavior: calm.matches ? 'auto' : 'smooth' });
});

/* receipts: measured in this browser, this visit */
function checks() {
  const r = performance.getEntriesByType('resource');
  const real = r.filter(x => !x.name.startsWith('data:'));
  const ext = real.filter(x => { try { return new URL(x.name, location.href).origin !== location.origin } catch { return true } });
  let st = 0; try { st = localStorage.length + sessionStorage.length } catch {}
  const set = (id, v) => { const el = $(id); el.textContent = v; el.classList.toggle('ok', v === 0 || (id === '#c-f' && v === 1)) };
  set('#c-f', 1 + real.length);
  set('#c-req', ext.length);
  set('#c-ck', document.cookie ? document.cookie.split(';').length : 0);
  set('#c-st', st);
  set('#c-sc', $$('script[src]').length);
}

addEventListener('hashchange', () => { if (location.hash.startsWith('#use')) { readHash(); refresh() } if (location.hash === '#receipts') checks() });
readHash(); refresh(); checks();
}

/* suggest-a-tool: fold the optional fields into the GitHub issue body */
const sgf = document.querySelector('.sgf');
if (sgf) sgf.addEventListener('submit', () => {
  const v = k => sgf.querySelector('[data-sg="' + k + '"]').value.trim();
  const body = sgf.querySelector('[name=body]');
  const head = [v('link') && 'Link: ' + v('link'), v('replaces') && 'Replaces: ' + v('replaces')].filter(Boolean).join('\n');
  if (head && !body.value.startsWith(head)) body.value = head + '\n\nWhy: ' + body.value;
});

/* hero: someone is watching from the window. Eyes follow the pointer; hover or tap closes the blinds. */
(function () {
  const cv = document.getElementById('eyes'); if (!cv) return;
  const box = cv.parentNode, x = cv.getContext('2d'), P = 5, calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
  let W = 40, H = 40, mx = .5, my = .5, blind = 0, want = 0, blink = 0, next = 120, lx = 0, ly = 0, seen = true;
  const cs = n => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
  function size() { const r = cv.getBoundingClientRect(); W = cv.width = Math.max(40, Math.floor(r.width / P)); H = cv.height = Math.max(40, Math.floor(r.height / P)); x.imageSmoothingEnabled = false }
  const R = (a, b, c, d, col) => { x.fillStyle = col; x.fillRect(Math.round(a), Math.round(b), Math.round(c), Math.round(d)) };
  function ell(cx, cy, rx, ry, col) { x.fillStyle = col; for (let j = -ry; j <= ry; j++) { const w = Math.round(rx * Math.sqrt(Math.max(0, 1 - j * j / (ry * ry + .01)))); x.fillRect(Math.round(cx - w), Math.round(cy + j), w * 2 + 1, 1) } }
  function frame() {
    if (!seen || !cv.getClientRects().length) return requestAnimationFrame(frame);
    const N = cs('--nt') === '1', ink = cs('--ink'), g = cs('--g'), dark = N ? '#020604' : '#1d1d1f';
    x.clearRect(0, 0, W, H);
    const ww = Math.min(Math.floor(W * .62), Math.floor((H - 14) * .72 / .86)), wh = Math.floor(ww * .86), wx = Math.floor((W - ww) / 2), wy = Math.floor((H - wh) / 2) + 5;
    x.fillStyle = N ? 'rgba(255,255,255,.035)' : 'rgba(0,0,0,.035)';
    for (let yy = 0; yy < H; yy += 4) for (let xx = ((yy / 4) % 2) * 4; xx < W; xx += 8) x.fillRect(xx, yy, 7, 1);
    R(wx, wy, ww, wh, N ? '#0b1a12' : '#dfe5e2');
    ell(wx + ww * .5, wy + wh * .35, ww * .42, wh * .38, N ? 'rgba(95,242,160,.10)' : 'rgba(31,157,92,.08)');
    x.save(); x.beginPath(); x.rect(wx, wy, ww, wh); x.clip();
    const hx = wx + ww / 2, hy = wy + wh * .74, hr = Math.floor(ww * .29);
    ell(hx, hy + hr * .15, hr, hr * 1.05, dark); R(hx - hr * 1.5, wy + wh * .86, hr * 3, wh * .2, dark);
    const ex = Math.floor(hr * .44), ey = hy - hr * .12, er = Math.max(4, Math.floor(hr * .3)), ery = Math.max(3, Math.floor(er * .78));
    const r = cv.getBoundingClientRect();
    const tx = Math.max(-1, Math.min(1, (mx * innerWidth - (r.left + r.width / 2)) / (r.width * .7)));
    const ty = Math.max(-1, Math.min(1, (my * innerHeight - (r.top + r.height / 2)) / (r.height * .7)));
    lx += (tx - lx) * .12; ly += (ty - ly) * .12;
    if (!calm && --next <= 0) { blink = 8; next = 140 + Math.random() * 220 }
    const lid = blink > 0 ? (blink > 4 ? (8 - blink) / 4 : blink / 4) : 0; if (blink > 0) blink--;
    [-1, 1].forEach(s => {
      const cx = hx + s * ex; ell(cx, ey, er, ery, '#f5f5f7');
      const pr = Math.max(2, Math.floor(er * .46)), px = cx + lx * (er - pr - .5), py = ey + ly * (ery - pr - .2);
      ell(px, py, pr, pr, '#111'); x.fillStyle = g; x.fillRect(Math.round(px), Math.round(py), 1, 1);
      x.fillStyle = '#f5f5f7'; x.fillRect(Math.round(px - pr + 1), Math.round(py - pr + 1), 1, 1);
      if (lid > 0) R(cx - er - 1, ey - ery - 1, er * 2 + 3, Math.ceil((ery * 2 + 2) * lid), dark);
    });
    x.restore();
    blind += (want - blind) * (calm ? 1 : .08); const bh = Math.round(wh * blind);
    for (let y = 0; y < bh; y += 3) { R(wx, wy + y, ww, 2, N ? '#d1d1d6' : '#f5f5f7'); R(wx, wy + y + 2, ww, 1, N ? '#8e8e93' : '#c7c7cc') }
    if (bh > 1) R(wx + ww / 2, wy + bh, 1, 3, ink);
    R(wx - 2, wy - 2, ww + 4, 2, ink); R(wx - 2, wy + wh, ww + 4, 2, ink); R(wx - 2, wy, 2, wh, ink); R(wx + ww, wy, 2, wh, ink);
    R(wx + ww / 2 - 1, wy, 2, wh, ink); R(wx, wy + wh / 2 - 1, ww, 2, ink); R(wx - 5, wy + wh + 2, ww + 10, 2, ink); R(wx - 4, wy - 4, ww + 8, 2, ink);
    requestAnimationFrame(frame);
  }
  addEventListener('pointermove', e => { mx = e.clientX / innerWidth; my = e.clientY / innerHeight });
  box.addEventListener('pointerenter', e => { if (e.pointerType === 'mouse') want = 1 });
  box.addEventListener('pointerleave', e => { if (e.pointerType === 'mouse') want = 0 });
  box.addEventListener('click', () => { want = want ? 0 : 1 });
  if ('IntersectionObserver' in window) new IntersectionObserver(es => { seen = es[0].isIntersecting }).observe(box);
  size(); addEventListener('resize', size); requestAnimationFrame(frame);
})();
