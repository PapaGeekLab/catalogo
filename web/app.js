/* Catálogo: shows /api/catalog (built on the server, read-only).
   Plain JavaScript, no build step. Views are functions returning HTML; the router lives at the bottom. */
'use strict';

const $ = s => document.querySelector(s);
const view = $('#view');
let C = null;          // the catalogue
let INDEX = [];        // global search index
const PAGE = 300;      // rows shown before “Show more”

const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const norm = s => String(s ?? '').normalize('NFKD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim();
const nf = n => (n ?? 0).toLocaleString(UI === 'pt' ? 'pt-PT' : 'en-GB');
const enc = encodeURIComponent, dec = decodeURIComponent;
function size(o) {
  if (!o) return '';
  const u = ['B', 'KB', 'MB', 'GB', 'TB']; let i = 0;
  while (o >= 1024 && i < 4) { o /= 1024; i++; }
  const v = o >= 10 || i === 0 ? Math.round(o) : o.toFixed(1);
  return (UI === 'pt' ? String(v).replace('.', ',') : String(v)) + ' ' + u[i];
}
const V = () => C.video || {};
const movies = () => V().movies || [];
const shows = () => V().shows || [];
const myLangs = () => ((C.app || {}).languages || ['en']);
const GROUP = g => t('g_' + g) !== 'g_' + g ? t('g_' + g) : g;

/* ---------- loading ---------- */
async function load() {
  const r = await fetch('api/catalog', { cache: 'no-cache' });
  if (r.status === 503) { const s = await r.json().catch(() => ({})); throw Object.assign(new Error(s.error || 'building'), { building: !s.error }); }
  if (!r.ok) throw new Error('HTTP ' + r.status);
  C = await r.json();
  buildIndex();
  const d = new Date(C.generated);
  const locale = UI === 'pt' ? 'pt-PT' : 'en-GB';
  $('#footer-text').textContent = t('updated', { d: d.toLocaleDateString(locale), h: d.toLocaleTimeString(locale, { hour: '2-digit', minute: '2-digit' }) });
  document.title = (C.app && C.app.title) || 'Catálogo';
  $('#brand').textContent = (C.app && C.app.title) || 'Catálogo';
}

function buildIndex() {
  const I = [];
  movies().forEach((m, i) => I.push({ g: 'movies', t: m.t, x: m.a ? `${m.a} · ${m.lib}` : m.lib, h: `#/movie/${i}`, d: m.dup }));
  shows().forEach((s, i) => I.push({ g: 'shows', t: s.t, x: `${s.lib} · ${t('ep_short', { n: nf(s.neps) })}`, h: `#/show/${i}` }));
  (C.games || []).forEach(mk => mk.consoles.forEach(c => c.games.forEach(g => I.push({ g: 'games', t: g.t, x: c.name, h: `#/games/${enc(mk.maker)}/${enc(c.id)}?q=${enc(g.t)}`, d: g.dup }))));
  (C.books || []).forEach(b => b.groups.forEach(gr => gr.items.forEach(it => I.push({ g: b.kind, t: it.t, x: gr.name + (it.by ? ' · ' + it.by : ''), h: `#/books/${enc(b.kind)}/${enc(gr.name)}?q=${enc(it.t)}`, d: it.dup }))));
  (C.music || []).forEach((a, i) => { I.push({ g: 'music', t: a.t, x: t('albums_n', { n: a.albums.length }), h: `#/music/${i}` }); a.albums.forEach(al => I.push({ g: 'music', t: al.t, x: a.t, h: `#/music/${i}`, d: al.dup })); });
  (C.collections || []).forEach(c => c.groups.forEach(gr => gr.items.forEach(it => I.push({ g: c.name, t: it.t, x: gr.name, h: `#/collection/${enc(c.name)}/${enc(gr.name)}?q=${enc(it.t)}`, d: it.dup }))));
  I.forEach(e => e.n = norm(e.t + ' ' + (e.g === 'books' || e.g === 'audiobooks' ? e.x : '')));
  INDEX = I;
}

/* ---------- small building blocks ---------- */
function list(items, row, q = '', cls = 'list') {
  // renders the first PAGE rows, the rest on “Show more”
  const id = 'l' + Math.random().toString(36).slice(2, 8);
  setTimeout(() => {
    const ul = document.getElementById(id); if (!ul) return;
    let n = 0;
    const fill = () => {
      ul.insertAdjacentHTML('beforeend', items.slice(n, n + PAGE).map(row).join(''));
      n += PAGE;
      const b = ul.nextElementSibling; if (b) b.hidden = n >= items.length;
    };
    fill();
    ul.nextElementSibling?.addEventListener('click', fill);
  });
  if (!items.length) return `<p class="sub">${q ? t('nothing_for', { q: esc(q) }) : t('nothing_here')}</p>`;
  return `<ul class="${cls}" id="${id}"></ul><button class="more" hidden>${t('more')}</button>`;
}
const dupBadge = n => n ? `<span class="dup" title="${esc(t('appears', { n }))}">⚠ ${n}×</span>` : '';
const card = (href, title, sub, extra = '', cls = '') => `<a class="card${cls}" href="${href}"><b>${title}</b><span>${sub}</span>${extra}</a>`;
const bar = (have, tot) => tot ? `<span class="bar" title="${nf(have)} / ${nf(tot)}"><i style="width:${Math.min(100, Math.round(have * 100 / tot))}%"></i></span><span class="pct">${Math.round(have * 100 / tot)}%</span>` : '';
function localSearch(ph, q) { return `<input class="local" type="search" placeholder="${esc(ph)}" value="${esc(q)}" data-local aria-label="${esc(ph)}">`; }
function tabs(list, current, key = 'sub') {
  return `<div class="filters" role="group">${list.map(([k, n, dis]) => `<button class="filter" data-k="${key}" data-v="${esc(k)}" aria-pressed="${k === current}"${dis ? ` disabled title="${esc(dis)}"` : ''}>${esc(n)}</button>`).join('')}</div>`;
}

/* ---------- profiles (who is watching), quality badges, posters ---------- */
const profiles = () => V().profiles || [];
function profile() { const v = localStorage.getItem('catalogo-profile'); return v !== null && profiles()[+v] ? +v : null; }
function profilePicker() {
  if (!profiles().length) return '';
  const p = profile();
  return `<div class="filters" role="group" aria-label="${esc(t('who'))}"><span class="label">${t('who')}</span>
    <button class="filter" data-profile="" aria-pressed="${p === null}">${t('nobody')}</button>
    ${profiles().map((n, i) => `<button class="filter" data-profile="${i}" aria-pressed="${p === i}">${esc(n)}</button>`).join('')}</div>`;
}
function seen(x, p) {            // 2 = seen, 1 = started, 0 = no
  if (p === null || !x.v) return 0;
  if (Array.isArray(x.v)) return x.v.includes(p) ? 2 : 0;
  const n = x.v[p] || 0; return !n ? 0 : n >= (x.neps || 1) ? 2 : 1;
}
function badges(q, long) {
  if (!q) return '';
  const s = [];
  if (q.r) s.push(`<span class="badge${q.r === '4K' ? ' k4' : ''}">${q.r}</span>`);
  if (q.hdr) s.push('<span class="badge hdr">HDR</span>');
  if (q.sub) s.push(`<span class="badge sub" title="${esc(t('f_sub'))}">SUB</span>`);
  if (long) {
    if (q.au && q.au.length) s.push(`<span class="badge lang" title="${esc(t('k_audio'))}">🔊 ${q.au.map(c => esc(c.toUpperCase())).join(' · ')}</span>`);
    if (q.le && q.le.length) s.push(`<span class="badge lang" title="${esc(t('k_subs'))}">💬 ${q.le.map(c => esc(c.toUpperCase())).join(' · ')}</span>`);
  } else {
    const mine = (q.au || []).filter(a => myLangs().includes(a));
    if (mine.length) s.push(`<span class="badge mine" title="${esc(t('f_mine'))}">${esc(mine[0].toUpperCase())}</span>`);
  }
  return s.join('');
}
const coverSrc = x => x.cover ? 'covers/' + enc(x.cover) : '';
function jellyfinLink(x) {
  const j = V().jellyfin; if (!j || !j.url || !x.id) return '';
  return `<a class="button" href="${esc(j.url)}/web/#/details?id=${enc(x.id)}${j.server ? '&serverId=' + enc(j.server) : ''}" target="_blank" rel="noopener noreferrer">${t('open_jf')}</a>`;
}
function posterCard(x, href, extra) {
  const v = seen(x, profile());
  return `<li><a class="poster-card" href="${href}">
    <span class="img">${x.cover ? `<img src="${coverSrc(x)}" alt="" loading="lazy" decoding="async">` : `<span class="nocover">${esc(x.t)}</span>`}
      <span class="badges">${badges(x.q)}</span>${v === 2 ? `<span class="seen" title="✓">✓</span>` : v === 1 ? '<span class="seen half">◐</span>' : ''}${x.dup ? `<span class="dupmark" title="${esc(t('appears', { n: x.dup }))}">⚠</span>` : ''}</span>
    <b>${esc(x.t)}</b><span class="m">${extra}</span></a></li>`;
}
const QFILTERS = () => [['', t('f_all')], ['4k', t('f_4k')], ['sub', t('f_sub')], ['mine', t('f_mine')],
  ...(profiles().length ? [['unseen', t('f_unseen'), profile() === null ? t('pick_profile') : '']] : [])];
function passes(x, f) {
  const q = x.q || {};
  if (f === '4k') return q.r === '4K';
  if (f === 'sub') return !!q.sub;
  if (f === 'mine') return (q.au || []).some(a => myLangs().includes(a));
  if (f === 'unseen') return seen(x, profile()) < 2;
  if (f === 'missing') return x.miss && x.miss.length;
  return true;
}
const nMissing = s => (s.miss || []).reduce((a, x) => a + (x.all ? x.n : x.e.length), 0);

/* ---------- home ---------- */
function vHome() {
  const nGames = (C.games || []).reduce((s, mk) => s + mk.consoles.reduce((a, c) => a + c.games.length, 0), 0);
  const nBooks = (C.books || []).reduce((s, b) => s + b.groups.reduce((a, g) => a + g.items.length, 0), 0);
  const nAlb = (C.music || []).reduce((s, a) => s + a.albums.length, 0);
  const nEps = shows().reduce((a, s) => a + (s.neps || 0), 0);
  const sagaMovies = (V().sagas || []).reduce((a, s) => a + s.miss.length, 0);
  const showsMissing = shows().filter(s => s.miss && s.miss.length).length;
  const rooms = [];
  if (C.video) rooms.push(['#/video', '🎬', t('room_video'), t('room_video_s', { m: nf(movies().length), s: nf(shows().length) })]);
  if (C.games) rooms.push(['#/games', '🎮', t('room_games'), t('room_games_s', { n: nf(nGames) })]);
  if (C.books) rooms.push(['#/books', '📖', t('room_books'), t('room_books_s', { n: nf(nBooks) })]);
  if (C.music) rooms.push(['#/music', '🎵', t('room_music'), t('room_music_s', { a: nf(C.music.length), b: nf(nAlb) })]);
  (C.collections || []).forEach(c => rooms.push([`#/collection/${enc(c.name)}`, '🗂️', esc(c.name), t('room_col_s', { n: nf(c.groups.reduce((a, g) => a + g.items.length, 0)) })]));
  if (showsMissing || sagaMovies || (C.requests || []).length) rooms.push(['#/missing', '🧩', t('room_missing'), t('room_missing_s', { s: nf(showsMissing), f: nf(sagaMovies) })]);
  rooms.push(['#/new', '🆕', t('room_new'), newSummary()]);
  rooms.push(['#/store', '🛍️', t('room_store'), t('room_store_s')]);
  rooms.push(['#/dups', '⚠️', t('room_dups'), t('room_dups_s')]);
  rooms.push(['#/space', '💾', t('room_space'), t('room_space_s')]);
  rooms.push(['#/status', '⚙️', t('room_status'), t('room_status_s')]);
  const four = [[movies().length, t('n_movies'), C.video], [nEps, t('n_episodes'), C.video], [nGames, t('n_games'), C.games], [nBooks, t('n_books'), C.books]].filter(x => x[2]);
  const empty = !C.video && !C.games && !C.books && !C.music && !C.collections;
  return `
    <div class="hero"><img src="hero.svg" alt=""></div>
    <div class="welcome"><h1>${t('home_title')}</h1><p>${t('home_sub')}</p></div>
    ${(C.app || {}).demo ? `<p class="notice demo">${t('demo_banner')}</p>` : ''}
    ${empty ? `<p class="notice">${t('no_source')}</p>` : ''}
    ${four.length ? `<div class="four">${four.map(([n, l]) => `<div><b>${nf(n)}</b><span>${l}</span></div>`).join('')}</div>` : ''}
    ${newTop()}
    <nav class="rooms" aria-label="Catálogo">
      ${rooms.map(([h, i, b, s]) => `<a class="room" href="${h}"><span class="ico" aria-hidden="true">${i}</span><b>${b}</b><span>${esc(s)}</span></a>`).join('')}
    </nav>`;
}

/* ---------- new / gone ---------- */
function groupNews(L) {
  const out = [], byShow = {};
  L.forEach(n => {
    if (n.g === 'shows') { const k = n.d + n.h; if (!byShow[k]) { byShow[k] = n; out.push(n); } }
    else out.push(n);
  });
  return out;
}
const newRow = n => `<li><a class="t" href="${esc(n.h)}">${esc(n.t)}</a><span class="m">${esc(GROUP(n.g))} · ${esc(n.x)}</span></li>`;
const weekAgo = () => new Date(Date.now() - 7 * 864e5).toISOString().slice(0, 10);
function newSummary() { const n = groupNews((C.news || []).filter(x => x.d >= weekAgo())).length; return n ? t('new_week', { n: nf(n) }) : t('new_none'); }
function newTop() {
  const L = groupNews((C.news || []).filter(x => x.d >= weekAgo())).slice(0, 5);
  return L.length ? `<div class="news"><p class="section">${t('new_top')}</p><ul class="list">${L.map(newRow).join('')}</ul><a class="more-link" href="#/new">${t('see_all')}</a></div>` : '';
}
const dayName = d => new Date(d + 'T12:00:00').toLocaleDateString(UI === 'pt' ? 'pt-PT' : 'en-GB', { weekday: 'long', day: 'numeric', month: 'long' });
function vNew() {
  const days = {}; groupNews(C.news || []).forEach(n => (days[n.d] ||= []).push(n));
  const nG = (C.gone || []).length;
  return `<h1 class="title">${t('new_title')}</h1><p class="sub">${t('new_sub')}</p>
    ${Object.keys(days).length ? Object.entries(days).map(([d, v]) => `<p class="group-title">${esc(dayName(d))} · ${nf(v.length)}</p><ul class="list">${v.map(newRow).join('')}</ul>`).join('') : `<p class="sub">${t('new_empty')}</p>`}
    <p class="sub spaced"><a href="#/gone">${t('gone_link')}${nG ? ' (' + nf(nG) + ')' : ''}</a></p>`;
}
function vGone() {
  const L = (C.gone || []).slice().reverse();
  return `<h1 class="title">${t('gone_title')}</h1><p class="sub">${t('gone_sub')}</p>
    ${list(L, n => n.g === 'warning' ? `<li><span class="t">⚠ ${esc(t('gone_warning', { n: n.t }))}</span><span class="m">${esc(n.d)}</span></li>`
      : `<li><span class="t">${esc(n.t)}</span><span class="m">${esc(GROUP(n.g))} · ${esc(n.x)} · ${esc(n.d)}</span></li>`)}`;
}

/* ---------- movies & TV ---------- */
const libs = () => V().libraries || [];
function vVideo() {
  const sm = shows().filter(s => s.miss && s.miss.length).length;
  const ns = movies().filter(notMine).length + shows().filter(notMine).length;
  return `<h1 class="title">${t('room_video')}</h1><p class="sub">${t('video_sub')}</p>
    <div class="grid">${libs().map((l, i) => card(`#/lib/${i}`, `${l.type === 'movies' ? '🎬' : '📺'} ${esc(l.name)}`, t(l.type === 'movies' ? 'libs_movies' : 'libs_shows', { n: nf(l.count) }))).join('')}
    ${sm || (V().sagas || []).length ? card('#/missing', t('card_missing'), t('card_missing_s', { s: nf(sm), g: nf((V().sagas || []).length) })) : ''}
    ${card('#/subs', t('card_subs'), t('card_subs_s', { n: nf(ns) }))}
    ${card('#/space', t('card_space'), t('card_space_s'))}</div>`;
}
function vLibrary(idx, q, f) {
  const l = libs()[+idx]; if (!l) return vVideo();
  const qn = norm(q), isM = l.type === 'movies';
  const all = (isM ? movies() : shows()).map((x, i) => ({ ...x, i })).filter(x => x.lib === l.name);
  const fl = all.filter(x => (!qn || norm(x.t).includes(qn)) && passes(x, f));
  return `<h1 class="title">${isM ? '🎬' : '📺'} ${esc(l.name)}</h1>
    <p class="sub">${t('n_titles', { n: nf(all.length) })}${fl.length !== all.length ? ' ' + t('showing', { n: nf(fl.length) }) : ''}</p>
    ${profilePicker()}
    ${tabs(isM ? QFILTERS() : [...QFILTERS(), ['missing', t('f_missing')]], f, 'f')}
    ${localSearch(isM ? t('find_movie') : t('find_show'), q)}
    ${list(fl, x => posterCard(x, isM ? `#/movie/${x.i}` : `#/show/${x.i}`, isM ? (x.a || '') : `${t('ep_short', { n: nf(x.neps) })}${nMissing(x) ? ' · ' + t('missing_n', { n: nf(nMissing(x)) }) : ''}`), q, 'posters')}`;
}
const RES = { '4K': 4, '1080p': 3, '720p': 2, 'SD': 1 };
const best = L => L.slice().sort((a, b) => ((RES[(b.q || {}).r] || 0) - (RES[(a.q || {}).r] || 0)) || ((b.size || 0) - (a.size || 0)))[0];
function idCard(m) {
  const q = m.q || {}, l = a => (a || []).map(langName).join(', ') || '—';
  const rows = [[t('k_image'), (q.r || '?') + (q.hdr ? ' · HDR' : '')], [t('k_audio'), l(q.au)], [t('k_subs'), l(q.le)], [t('k_year'), m.a || '—'],
    [t('k_rating'), m.rating || '—'], [t('k_size'), size(m.size) || '—'], [t('k_library'), m.lib || '—']];
  return `<div class="idcard"><p class="section">${t('id_card')}</p><dl>${rows.map(([k, v]) => `<dt>${esc(k)}</dt><dd>${esc(v)}</dd>`).join('')}</dl>
    ${m.tmdb ? `<a class="more-link" href="https://www.themoviedb.org/movie/${enc(m.tmdb)}" target="_blank" rel="noopener noreferrer">${t('tmdb')}</a>` : ''}</div>`;
}
function seenLine(x) {
  const P = profiles(); if (!P.length) return '';
  const by = (x.v || []).map(i => P[i]).filter(Boolean);
  const rest = P.filter(n => !by.includes(n));
  return `<p class="sub">${by.length ? t('seen_by', { p: by.map(esc).join(', ') }) : t('seen_nobody')}${by.length && rest.length ? ' ' + t('unseen_by', { p: rest.map(esc).join(', ') }) : ''}</p>`;
}
function vMovie(i) {
  const m = movies()[+i]; if (!m) return `<p class="sub">${t('not_found')}</p>`;
  const same = m.dup ? movies().filter(x => (m.tmdb && x.tmdb === m.tmdb) || (!m.tmdb && norm(x.t) === norm(m.t) && x.a === m.a)) : [];
  let copies = `<p class="sub">${t('one_copy')}</p>`;
  if (same.length > 1) {
    const b = best(same);
    copies = `<p class="notice">${t('copies', { n: same.length })}</p><ul class="list">${same.map(x => `<li><span class="t">${x === b ? '⭐ ' : ''}${esc(x.lib)}</span><span class="m">${esc((x.q || {}).r || '?')} · ${size(x.size)}${x === b ? ' · ' + t('best_copy') : ''}</span></li>`).join('')}</ul><p class="sub">${t('best_note')}</p>`;
  }
  return `<div class="head">${m.cover ? `<img class="poster" src="${coverSrc(m)}" alt="">` : ''}<div>
    <h1 class="title">${esc(m.t)}</h1><p class="sub">${m.a || ''} · ${esc(m.lib)}</p>
    <p class="badges big">${badges(m.q, true)}</p>${seenLine(m)}${jellyfinLink(m)}</div></div>
    <div class="sheet">${idCard(m)}${copies}</div>`;
}
function vShow(i) {
  const s = shows()[+i]; if (!s) return `<p class="sub">${t('not_found')}</p>`;
  const P = profiles(), tot = s.neps || 0, missing = s.sonarr ? nMissing(s) : null;
  const prog = P.map((n, k) => [n, (s.v || {})[k] || 0]).filter(([, v]) => v);
  const st = s.status === 'ended' ? t('ended') : s.status === 'continuing' ? t('continuing') : '';
  const seasons = (s.seasons || []).map(x => {
    if (!s.sonarr) return `<div class="season-row full"><b>${t('season', { s: x.s })}</b><span>${t('ep_short', { n: nf(x.have) })}</span></div>`;
    const fx = (s.miss || []).find(y => y.s === x.s);
    const cls = x.f ? (x.f === x.n ? 'empty' : 'partial') : 'full';
    const txt = x.f ? (x.f === x.n ? t('season_none', { n: nf(x.n) }) : t('season_part', { h: nf(x.n - x.f), n: nf(x.n), f: nf(x.f) })) : t('season_full', { n: nf(x.n) });
    return `<div class="season-row ${cls}"><b>${t('season', { s: x.s })}</b><span>${txt}</span>${fx && !fx.all ? `<em>${t('missing_list', { e: fx.e.map(e => 'E' + String(e).padStart(2, '0')).join(', ') })}</em>` : ''}</div>`;
  }).join('');
  return `<div class="head">${s.cover ? `<img class="poster" src="${coverSrc(s)}" alt="">` : ''}<div>
    <h1 class="title">${esc(s.t)}</h1><p class="sub">${esc(s.lib)}${s.a ? ' · ' + s.a : ''}${st ? ' · ' + st : ''}</p>
    <p class="badges big">${badges(s.q, true)}</p>
    ${P.length ? (prog.length ? `<div class="progress">${prog.map(([n, v]) => `<div><span>${esc(n)}</span><i><em style="width:${Math.min(100, Math.round(v * 100 / (tot || 1)))}%"></em></i><span>${nf(Math.min(v, tot))} / ${nf(tot)}</span></div>`).join('')}</div>` : `<p class="sub">${t('nobody_started')}</p>`) : ''}
    ${jellyfinLink(s)}</div></div>
    <div class="sheet">
      <div class="numbers"><div><b>${nf(tot)}</b><span>${t('eps_have')}</span></div>
        ${s.sonarr ? `<div><b>${nf((s.seasons || []).reduce((a, x) => a + x.n, 0))}</b><span>${t('eps_official')}</span></div><div><b>${nf(missing)}</b><span>${t('eps_missing')}</span></div>` : ''}
        <div><b>${size(s.size) || '—'}</b><span>${t('size')}</span></div></div>
      ${seasons ? `<div class="seasons"><p class="section">${t('seasons_state')}${s.sonarr && !missing ? t('complete_show') : ''}</p>${seasons}</div>` : ''}
      <p class="sub">${s.sonarr ? (missing ? t('just_info') : '') : t('no_sonarr')}</p>
    </div>`;
}
/* not in my languages: audio exists, none of it and no subtitle in my languages */
const notMine = x => x.q && (x.q.au || []).length && !(x.q.au || []).some(a => myLangs().includes(a)) && !(x.q.le || []).some(a => myLangs().includes(a));
function vSubs(sub) {
  const M = movies().map((x, i) => ({ ...x, i, k: 'movie' })).filter(notMine);
  const S = shows().map((x, i) => ({ ...x, i, k: 'show' })).filter(notMine);
  const L = sub === 'shows' ? S : M;
  return `<h1 class="title">${t('subs_title')}</h1><p class="sub">${t('subs_sub', { l: esc(myLangs().map(langName).join(', ')) })}</p>
    ${tabs([['', t('tab_movies', { n: nf(M.length) })], ['shows', t('tab_shows', { n: nf(S.length) })]], sub)}
    ${list(L, x => `<li><a class="t" href="#/${x.k}/${x.i}">${esc(x.t)}</a><span class="m">🔊 ${esc((x.q.au || []).join(' · ').toUpperCase())}${(x.q.le || []).length ? ' · 💬 ' + esc(x.q.le.join(' · ').toUpperCase()) : ' · ' + t('no_subs')}</span></li>`)}`;
}

/* ---------- missing: incomplete seasons, sagas, almost complete, requests ---------- */
const marks = () => { try { return JSON.parse(localStorage.getItem('catalogo-marks') || '{}'); } catch { return {}; } };
function mark(k, v) { const m = marks(); m[k] === v ? delete m[k] : (m[k] = v); localStorage.setItem('catalogo-marks', JSON.stringify(m)); }
function markButtons(k) {
  const v = marks()[k];
  return `<span class="marks"><button class="mark-bt" data-mark="${esc(k)}" data-mv="buy" aria-pressed="${v === 'buy'}">${t('m_buy')}</button><button class="mark-bt" data-mark="${esc(k)}" data-mv="have" aria-pressed="${v === 'have'}">${t('m_have')}</button></span>`;
}
const passMark = (k, f) => { const v = marks()[k]; return f === 'buy' ? v === 'buy' : f === 'have' ? v === 'have' : v !== 'have'; };
const sagas = () => V().sagas || [];
function almost() {
  const mk = marks(), L = [];
  shows().forEach((s, i) => (s.seasons || []).filter(x => x.f && x.f <= 2).forEach(x => { const k = `e:${s.t}:${x.s}`; if (mk[k] !== 'have') L.push({ k, t: `${s.t} · ${t('season', { s: x.s })}`, x: t('missing_of', { f: x.f, n: x.n }), h: `#/show/${i}`, w: x.f * 100 - x.n }); }));
  sagas().filter(g => g.miss.length === 1).forEach(g => { const x = g.miss[0], k = 'f:' + x.tmdb; if (mk[k] !== 'have') L.push({ k, t: x.t + (x.a ? ` (${x.a})` : ''), x: t('closes_saga', { s: g.t, h: g.have.length }), h: '#/missing?sub=sagas', w: 100 - g.have.length }); });
  return L.sort((a, b) => a.w - b.w);
}
function vAlmost() {
  const L = almost(), row = x => `<li><a class="t" href="${x.h}">${esc(x.t)}</a><span class="m">${esc(x.x)}</span>${markButtons(x.k)}</li>`;
  return `<p class="sub">${t('soon_sub', { n: nf(L.length) })}</p>
    <ul class="list">${L.slice(0, 5).map(row).join('') || `<li><span class="t">${t('soon_none')}</span></li>`}</ul>
    ${L.length > 5 ? `<details><summary class="more-link">${t('soon_more', { n: nf(L.length - 5) })}</summary><ul class="list">${L.slice(5).map(row).join('')}</ul></details>` : ''}`;
}
function vRequests() {
  return `<p class="sub">${t('req_sub')}</p>${list(C.requests || [], x => `<li><span class="t">${x.type === 'movie' ? '🎬' : '📺'} ${esc(x.t)}${x.a ? ' (' + esc(x.a) + ')' : ''}</span><span class="m">${t(x.status === 'pending' ? 'st_pending' : 'st_processing')}${x.by ? ' · ' + t('req_by', { p: esc(x.by) }) : ''}${x.d ? ' · ' + esc(x.d) : ''}</span></li>`)}`;
}
function missingText(onlyBuy) {
  const mk = marks(), L = [];
  shows().forEach(s => (s.seasons || []).filter(x => x.f).forEach(x => { const k = `e:${s.t}:${x.s}`; if (onlyBuy ? mk[k] === 'buy' : mk[k] !== 'have') L.push(`• ${s.t} · ${t('seasons_n', { s: x.s, f: x.f, n: x.n })}`); }));
  sagas().forEach(g => g.miss.forEach(x => { const k = 'f:' + x.tmdb; if (onlyBuy ? mk[k] === 'buy' : mk[k] !== 'have') L.push(`• ${x.t}${x.a ? ' (' + x.a + ')' : ''} · ${t('saga_line', { s: g.t })}`); }));
  return (onlyBuy ? t('m_buy') : t('m_missing')) + ` · ${(C.app || {}).title || 'Catálogo'} · ${new Date().toLocaleDateString(UI === 'pt' ? 'pt-PT' : 'en-GB')}\n` + L.join('\n');
}
async function share(onlyBuy) {
  const txt = missingText(onlyBuy);
  try { if (navigator.share) { await navigator.share({ text: txt }); return; } } catch { return; }
  try { await navigator.clipboard.writeText(txt); alert(t('list_copied')); } catch { prompt(t('copy_list'), txt); }
}
function vMissing(sub, f, q) {
  const qn = norm(q);
  const sm = shows().map((s, i) => ({ ...s, i })).filter(s => s.miss && s.miss.length);
  const nFilms = sagas().reduce((a, s) => a + s.miss.length, 0);
  const T = [['', t('tab_eps', { n: nf(sm.length) })], ['sagas', t('tab_sagas', { n: nf(nFilms) })], ['soon', t('tab_soon')]];
  if (C.requests) T.push(['requests', t('tab_req', { n: nf(C.requests.length) })]);
  let html = `<h1 class="title">${t('missing_title')}</h1><p class="sub">${t('missing_sub')}</p>${tabs(T, sub)}`;
  if (sub === 'requests') return html + vRequests();
  html += `${tabs([['', t('m_missing')], ['buy', t('m_buy')], ['have', t('m_have')]], f, 'f')}
    <div class="filters share"><button class="filter" data-share="buy">${t('share_buy')}</button><button class="filter" data-share="all">${t('share_all')}</button><button class="filter" data-print>${t('print')}</button></div>`;
  if (sub === 'soon') return html + vAlmost();
  html += localSearch(sub === 'sagas' ? t('find_saga') : t('find_show'), q);
  if (sub === 'sagas') {
    const fl = sagas().map(s => ({ ...s, miss: s.miss.filter(x => passMark('f:' + x.tmdb, f)) }))
      .filter(s => s.miss.length && (!qn || norm(s.t).includes(qn) || s.miss.some(x => norm(x.t).includes(qn)) || s.have.some(x => norm(x.t).includes(qn))));
    return html + (fl.length ? fl.map(s => `<div class="saga"><p class="section">🎬 ${esc(s.t)} <span class="m">${t('saga_have', { h: nf(s.have.length), f: nf(s.miss.length) })}</span>${bar(s.have.length, s.have.length + s.miss.length)}</p>
      <ul class="list">${s.have.map(x => `<li class="have"><span class="t">✅ ${x.i !== undefined ? `<a href="#/movie/${x.i}">${esc(x.t)}</a>` : esc(x.t)}</span><span class="m">${x.a || ''}</span></li>`).join('')}
      ${s.miss.map(x => `<li><span class="t">❌ ${esc(x.t)}</span><span class="m">${x.a || ''}</span>${markButtons('f:' + x.tmdb)}</li>`).join('')}</ul></div>`).join('')
      : `<p class="sub">${f ? t('nothing_marked') : t('no_sagas')}</p>`);
  }
  const groups = {};
  sm.forEach(s => {
    const ts = (s.seasons || []).filter(x => x.f && passMark(`e:${s.t}:${x.s}`, f));
    if (ts.length && (!qn || norm(s.t).includes(qn))) (groups[s.lib] ||= []).push({ ...s, ts });
  });
  const ks = Object.keys(groups);
  return html + (ks.length ? ks.map(g => `<p class="group-title">${esc(g)} · ${nf(groups[g].length)}</p>
    <ul class="list">${groups[g].sort((a, b) => nMissing(a) - nMissing(b)).map(s => { const tot = (s.seasons || []).reduce((a, x) => a + x.n, 0), mi = (s.seasons || []).reduce((a, x) => a + x.f, 0);
      return `<li class="show-missing"><a class="t" href="#/show/${s.i}">${esc(s.t)}</a><span class="m">${t('missing_n', { n: nf(s.ts.reduce((a, x) => a + x.f, 0)) })}</span>${bar(tot - mi, tot)}
      <div class="seasons-list">${s.ts.map(x => `<div class="season-mini"><span>${t('season', { s: x.s })} · ${x.f === x.n ? t('whole') : t('missing_of', { f: x.f, n: x.n })}</span>${markButtons(`e:${s.t}:${x.s}`)}</div>`).join('')}</div></li>`; }).join('')}</ul>`).join('')
    : `<p class="sub">${f ? t('nothing_marked') : t('all_complete')}</p>`);
}

/* ---------- games ---------- */
const ICONS = { Sony: '🎮', Nintendo: '🍄', Sega: '🦔', SNK: '🕹️', Microsoft: '🟩', Arcade: '👾', Atari: '🚀', NEC: '💿', PC: '🖥️', Computers: '⌨️', Other: '🎲' };
function vGames() {
  const nc = (C.games || []).reduce((a, mk) => a + mk.consoles.reduce((b, c) => b + c.games.filter(g => g.nocover).length, 0), 0);
  return `<h1 class="title">${t('room_games')}</h1><p class="sub">${t('games_sub')}</p>
    <div class="grid">${(C.games || []).map(mk => card(`#/games/${enc(mk.maker)}`, `${ICONS[mk.maker] || '🎮'} ${esc(mk.maker)}`, t('games_n', { n: nf(mk.consoles.reduce((a, c) => a + c.games.length, 0)), c: mk.consoles.length }))).join('')}
    ${nc ? card('#/nocover', t('no_cover'), nf(nc)) : ''}</div>`;
}
function vMaker(name) {
  const mk = (C.games || []).find(x => x.maker === name); if (!mk) return vGames();
  return `<h1 class="title">${ICONS[mk.maker] || '🎮'} ${esc(mk.maker)}</h1><p class="sub">${t('pick_console')}</p>
    <div class="grid">${mk.consoles.map(c => { const d = c.games.filter(g => g.dup).length;
      return card(`#/games/${enc(mk.maker)}/${enc(c.id)}`, esc(c.name), c.games.length ? t('room_games_s', { n: nf(c.games.length) }) : t('nothing_yet'), d ? `<em>${t('repeated', { n: nf(d) })}</em>` : '', c.games.length ? '' : ' empty'); }).join('')}</div>`;
}
const region = g => { const m = String(g).match(/\(([^)]*)\)/g) || []; return m.map(x => x.slice(1, -1)).join(', ') || t('no_region'); };
function regionRank(g) {
  const r = region(g), mine = myLangs()[0];
  const local = { pt: /portugal|brazil|brasil/i, fr: /france/i, es: /spain|espa/i, de: /germany/i, it: /italy/i, ja: /japan/i }[mine];
  const order = [local, /europe|\beu\b|\(e\)/i, /world/i, /usa|\bus\b|\(u\)/i, /japan|\bjp?\b/i].filter(Boolean);
  const i = order.findIndex(x => x.test(r));
  return (i < 0 ? 9 : i) + (/rev|beta|proto|demo|hack|sample/i.test(r) ? 5 : 0);
}
function versions(L) {
  const g = {}; L.forEach(x => (g[norm(String(x.t).replace(/\[.*?\]|\(.*?\)/g, ' '))] ||= []).push(x));
  const groups = Object.values(g).filter(v => v.length > 1).sort((a, b) => norm(a[0].t).localeCompare(norm(b[0].t)));
  if (!groups.length) return `<p class="sub">${t('no_dups')}</p>`;
  return `<p class="sub">${t('versions_sub', { n: nf(groups.length) })}</p>` + groups.map(v => {
    const b = v.slice().sort((x, y) => regionRank(x.t) - regionRank(y.t))[0];
    return `<div class="saga"><p class="section">🎮 ${esc(String(b.t).replace(/\s*[\[(].*$/, ''))} <span class="m">${t('versions', { n: v.length })}</span></p><ul class="list">${v.map(x => `<li><span class="t">${x === b ? '⭐ ' : ''}${esc(region(x.t))}</span><span class="m">${size(x.size)}</span></li>`).join('')}</ul></div>`;
  }).join('');
}
function vConsole(maker, id, q, sub) {
  const mk = (C.games || []).find(x => x.maker === maker); const c = mk && mk.consoles.find(x => x.id === id);
  if (!c) return vGames();
  const qn = norm(q), fl = c.games.filter(g => (!qn || norm(g.t).includes(qn)) && (sub !== 'dups' || g.dup) && (sub !== 'nocover' || g.nocover));
  const T = [['', t('all_games')], ['dups', t('only_dups')]];
  if (c.games.some(g => g.nocover)) T.push(['nocover', t('no_cover')]);
  return `<h1 class="title">${esc(c.name)}</h1><p class="sub">${t('room_games_s', { n: nf(c.games.length) })} · ${size(c.games.reduce((a, g) => a + (g.size || 0), 0))}</p>
    ${tabs(T, sub)}${localSearch(t('find_game'), q)}
    ${sub === 'dups' ? versions(fl) : list(fl, g => `<li><span class="t">${esc(g.t)}</span>${dupBadge(g.dup)}${g.nocover ? ' <span class="m">🖼️</span>' : ''}<span class="m">${size(g.size)}</span></li>`, q)}`;
}
function vNoCover() {
  const L = [];
  (C.games || []).forEach(mk => mk.consoles.forEach(c => c.games.filter(g => g.nocover).forEach(g => L.push({ ...g, c: c.name, h: `#/games/${enc(mk.maker)}/${enc(c.id)}?sub=nocover` }))));
  return `<h1 class="title">${t('no_cover')}</h1><p class="sub">${t('nocover_sub', { n: nf(L.length) })}</p>${list(L, g => `<li><a class="t" href="${g.h}">${esc(g.t)}</a><span class="m">${esc(g.c)}</span></li>`)}`;
}

/* ---------- reading ---------- */
const kindName = k => t('kind_' + k) !== 'kind_' + k ? t('kind_' + k) : k;
const KIND_ICO = { books: '📚', comics: '💥', manga: '🌸', audiobooks: '🎧' };
function pairs() {
  const strip = s => norm(String(s).replace(/\(.*?\)|\[.*?\]/g, ' ')).slice(0, 40);
  const audio = new Map(), L = [];
  (C.books || []).filter(b => b.kind === 'audiobooks').forEach(b => b.groups.forEach(g => g.items.forEach(it => { const k = strip(it.t); if (k.length > 3) audio.set(k, it.t); })));
  (C.books || []).filter(b => b.kind !== 'audiobooks').forEach(b => b.groups.forEach(g => g.items.forEach(it => { if (audio.has(strip(it.t))) L.push({ t: it.t, x: `${kindName(b.kind)} · ${g.name}` }); })));
  return L;
}
function vBooks() {
  const p = pairs().length;
  return `<h1 class="title">${t('room_books')}</h1><p class="sub">${t('books_sub')}</p>
    <div class="grid">${(C.books || []).map(b => card(`#/books/${enc(b.kind)}`, `${KIND_ICO[b.kind] || '📖'} ${esc(kindName(b.kind))}`, nf(b.groups.reduce((a, g) => a + g.items.length, 0)))).join('')}
    ${p ? card('#/pairs', t('pairs'), t('pairs_s', { n: nf(p) })) : ''}</div>`;
}
function vKind(kind) {
  const b = (C.books || []).find(x => x.kind === kind); if (!b) return vBooks();
  if (b.groups.length === 1) return vShelf(kind, b.groups[0].name, '');
  return `<h1 class="title">${KIND_ICO[kind] || '📖'} ${esc(kindName(kind))}</h1><p class="sub">${t('pick_group')}</p>
    <div class="grid">${b.groups.map(g => card(`#/books/${enc(kind)}/${enc(g.name)}`, esc(g.name), nf(g.items.length))).join('')}</div>`;
}
function vShelf(kind, gname, q) {
  const b = (C.books || []).find(x => x.kind === kind); const g = b && b.groups.find(x => x.name === gname);
  if (!g) return vBooks();
  const qn = norm(q), fl = g.items.filter(i => !qn || norm(i.t + ' ' + (i.by || '')).includes(qn));
  return `<h1 class="title">${esc(kindName(kind))}${b.groups.length > 1 ? ' · ' + esc(g.name) : ''}</h1><p class="sub">${t('n_titles', { n: nf(g.items.length) })}</p>
    ${localSearch(t('find'), q)}
    ${list(fl, i => `<li><span class="t">${esc(i.t)}${i.by ? ` <span class="m">· ${esc(i.by)}</span>` : ''}</span>${dupBadge(i.dup)}<span class="m">${size(i.size)}</span></li>`, q)}`;
}
function vPairs() {
  const L = pairs();
  return `<h1 class="title">${t('pairs')}</h1><p class="sub">${t('pairs_sub', { n: nf(L.length) })}</p>${list(L, x => `<li><span class="t">${esc(x.t)}</span><span class="m">${esc(x.x)}</span></li>`)}`;
}

/* ---------- music ---------- */
function vMusic(q) {
  const qn = norm(q);
  const fl = (C.music || []).map((a, i) => ({ ...a, i })).filter(a => !qn || norm(a.t).includes(qn) || a.albums.some(al => norm(al.t).includes(qn)));
  return `<h1 class="title">${t('room_music')}</h1><p class="sub">${t('music_sub', { n: nf((C.music || []).length) })} <a href="#/albums">${t('small_albums')}</a></p>
    ${localSearch(t('find_artist'), q)}
    ${list(fl, a => `<li><a class="t" href="#/music/${a.i}">${esc(a.t)}</a>${dupBadge(a.albums.filter(x => x.dup).length)}<span class="m">${t('albums_n', { n: a.albums.length })}</span></li>`, q)}`;
}
function vArtist(i) {
  const a = (C.music || [])[+i]; if (!a) return vMusic('');
  return `<h1 class="title">${esc(a.t)}</h1><p class="sub">${t('albums_n', { n: a.albums.length })}</p>
    ${list(a.albums, al => `<li><span class="t">${esc(al.t)}</span>${dupBadge(al.dup)}<span class="m">${al.a ? al.a + ' · ' : ''}${t('tracks', { n: al.n })}</span></li>`)}`;
}
function vSmallAlbums() {
  const L = [];
  (C.music || []).forEach((a, i) => a.albums.filter(al => al.n > 0 && al.n <= 3).forEach(al => L.push({ t: al.t, x: `${a.t} · ${t('tracks', { n: al.n })}`, h: `#/music/${i}` })));
  return `<h1 class="title">${t('small_albums')}</h1><p class="sub">${t('small_sub', { n: nf(L.length) })}</p>${list(L, x => `<li><a class="t" href="${x.h}">${esc(x.t)}</a><span class="m">${esc(x.x)}</span></li>`)}`;
}

/* ---------- collections (plain folders) ---------- */
function vCollection(name, gname, q) {
  const c = (C.collections || []).find(x => x.name === name); if (!c) return vHome();
  const g = gname && c.groups.find(x => x.name === gname);
  if (!g) {
    if (c.groups.length === 1) return vCollection(name, c.groups[0].name, q);
    return `<h1 class="title">🗂️ ${esc(c.name)}</h1><div class="grid">${c.groups.map(x => card(`#/collection/${enc(c.name)}/${enc(x.name)}`, esc(x.name), nf(x.items.length), '', x.items.length ? '' : ' empty')).join('')}</div>`;
  }
  const qn = norm(q), fl = g.items.filter(i => !qn || norm(i.t).includes(qn));
  return `<h1 class="title">${esc(g.name)}</h1><p class="sub">${t('col_sub', { n: nf(g.items.length) })}</p>${localSearch(t('find'), q)}
    ${list(fl, i => `<li><span class="t">${esc(i.t)}</span>${dupBadge(i.dup)}<span class="m">${i.n > 1 ? t('files', { n: nf(i.n) }) + ' · ' : ''}${size(i.size)}</span></li>`, q)}`;
}

/* ---------- duplicates, store mode, search, space, status ---------- */
function vDups() {
  const d = INDEX.filter(e => e.d), groups = {};
  d.forEach(e => (groups[e.g] ||= []).push(e));
  return `<h1 class="title">${t('dups_title')}</h1><p class="sub">${t('dups_sub', { n: nf(d.length) })}</p>
    ${Object.entries(groups).map(([g, v]) => `<p class="group-title">${esc(GROUP(g))} · ${nf(v.length)}</p>${list(v, e => `<li><a class="t" href="${e.h}">${esc(e.t)}</a>${dupBadge(e.d)}<span class="m">${esc(e.x)}</span></li>`)}`).join('')}`;
}
function find(q) { const qn = norm(q), words = qn.split(' ').filter(Boolean); return qn.length < 2 ? null : INDEX.filter(e => words.every(w => e.n.includes(w))); }
function vStore(q) {
  const r = find(q);
  return `<div class="store"><h1 class="title">${t('store_title')}</h1><p class="sub">${t('store_sub')}</p>${localSearch(t('store_ph'), q)}
    ${!r ? '' : r.length ? `<p class="answer yes">${t('yes_have')}</p><ul class="list">${r.slice(0, 8).map(e => `<li><a class="t" href="${e.h}">${esc(e.t)}</a><span class="m">${esc(GROUP(e.g))} · ${esc(e.x)}</span></li>`).join('')}</ul>` : `<p class="answer no">${t('no_have')}</p>`}</div>`;
}
function vSearch(q) {
  const r = find(q);
  if (!r) return `<h1 class="title">${t('search')}</h1><p class="sub">${t('search_min')}</p>`;
  const groups = {}; r.forEach(e => (groups[e.g] ||= []).push(e));
  return `<h1 class="title">${r.length ? t('search_title_yes') : t('search_title_no')}</h1>
    <p class="sub">${r.length ? t('search_n', { n: nf(r.length), q: esc(q) }) : t('search_none', { q: esc(q) })}</p>
    ${Object.entries(groups).map(([g, v]) => `<p class="group-title">${esc(GROUP(g))} · ${nf(v.length)}</p>${list(v, e => `<li><a class="t" href="${e.h}">${esc(e.t)}</a>${dupBadge(e.d)}<span class="m">${esc(e.x)}</span></li>`)}`).join('')}`;
}
function vSpace() {
  const rows = [], sum = (L, k = 'size') => L.reduce((a, x) => a + (x[k] || 0), 0);
  libs().forEach(l => rows.push([(l.type === 'movies' ? '🎬 ' : '📺 ') + l.name, sum((l.type === 'movies' ? movies() : shows()).filter(x => x.lib === l.name))]));
  (C.games || []).forEach(mk => rows.push(['🎮 ' + mk.maker, mk.consoles.reduce((a, c) => a + sum(c.games), 0)]));
  (C.books || []).forEach(b => rows.push([(KIND_ICO[b.kind] || '📖') + ' ' + kindName(b.kind), b.groups.reduce((a, g) => a + sum(g.items), 0)]));
  (C.collections || []).forEach(c => rows.push(['🗂️ ' + c.name, c.groups.reduce((a, g) => a + sum(g.items), 0)]));
  const L = rows.filter(([, o]) => o).sort((a, b) => b[1] - a[1]), max = L.length ? L[0][1] : 1, tot = L.reduce((a, [, o]) => a + o, 0);
  return `<h1 class="title">${t('space_title')}</h1><p class="sub">${t('space_sub', { t: size(tot) || '0' })}</p>
    <div class="space">${L.map(([n, o]) => `<div><span>${esc(n)}</span><i><em style="width:${Math.max(1, Math.round(o * 100 / max))}%"></em></i><b>${size(o)}</b></div>`).join('')}</div>`;
}
const SOURCE_NAMES = { jellyfin: 'Jellyfin', sonarr: 'Sonarr', radarr: 'Radarr', seerr: 'Seerr / Jellyseerr', romm: 'RomM', roms_dir: 'ROM folder',
  kavita: 'Kavita', audiobookshelf: 'Audiobookshelf', navidrome: 'Navidrome', folders: 'Folders' };
let STATUS = null;
function vStatus() {
  const src = C.sources || {}, en = (STATUS || {}).enabled || {};
  const names = [...new Set([...Object.keys(SOURCE_NAMES).filter(k => k !== 'folders'), ...Object.keys(src)])];
  const row = n => {
    const s = src[n], label = SOURCE_NAMES[n] || n.replace(/^folder:/, '🗂️ ');
    const txt = s ? (s.ok ? t('st_ok', { n: nf(s.items), ms: nf(s.ms) }) : t('st_err', { e: esc(s.error) }) + (s.stale ? t('st_stale') : '')) : t('st_off');
    return `<li class="${s ? (s.ok ? 'ok' : 'err') : 'off'}"><span class="t">${esc(label)}</span><span class="m">${txt}</span></li>`;
  };
  return `<h1 class="title">${t('status_title')}</h1><p class="sub">${t('status_sub')}</p>
    <ul class="list status">${names.filter(n => src[n] || en[n] !== undefined).map(row).join('')}</ul>
    <p class="sub spaced">${t('refresh_hint', { h: nf((C.app || {}).refresh_hours || 6) })}</p>
    ${(C.app || {}).demo ? '' : `<button class="button" id="refresh">${t('refresh')}</button>`}`;
}

/* ---------- router ---------- */
function route() {
  const [h, qs] = location.hash.replace(/^#/, '').split('?');
  const p = new URLSearchParams(qs || '');
  return { parts: h.split('/').filter(Boolean).map(dec), q: p.get('q') || '', sub: p.get('sub') || '', f: p.get('f') || '' };
}
function render(listOnly) {
  if (!C) return;
  const { parts: [a, b, c], q, sub, f } = route();
  const caret = document.activeElement?.matches?.('[data-local]') ? document.activeElement.selectionStart : null;
  const V_ = {
    video: () => vVideo(), lib: () => vLibrary(b, q, f), movie: () => vMovie(b), show: () => vShow(b), subs: () => vSubs(sub),
    missing: () => vMissing(sub, f, q), games: () => c ? vConsole(b, c, q, sub) : b ? vMaker(b) : vGames(), nocover: () => vNoCover(),
    books: () => c ? vShelf(b, c, q) : b ? vKind(b) : vBooks(), pairs: () => vPairs(), music: () => b ? vArtist(b) : vMusic(q),
    albums: () => vSmallAlbums(), collection: () => vCollection(b, c, q), dups: () => vDups(), new: () => vNew(), gone: () => vGone(),
    store: () => vStore(q), search: () => vSearch(q), space: () => vSpace(), status: () => vStatus(),
  };
  view.innerHTML = (V_[a] || vHome)();
  $('#back').hidden = !a;
  wire();
  if (listOnly && caret !== null) { const i = view.querySelector('[data-local]'); if (i) { i.focus(); i.setSelectionRange(caret, caret); } }
  else if (!listOnly) { window.scrollTo(0, 0); view.focus({ preventScroll: true }); }
  if (a !== 'search') $('#search').value = '';
}
function setParam(k, v) {
  const [base, qs] = location.hash.split('?'); const p = new URLSearchParams(qs || '');
  v ? p.set(k, v) : p.delete(k);
  location.hash = (base || '#/') + (p.toString() ? '?' + p : '');
}
function wire() {
  const i = view.querySelector('[data-local]');
  if (i) i.addEventListener('input', () => {
    const [base, qs] = location.hash.split('?'); const p = new URLSearchParams(qs || '');
    i.value ? p.set('q', i.value) : p.delete('q');
    history.replaceState(null, '', base + (p.toString() ? '?' + p : ''));
    clearTimeout(i._t); i._t = setTimeout(() => render(true), 160);
  });
  view.querySelectorAll('[data-k]').forEach(bt => bt.addEventListener('click', () => setParam(bt.dataset.k, bt.dataset.v)));
  view.querySelectorAll('[data-share]').forEach(bt => bt.addEventListener('click', () => share(bt.dataset.share === 'buy')));
  view.querySelectorAll('[data-print]').forEach(bt => bt.addEventListener('click', () => window.print()));
  view.querySelectorAll('[data-mark]').forEach(bt => bt.addEventListener('click', ev => { ev.preventDefault(); mark(bt.dataset.mark, bt.dataset.mv); render(true); }));
  view.querySelectorAll('[data-profile]').forEach(bt => bt.addEventListener('click', () => {
    bt.dataset.profile === '' ? localStorage.removeItem('catalogo-profile') : localStorage.setItem('catalogo-profile', bt.dataset.profile);
    render(true);
  }));
  const r = $('#refresh');
  if (r) r.addEventListener('click', async () => {
    r.disabled = true; r.textContent = t('refreshing');
    await fetch('api/refresh', { method: 'POST', headers: { 'X-Catalogo': '1' } }).catch(() => {});
    waitForNewCatalog();
  });
}
async function waitForNewCatalog() {
  for (let k = 0; k < 120; k++) {
    await new Promise(res => setTimeout(res, 5000));
    try { const s = await (await fetch('api/status', { cache: 'no-store' })).json(); if (!s.building) break; } catch { /* keep waiting */ }
  }
  await load().catch(() => {});
  render(false);
}
function languagePicker() {
  const sel = $('#lang');
  sel.innerHTML = Object.entries(LANGS).map(([k, n]) => `<option value="${k}"${k === UI ? ' selected' : ''}>${n}</option>`).join('');
  sel.setAttribute('aria-label', t('language'));
  sel.addEventListener('change', () => { localStorage.setItem('catalogo-lang', sel.value); location.reload(); });
}
function staticTexts() {
  document.documentElement.lang = UI;
  $('#search').placeholder = t('search'); $('#search').setAttribute('aria-label', t('search'));
  $('#back').setAttribute('aria-label', t('back'));
}

$('#back').addEventListener('click', () => history.length > 1 ? history.back() : (location.hash = '#/'));
$('#search').addEventListener('input', e => {
  clearTimeout(e.target._t);
  e.target._t = setTimeout(() => {
    const v = e.target.value.trim(), h = '#/search?q=' + enc(v);
    if (location.hash.startsWith('#/search')) { history.replaceState(null, '', h); render(true); e.target.focus(); }
    else if (v) location.hash = h;
  }, 220);
});
window.addEventListener('hashchange', () => render(false));

staticTexts();
languagePicker();
fetch('api/status', { cache: 'no-store' }).then(r => r.json()).then(s => { STATUS = s; }).catch(() => {});
(async function start() {
  try { await load(); render(false); }
  catch (err) {
    if (err.building) { view.innerHTML = `<h1 class="title">⏳</h1><p class="sub">${t('building')}</p>`; setTimeout(start, 5000); return; }
    view.innerHTML = `<h1 class="title">${t('oops')}</h1><p class="notice">${t('cant_read', { e: esc(err.message) })}</p>`;
  }
})();
if ('serviceWorker' in navigator && (location.protocol === 'https:' || location.hostname === 'localhost')) navigator.serviceWorker.register('sw.js').catch(() => {});
