'use strict';
const $ = s => document.querySelector(s), up = document.body.dataset.up, kind = document.body.dataset.kind;
const plain = s => s.toLowerCase().replace(/đ/g, 'd').replace(/ł/g, 'l').replace(/ø/g, 'o').replace(/ß/g, 'ss').replace(/ı/g, 'i').normalize('NFD').replace(/\p{M}/gu, '').replace(/['’‘ʻ`]|(?<=[\p{L}\p{N}])&(?=[\p{L}\p{N}])/gu, '');
const store = { get(k) { try { return localStorage.getItem(k); } catch { return null; } }, set(k, v) { try { localStorage.setItem(k, v); } catch { /* private window */ } } };
const el = (tag, props, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids); return e; };

/* The major: in the address (so a link can be shared), then the last one picked */
const pick = $('#major');
if (pick) {
  pick.parentElement.hidden = false;
  const want = new URLSearchParams(location.hash.slice(1)).get('major') ?? store.get('major') ?? '';
  if ([...pick.options].some(o => o.value === want)) pick.value = want;
}

/* School page and the any-school page: what fits the major goes on top */
if (kind === 'school' || kind === 'any') {
  const mine = $('#mine'), rows = [...document.querySelectorAll('#all .list > li')], homes = new Map(rows.map(r => [r, r.parentElement]));
  const order = new Map(rows.map((r, i) => [r, i]));
  let anyone = null, turn = 0;
  const show = async () => {
    const m = pick.value, name = pick.selectedOptions[0].text, now = ++turn;
    rows.sort((a, b) => order.get(a) - order.get(b)).forEach(r => homes.get(r).append(r));
    mine.replaceChildren();
    const fits = m ? rows.filter(r => r.dataset.m.split(' ').includes(m)) : [];
    if (m) {
      mine.append(el('h2', {}, 'For ', el('mark', {}, name)));
      if (fits.length) mine.append(el('ul', { className: 'list' }, ...fits));
      else mine.append(el('p', {}, kind === 'school' ? 'We found nothing at this school made just for this subject. Here is everything else.' : 'Nothing here is made just for this subject yet. Here is everything else.'));
    }
    document.querySelectorAll('#all section').forEach(s => { s.hidden = !s.querySelector('li'); });
    if (kind === 'any') {
      const pack = [...document.querySelectorAll('#pack li')], ok = pack.filter(r => !m || r.dataset.m.split(' ').includes(m));
      pack.forEach(r => { r.hidden = !ok.includes(r); });
      $('#fits').textContent = m ? `${ok.length || 'None'} of them fit${ok.length === 1 ? 's' : ''} ${name}. Pick “any subject” to see them all.` : '';
      if (ok.length && m) mine.append(el('p', {}, el('a', { href: '#pack' }, `${ok.length} more in the GitHub pack`)));
      return;
    }
    const box = $('#any');
    box.querySelectorAll('.more').forEach(x => x.remove());
    if (!m) return;
    try { anyone ??= await (await fetch(up + 'any.json')).json(); } catch { return; }
    if (now !== turn) return;
    const here = document.body.dataset.country, own = anyone.filter(o => !o.pack && o.m.includes(m) && (!o.c.length || o.c.includes(here))), pack = anyone.filter(o => o.pack && o.m.includes(m)).length;
    if (own.length) { const ul = el('ul', { className: 'list more' }); ul.innerHTML = own.map(o => o.html).join(''); box.append(ul); }
    if (pack) box.append(el('p', { className: 'more' }, `${pack} more tools for this subject come with one GitHub sign-up. `, el('a', { href: up + 'any.html#pack' }, 'See the pack')));
  };
  pick.addEventListener('change', () => {
    store.set('major', pick.value);
    history.replaceState(null, '', pick.value ? '#major=' + pick.value : location.pathname + location.search);
    show();
  });
  show();
  if (kind === 'school') store.set('school', JSON.stringify([location.pathname.split('/').slice(-2).join('/'), $('h1').textContent]));
}

/* Home page: find a school while typing */
if (kind === 'home') {
  const q = $('#q'), found = $('#found');
  let data = null, loading = null;
  const load = () => loading ??= fetch('schools.json').then(r => r.json()).then(j => {
    data = j.schools.map(([slug, c, name, local, nick, n, more]) => ({ url: `${c}/${slug}.html`, name, local, n, country: j.countries[c], nick: nick.split(' '), a: plain(name), words: plain(`${name} ${local} ${more} ${nick} ${j.countries[c]}`).split(/[^\p{L}\p{N}]+/u) }));
  }).catch(() => { loading = null; throw new Error('offline'); });
  const score = (s, t, parts, anywhere) => {
    if (!parts.every(p => s.words.some(w => w.startsWith(p) || (anywhere || /[^\u0000-\u024f]/.test(p)) && p.length > 1 && w.includes(p)))) return 0;
    return (s.nick.includes(t) ? 100 : 0) + (s.a === t ? 90 : s.a.startsWith(t) ? 60 : 0) + parts.filter(p => s.words.includes(p)).length * 10 + Math.min(s.n, 20) / 10 + 1;
  };
  const search = () => {
    const t = plain(q.value.trim()), all = t.split(/[^\p{L}\p{N}]+/u).filter(Boolean);
    const big = all.filter(p => !['of', 'the', 'and', 'at', 'in'].includes(p)), parts = big.length ? big : all;
    if (!parts.length || !data) return [];
    const best = anywhere => data.map(s => [score(s, t, parts, anywhere), s]).filter(x => x[0]).sort((a, b) => b[0] - a[0] || a[1].name.localeCompare(b[1].name)).map(x => x[1]);
    const hits = best(false);
    return hits.length ? hits : best(true);
  };
  const draw = async () => {
    if (!q.value.trim()) return found.replaceChildren();
    try { await load(); } catch { return found.replaceChildren(el('p', {}, 'The list of schools did not load. Check your connection and type again.')); }
    const hits = search();
    if (!q.value.trim()) return found.replaceChildren();
    if (!hits.length) return found.replaceChildren(el('p', {}, 'We do not have this school yet. ', el('a', { href: 'any.html', style: 'display:inline;padding:0;border:0;text-decoration:underline' }, 'See what is free at any school')));
    found.replaceChildren(...hits.slice(0, 8).map(s => el('a', { href: s.url }, el('b', {}, s.name), el('small', {}, `${s.local && s.local !== s.name ? s.local + ', ' : ''}${s.country}, ${s.n} thing${s.n === 1 ? '' : 's'}`))),
      ...(hits.length > 8 ? [el('p', {}, el('small', {}, `${hits.length - 8} more. Keep typing to narrow it down.`))] : []));
  };
  q.addEventListener('focus', () => load().catch(() => {}), { once: true });
  q.addEventListener('input', draw);
  $('#find').addEventListener('submit', async e => { e.preventDefault(); await draw(); found.querySelector('a')?.click(); });
  $('#find').addEventListener('keydown', e => {
    if (e.key !== 'ArrowDown' && e.key !== 'ArrowUp') return;
    const all = [q, ...found.querySelectorAll('a')], i = all.indexOf(document.activeElement), to = all[i + (e.key === 'ArrowDown' ? 1 : -1)];
    if (to) { e.preventDefault(); to.focus(); }
  });
  pick.addEventListener('change', () => store.set('major', pick.value));
  try { const [url, name] = JSON.parse(store.get('school')); if (/^[A-Z]{2}\/[a-z0-9-]+(\.html)?$/.test(url)) $('#last').append('Last time: ', el('a', { href: url }, name)); } catch { /* first visit */ }
  if (q.value) draw();
}
