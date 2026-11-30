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
  const names = on.map(p => p.dataset.n.toLowerCase());
  const cos = [...new Set(on.map(p => p.dataset.by.toLowerCase()))];
  $('#m2').textContent = list(names) + '.';
  const by = {};
  on.forEach(p => { const c = p.dataset.by.toLowerCase(); (by[c] = by[c] || []).push(p.dataset.s) });
  const bits = cos.slice(0, 3).map(c => c + ' sees ' + [...new Set(by[c])].slice(0, 2).join(' and '));
  $('#m3').textContent = bits.join('; ') + (cos.length > 3 ? '; and more' : '') + '. hover any app name below for the full list. here\u2019s how we lock ' + (cos.length > 1 ? 'them' : 'it') + ' out.';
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
  const b = e.currentTarget, done = t => { b.textContent = t; setTimeout(() => b.textContent = 'copy plan', 1600) };
  (navigator.clipboard ? navigator.clipboard.writeText(out.join('\n').trim()) : Promise.reject()).then(() => done('copied'), () => done('copy failed'));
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
