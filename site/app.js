// quant-ph Navigator: one page, no framework, no build step.
// Everything the reader sees is derived from the URL, so any view can be shared.

const FACETS = ['regime', 'layer', 'nature', 'research_area', 'application_area', 'impact_field'];
const LISTING = { label: 'Listing', values: [{ id: 'new', label: 'New submission' }, { id: 'cross', label: 'Cross-list' }] };
const VIEWS = [['summaries', 'Summaries'], ['facts', 'Key facts'], ['shortlist', 'Shortlist']];
const PROFILE_KEY = 'qpn.profile.v1';
const PAGE_SIZE = 50;

const main = document.getElementById('main');
const tipBox = document.getElementById('tip');
let META = null;
let renderRun = 0;
let refocus = null;
let profileOpen = null;
const facetClosed = new Set(['impact_field']);
let filtersOpen = false;
const cache = new Map();

// ---------- small helpers ----------
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
// Case, accents and hyphens are ignored when matching: "magic state" finds "Magic-state".
const fold = (s) => String(s ?? '').normalize('NFD').replace(/\p{M}/gu, '').toLowerCase().replace(/[-\u2010-\u2015]/g, ' ');
const plural = (n, one, many) => `${n} ${n === 1 ? one : many || one + 's'}`;
const fmtDate = (d, opts) => new Intl.DateTimeFormat('en-GB', { timeZone: 'UTC', ...opts }).format(new Date(d + 'T00:00:00Z'));
const longDate = (d) => fmtDate(d, { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' });
const shortDate = (d) => fmtDate(d, { weekday: 'short', day: 'numeric', month: 'short' });
const facetDef = (f) => (f === 'listing' ? LISTING : META.taxonomy.facets[f]);
const valueDef = (f, v) => facetDef(f).values.find((x) => x.id === v);
const valueLabel = (f, v) => valueDef(f, v)?.label ?? v;
const tagsOf = (p, f) => (f === 'listing' ? [p.cross ? 'cross' : 'new'] : [].concat(p.tags[f] ?? []));

const SYMBOLS = { alpha: 'α', beta: 'β', gamma: 'γ', delta: 'δ', epsilon: 'ε', varepsilon: 'ε', zeta: 'ζ', eta: 'η', theta: 'θ', kappa: 'κ', lambda: 'λ', mu: 'μ', nu: 'ν', xi: 'ξ', pi: 'π', rho: 'ρ', sigma: 'σ', tau: 'τ', phi: 'φ', varphi: 'φ', chi: 'χ', psi: 'ψ', omega: 'ω', Gamma: 'Γ', Delta: 'Δ', Theta: 'Θ', Lambda: 'Λ', Pi: 'Π', Sigma: 'Σ', Phi: 'Φ', Psi: 'Ψ', Omega: 'Ω', times: '×', otimes: '⊗', oplus: '⊕', leq: '≤', le: '≤', geq: '≥', ge: '≥', sim: '∼', approx: '≈', infty: '∞', pm: '±', cdot: '·', dagger: '†', ell: 'ℓ', hbar: 'ħ', to: '→', rightarrow: '→', sqrt: '√', neq: '≠', langle: '⟨', rangle: '⟩', mathbb: '', mathcal: '', mathrm: '', mathsf: '', mathbf: '', mathit: '', text: '', textrm: '', rm: '', bf: '', left: '', right: '', ',': ' ' };
// Light formatting of the TeX fragments arXiv titles and abstracts contain; not a TeX engine.
function tex(s) {
  return esc(s).replace(/\$([^$]+)\$/g, (_, body) => {
    const b = body
      .replace(/\\([A-Za-z]+|,)\s?/g, (m, name) => (name in SYMBOLS ? SYMBOLS[name] : m))
      .replace(/\^\{([^{}]*)\}|\^([A-Za-z0-9+\-*])/g, (_m, a, c) => `<sup>${a ?? c}</sup>`)
      .replace(/_\{([^{}]*)\}|_([A-Za-z0-9+\-*])/g, (_m, a, c) => `<sub>${a ?? c}</sub>`)
      .replace(/[{}]/g, '');
    return `<span class="tex">${b}</span>`;
  });
}
// Escape text and mark the search terms in it (skipped when folding changes the length).
function mark(text, terms) {
  const src = String(text ?? '');
  const low = fold(src);
  if (!terms?.length || low.length !== src.length) return tex(src);
  const spans = [];
  for (const t of terms) {
    for (let i = low.indexOf(t); i !== -1; i = low.indexOf(t, i + t.length)) spans.push([i, i + t.length]);
  }
  if (!spans.length) return tex(src);
  spans.sort((a, b) => a[0] - b[0]);
  let out = '';
  let at = 0;
  for (const [a, b] of spans) {
    if (a < at) continue;
    out += esc(src.slice(at, a)) + '<mark>' + esc(src.slice(a, b)) + '</mark>';
    at = b;
  }
  return out + esc(src.slice(at));
}

async function load(path) {
  if (!cache.has(path)) {
    const url = `data/${path}${META ? '?v=' + encodeURIComponent(META.build) : ''}`;
    cache.set(path, fetch(url, META ? undefined : { cache: 'no-cache' }).then((r) => {
      if (!r.ok) throw new Error(`${path}: ${r.status}`);
      return r.json();
    }).catch((e) => { cache.delete(path); throw e; }));
  }
  return cache.get(path);
}

// ---------- URL state ----------
const PARAM_ORDER = ['paper', 'page', 'q', 'day', 'view', 'facet', 'mode', 'as', ...FACETS, 'listing', 'n'];
function readState() {
  const p = new URLSearchParams(location.search);
  const sel = {};
  for (const f of [...FACETS, 'listing']) {
    const known = new Set(facetDef(f).values.map((v) => v.id));
    const picked = (p.get(f) || '').split(',').filter((v) => known.has(v));
    if (picked.length) sel[f] = new Set(picked);
  }
  return {
    paper: p.get('paper'), page: p.get('page'), q: (p.get('q') || '').trim(), day: p.get('day'),
    view: VIEWS.some(([v]) => v === p.get('view')) ? p.get('view') : 'summaries',
    facet: FACETS.includes(p.get('facet')) ? p.get('facet') : 'research_area',
    mode: p.get('mode') === 'share' ? 'share' : 'count', as: p.get('as') === 'table' ? 'table' : 'charts',
    n: Math.max(PAGE_SIZE, parseInt(p.get('n'), 10) || 0), sel,
  };
}
// Link to the current view with some parameters changed; null or an empty list removes one.
function href(changes, fresh = false) {
  const now = fresh ? {} : Object.fromEntries(new URLSearchParams(location.search));
  const next = { ...now, ...changes };
  const parts = [];
  for (const k of PARAM_ORDER) {
    let v = next[k];
    if (Array.isArray(v)) v = v.join(',');
    if (v === null || v === undefined || v === '') continue;
    parts.push(`${k}=${encodeURIComponent(v).replace(/%2C/g, ',')}`);
  }
  return parts.length ? '?' + parts.join('&') : './';
}
const paperHref = (id) => href({ paper: id }, true);
const searchHref = (q) => href({ q }, true);
function toggleHref(st, f, v) {
  const set = new Set(st.sel[f] || []);
  set.has(v) ? set.delete(v) : set.add(v);
  const order = facetDef(f).values.map((x) => x.id).filter((x) => set.has(x));
  return href({ [f]: order, n: null });
}
function go(url, keepScroll = false) {
  history.pushState(null, '', url);
  render(keepScroll);
}

// ---------- filters ----------
function matches(p, sel, skip) {
  for (const f in sel) {
    if (f === skip) continue;
    if (!tagsOf(p, f).some((v) => sel[f].has(v))) return false;
  }
  return true;
}
function filtersHtml(papers, st) {
  let html = '';
  for (const f of [...FACETS, 'listing']) {
    const def = facetDef(f);
    const pool = papers.filter((p) => matches(p, st.sel, f));
    const counts = {};
    for (const p of pool) for (const v of tagsOf(p, f)) counts[v] = (counts[v] || 0) + 1;
    const picked = st.sel[f] || new Set();
    const rows = def.values.map((v) => {
      const n = counts[v.id] || 0;
      const on = picked.has(v.id);
      return `<label class="${n || on ? '' : 'zero'}" title="${esc(v.definition || '')}">
        <input type="checkbox" data-facet="${f}" data-value="${v.id}" data-key="f:${f}:${v.id}" ${on ? 'checked' : ''}>
        <span>${esc(v.label)}</span><span class="n">${n}</span></label>`;
    }).join('');
    html += `<details class="facet" data-facet="${f}" ${facetClosed.has(f) && !picked.size ? '' : 'open'}>
      <summary><span class="dot" style="--c:var(--f-${f})"></span>${esc(def.label)}${picked.size ? ` (${picked.size})` : ''}</summary>${rows}</details>`;
  }
  return `<aside class="filters ${filtersOpen ? 'open' : ''}" aria-label="Filters">${html}</aside>`;
}
function activeFiltersHtml(st) {
  const chips = [];
  for (const f in st.sel) {
    for (const v of st.sel[f]) {
      chips.push(`<a class="x" href="${toggleHref(st, f, v)}" data-keep title="Remove this filter">${esc(facetDef(f).label)}: ${esc(valueLabel(f, v))}</a>`);
    }
  }
  if (!chips.length) return '';
  const clear = Object.fromEntries([...FACETS, 'listing', 'n'].map((f) => [f, null]));
  return `<p class="active-filters">${chips.join('')}<a href="${href(clear)}" data-keep>Clear all</a></p>`;
}

// ---------- paper pieces ----------
function tagChips(p, st) {
  const out = [];
  for (const f of FACETS) {
    for (const v of tagsOf(p, f)) {
      if (f === 'regime' && v === 'not-applicable') continue;
      if (f === 'layer' && v === 'neither') continue;
      const def = valueDef(f, v);
      const unsure = p.conf && p.conf[f] === 'low';
      const title = `${facetDef(f).label}: ${def?.definition || v}${unsure ? ' (the model marked this tag as low confidence)' : ''}`;
      const body = `<span class="dot" style="--c:var(--f-${f})"></span>${esc(def?.label || v)}${unsure ? ' ?' : ''}`;
      out.push(st
        ? `<a class="tag ${unsure ? 'unsure' : ''}" href="${href({ [f]: v, n: null })}" data-keep title="${esc(title)}">${body}</a>`
        : `<span class="tag ${unsure ? 'unsure' : ''}" title="${esc(title)}">${body}</span>`);
    }
  }
  return `<div class="tags">${out.join('')}</div>`;
}
function authorsHtml(authors, max = 8, terms) {
  const shown = authors.slice(0, max).map((a) => `<a href="${searchHref('"' + a + '"')}">${mark(a, terms)}</a>`);
  const more = authors.length - shown.length;
  return `<p class="authors">${shown.join(', ')}${more > 0 ? ` and ${more} more` : ''}</p>`;
}
function badges(p) {
  let b = '';
  if (p.cross) b += ` <span class="badge" title="Cross-listed to quant-ph">cross-list${p.primary ? ' from ' + esc(p.primary) : ''}</span>`;
  if (p.source === 'abstract') b += ' <span class="badge" title="No HTML full text was available, so the summary and tags are based on the abstract only">abstract only</span>';
  return b;
}
function issueUrl(p) {
  const base = `https://github.com/${META.repo}/issues/new`;
  if (!p) return `${base}?title=${encodeURIComponent('Error report')}&body=${encodeURIComponent('Paper (arXiv id or link):\n\nWhat is wrong:\n\nWhat it should be:\n')}`;
  const tags = FACETS.map((f) => `- ${facetDef(f).label}: ${tagsOf(p, f).join(', ') || '(none)'}`).join('\n');
  const body = `Paper: https://arxiv.org/abs/${p.id}\nTitle: ${p.title}\n\nCurrent tags:\n${tags}\n\nWhat is wrong (tag, summary or key fact):\n\nWhat it should be:\n`;
  return `${base}?title=${encodeURIComponent('Error in ' + p.id)}&body=${encodeURIComponent(body)}`;
}
function linksHtml(p) {
  const v = p.v ? 'v' + p.v : '';
  return `<p class="links"><span class="id">arXiv:${esc(p.id)}${v}</span>
    <a href="https://arxiv.org/abs/${esc(p.id)}" target="_blank" rel="noopener">Abstract</a>
    <a href="https://arxiv.org/pdf/${esc(p.id)}" target="_blank" rel="noopener">PDF</a>
    <a href="${paperHref(p.id)}">Details</a>
    <a href="${issueUrl(p)}" target="_blank" rel="noopener">Report an error</a></p>`;
}
function summaryCard(p, st, terms) {
  return `<article class="paper">
    <h3><a href="${paperHref(p.id)}">${mark(p.title, terms)}</a>${badges(p)}</h3>
    ${authorsHtml(p.authors, 8, terms)}
    ${tagChips(p, st)}
    <p class="summary">${mark(p.summary, terms)}</p>
    ${p.keywords?.length ? `<p class="kw">Keywords: ${p.keywords.map((k) => mark(k, terms)).join(' · ')}</p>` : ''}
    ${p.abstract ? `<details class="abs"><summary>Authors' abstract</summary><p>${tex(p.abstract)}</p></details>` : ''}
    ${p.date ? `<p class="kw">Announced ${esc(shortDate(p.date))} ${p.date.slice(0, 4)}</p>` : ''}
    ${linksHtml(p)}</article>`;
}
function factsTable(p) {
  const k = p.facts;
  const nums = k.headline_numbers.length
    ? `<table class="nums">${k.headline_numbers.map((h) => `<tr><td>${tex(h.quantity)}</td><td class="val">${tex(h.value)}</td><td class="sec">${h.section ? esc(h.section) : ''}</td></tr>`).join('')}</table>`
    : '<span class="none">none stated in the text that was read</span>';
  return `<table class="facts">
    <tr><th>Main claim</th><td>${tex(k.main_claim)}</td></tr>
    <tr><th>Method</th><td>${tex(k.method)}</td></tr>
    <tr><th>Platform or code</th><td>${k.platform_or_code ? tex(k.platform_or_code) : '<span class="none">not stated</span>'}</td></tr>
    <tr><th>Headline numbers</th><td>${nums}</td></tr></table>`;
}
function factsCard(p, st) {
  return `<article class="paper">
    <h3><a href="${paperHref(p.id)}">${tex(p.title)}</a>${badges(p)}</h3>
    ${authorsHtml(p.authors, 4)}${tagChips(p, st)}${factsTable(p)}${linksHtml(p)}</article>`;
}

// ---------- shortlist profile (kept only in this browser) ----------
const neutralProfile = () => ({ version: 1, weights: {}, keywords: [] });
function cleanProfile(raw) {
  const out = neutralProfile();
  if (!raw || typeof raw !== 'object') return out;
  for (const [key, w] of Object.entries(raw.weights || {})) {
    const [f, v] = key.split(':');
    const n = Math.max(-3, Math.min(3, Math.round(Number(w))));
    if (FACETS.includes(f) && valueDef(f, v) && n) out.weights[key] = n;
  }
  for (const k of Array.isArray(raw.keywords) ? raw.keywords : []) {
    const term = String(k?.term ?? '').trim().slice(0, 60);
    const n = Math.max(-3, Math.min(3, Math.round(Number(k?.weight))));
    if (term && n && !out.keywords.some((x) => fold(x.term) === fold(term))) out.keywords.push({ term, weight: n });
  }
  return out;
}
function loadProfile() {
  try { return cleanProfile(JSON.parse(localStorage.getItem(PROFILE_KEY))); } catch { return neutralProfile(); }
}
function saveProfile(profile) {
  try { localStorage.setItem(PROFILE_KEY, JSON.stringify(profile)); } catch { /* private mode: profile lasts for this page only */ }
}
const profileEmpty = (pr) => !Object.keys(pr.weights).length && !pr.keywords.length;
function scorePaper(p, pr) {
  let score = 0;
  const why = [];
  for (const f of FACETS) {
    for (const v of tagsOf(p, f)) {
      const w = pr.weights[`${f}:${v}`];
      if (w) { score += w; why.push([valueLabel(f, v), w]); }
    }
  }
  if (pr.keywords.length) {
    const hay = fold(`${p.title} ${(p.keywords || []).join(' ')} ${p.summary}`);
    for (const k of pr.keywords) if (hay.includes(fold(k.term))) { score += k.weight; why.push([`“${k.term}”`, k.weight]); }
  }
  return { score, why };
}
const signed = (n) => (n > 0 ? '+' + n : String(n).replace('-', '−'));
const weightSelect = (attrs, value) => `<select ${attrs} class="${value ? 'set' : ''}">${[3, 2, 1, 0, -1, -2, -3].map((n) => `<option value="${n}" ${n === value ? 'selected' : ''}>${n ? signed(n) : '0'}</option>`).join('')}</select>`;
function profileHtml(pr) {
  const open = profileOpen ?? profileEmpty(pr);
  const groups = FACETS.map((f) => `<h4><span class="dot" style="--c:var(--f-${f})"></span>${esc(facetDef(f).label)}</h4><div class="weights">${
    facetDef(f).values.map((v) => `<label title="${esc(v.definition)}"><span>${esc(v.label)}</span>${weightSelect(`data-weight="${f}:${v.id}" data-key="w:${f}:${v.id}" aria-label="Weight for ${esc(v.label)}"`, pr.weights[`${f}:${v.id}`] || 0)}</label>`).join('')}</div>`).join('');
  const kws = pr.keywords.map((k, i) => `<span class="tag">${esc(k.term)} <b>${signed(k.weight)}</b> <a href="#" data-act="kw-del" data-i="${i}" aria-label="Remove ${esc(k.term)}">×</a></span>`).join(' ');
  const set = Object.keys(pr.weights).length;
  return `<details class="profile" ${open ? 'open' : ''}>
    <summary>Your profile: ${set ? plural(set, 'tag weight') : 'no tag weights'}, ${plural(pr.keywords.length, 'keyword')}</summary>
    <p class="small muted">A paper's score is the sum of the weights of its tags plus the weight of each keyword found in its title, keywords or summary.
      The profile is stored only in this browser; it is never sent anywhere.</p>
    <h4>Keywords</h4>
    <div class="kwrow"><input type="text" id="kw-term" placeholder="e.g. surface code" maxlength="60" aria-label="Keyword">
      ${weightSelect('id="kw-weight" aria-label="Keyword weight"', 2)}<button class="btn" data-act="kw-add">Add keyword</button></div>
    <div class="kwrow">${kws || '<span class="muted small">No keywords yet.</span>'}</div>
    ${groups}
    <div class="profile-actions"><button class="btn" data-act="profile-reset">Reset to neutral</button>
      <button class="btn" data-act="profile-export">Export</button>
      <label class="btn">Import<input type="file" id="profile-import" accept="application/json,.json" hidden></label></div>
  </details>`;
}
function shortlistHtml(papers, st) {
  const pr = loadProfile();
  if (profileEmpty(pr)) {
    return profileHtml(pr) + `<p class="count-line">The neutral profile gives every paper the same score, so the list is in arXiv's order. Set a few weights or keywords above to rank it.</p>`
      + papers.map((p) => summaryCard(p, st)).join('');
  }
  const scored = papers.map((p, i) => ({ p, i, ...scorePaper(p, pr) })).sort((a, b) => b.score - a.score || a.i - b.i);
  const top = scored.filter((s) => s.score > 0);
  const rest = scored.filter((s) => s.score <= 0);
  const row = (s, n) => `<article class="paper rank"><div class="score"><b>${signed(s.score)}</b><span>${n ? '#' + n : 'score'}</span></div><div class="body">
    <h3><a href="${paperHref(s.p.id)}">${tex(s.p.title)}</a>${badges(s.p)}</h3>${authorsHtml(s.p.authors, 4)}${tagChips(s.p, st)}
    <p class="summary">${tex(s.p.summary)}</p>
    ${s.why.length ? `<p class="why">Why: ${s.why.map(([l, w]) => `${esc(l)} ${signed(w)}`).join(', ')}</p>` : ''}${linksHtml(s.p)}</div></article>`;
  return profileHtml(pr)
    + `<p class="count-line">${plural(top.length, 'paper')} with a positive score, most relevant first.</p>`
    + top.map((s, i) => row(s, i + 1)).join('')
    + (rest.length ? `<details class="more"><summary class="divider">${plural(rest.length, 'other paper')} with a score of zero or less</summary>${rest.map((s) => row(s, 0)).join('')}</details>` : '');
}
function profileAction(act, el) {
  const pr = loadProfile();
  if (act === 'kw-add') {
    const term = document.getElementById('kw-term').value.trim();
    const weight = Number(document.getElementById('kw-weight').value);
    if (!term || !weight) return;
    pr.keywords.push({ term, weight });
  } else if (act === 'kw-del') {
    pr.keywords.splice(Number(el.dataset.i), 1);
  } else if (act === 'profile-reset') {
    if (!profileEmpty(pr) && !confirm('Remove all weights and keywords from your profile?')) return;
    saveProfile(neutralProfile());
    profileOpen = true;
    return render(true);
  } else if (act === 'profile-export') {
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([JSON.stringify(pr, null, 1)], { type: 'application/json' }));
    a.download = 'quantph-navigator-profile.json';
    a.click();
    return URL.revokeObjectURL(a.href);
  }
  saveProfile(cleanProfile(pr));
  profileOpen = true;
  render(true);
}

// ---------- pages ----------
function setTitle(t) { document.title = t ? `${t} · quant-ph Navigator` : 'quant-ph Navigator'; }
function setTab(tab) {
  for (const a of document.querySelectorAll('.top nav a')) a.dataset.tab === tab ? a.setAttribute('aria-current', 'page') : a.removeAttribute('aria-current');
}
function listLayout(papers, st, head, body) {
  return `${head}<button class="btn filters-toggle" data-act="filters-toggle">Filters</button>
    <div class="layout">${filtersHtml(papers, st)}<section>${activeFiltersHtml(st)}${body}</section></div>`;
}

async function dayPage(st, alive) {
  setTab('day');
  const days = META.days;
  if (!days.length) { main.innerHTML = '<p class="empty">No papers have been published yet.</p>'; return; }
  const date = st.day || days[days.length - 1].date;
  const at = days.findIndex((d) => d.date === date);
  if (at === -1) {
    main.innerHTML = `<p class="empty">There is no page for ${esc(date)}: arXiv announced nothing that day, or it is outside the archive.
      <a href="./">Go to the latest day</a>.</p>`;
    return;
  }
  const day = await load(`day/${date}.json`);
  if (!alive()) return;
  setTitle(shortDate(date));
  const papers = day.papers;
  const shown = papers.filter((p) => matches(p, st.sel));
  const prev = days[at - 1];
  const next = days[at + 1];
  const options = days.slice().reverse().map((d) => `<option value="${d.date}" ${d.date === date ? 'selected' : ''}>${esc(shortDate(d.date))} ${d.date.slice(0, 4)} (${d.n})</option>`).join('');
  const head = `<div class="daybar"><h1>${esc(longDate(date))}</h1>
      <a class="btn" href="${prev ? href({ day: prev.date, n: null }) : '#'}" aria-disabled="${!prev}" title="Previous announcement day">← Previous</a>
      <a class="btn" href="${next ? href({ day: next.date === days[days.length - 1].date ? null : next.date, n: null }) : '#'}" aria-disabled="${!next}" title="Next announcement day">Next →</a>
      <select class="btn" id="day-select" aria-label="Go to day">${options}</select></div>
    <nav class="tabs" aria-label="Views">${VIEWS.map(([v, label]) => `<a href="${href({ view: v === 'summaries' ? null : v })}" ${st.view === v ? 'aria-current="page"' : ''}>${label}</a>`).join('')}</nav>`;
  const cross = shown.filter((p) => p.cross).length;
  const count = `<p class="count-line">${shown.length === papers.length ? plural(papers.length, 'paper') : `${shown.length} of ${plural(papers.length, 'paper')}`}: ${shown.length - cross} new, ${cross} cross-listed.</p>`;
  let body;
  if (!shown.length) body = '<p class="empty">No paper on this day matches these filters.</p>';
  else if (st.view === 'facts') body = count + shown.map((p) => factsCard(p, st)).join('');
  else if (st.view === 'shortlist') body = shortlistHtml(shown, st);
  else body = count + shown.map((p) => summaryCard(p, st)).join('');
  main.innerHTML = listLayout(papers, st, head, body);
}

function parseQuery(q) {
  const terms = [];
  for (const m of q.matchAll(/"([^"]+)"|(\S+)/g)) {
    const t = fold(m[1] ?? m[2]).trim();
    if (t) terms.push(t);
  }
  return terms;
}
async function searchPage(st, alive) {
  setTab('');
  setTitle(`Search: ${st.q}`);
  document.getElementById('q').value = st.q;
  const terms = parseQuery(st.q);
  const months = META.months;
  let hits = [];
  const draw = (done) => {
    const shown = hits.filter((h) => matches(h.p, st.sel));
    const page = shown.slice(0, st.n);
    const progress = done < months.length ? ` Searching… ${done} of ${plural(months.length, 'month')} so far.` : '';
    const head = `<h1>Search results</h1><p class="count-line">${plural(shown.length, 'paper')} for <b>${esc(st.q)}</b> in titles, summaries, keywords and authors.${progress}</p>`;
    const more = shown.length > page.length ? `<p class="more"><a class="btn" href="${href({ n: st.n + PAGE_SIZE })}" data-keep>Show ${Math.min(PAGE_SIZE, shown.length - page.length)} more</a></p>` : '';
    const body = page.length ? page.map((h) => summaryCard(h.p, st, terms)).join('') + more
      : (done < months.length ? '' : '<p class="empty">Nothing found. All words must match; put a phrase in "quotes" to match it exactly.</p>');
    main.innerHTML = listLayout(hits.map((h) => h.p), st, head, body);
  };
  if (!terms.length) { main.innerHTML = '<p class="empty">Type one or more words to search.</p>'; return; }
  main.innerHTML = '<p class="loading">Searching…</p>';
  for (let i = 0; i < months.length; i++) {
    const rows = await load(`search/${months[i]}.json`);
    if (!alive()) return;
    for (const r of rows) {
      const f = r._f || (r._f = [fold(r.t), fold(r.k.join(' | ')), fold(r.a.join(' | ')), fold(r.s)]);
      let score = 0;
      for (const t of terms) {
        const s = (f[0].includes(t) ? 5 : 0) + (f[1].includes(t) ? 3 : 0) + (f[2].includes(t) ? 3 : 0) + (f[3].includes(t) ? 1 : 0);
        if (!s) { score = 0; break; }
        score += s;
      }
      if (score) hits.push({ score, p: { id: r.id, date: r.d, title: r.t, authors: r.a, keywords: r.k, summary: r.s, tags: r.g, cross: r.x } });
    }
    hits.sort((a, b) => b.score - a.score || (a.p.date < b.p.date ? 1 : a.p.date > b.p.date ? -1 : 0) || (a.p.id < b.p.id ? 1 : -1));
    draw(i + 1);
  }
}

async function paperPage(st, alive) {
  setTab('');
  const id = st.paper;
  const prefix = id.split('.')[0].replace('/', '_');
  let date;
  try { date = (await load(`ids/${prefix}.json`))[id]; } catch { /* no table for this month */ }
  if (!alive()) return;
  if (!date) {
    main.innerHTML = `<p class="empty">arXiv:${esc(id)} is not in this archive. <a href="https://arxiv.org/abs/${esc(id)}" target="_blank" rel="noopener">Open it on arXiv</a> or <a href="./">go to the latest day</a>.</p>`;
    return;
  }
  const [day, links] = await Promise.all([load(`day/${date}.json`), load(`day/${date}.x.json`)]);
  if (!alive()) return;
  const p = day.papers.find((x) => x.id === id);
  const x = links.papers[id];
  const titled = (pid) => { const t = links.titles[pid]; return `<li><a href="${paperHref(pid)}">${tex(t[0])}</a> <span class="muted small">arXiv:${esc(pid)}, ${esc(shortDate(t[1]))} ${t[1].slice(0, 4)}</span></li>`; };
  setTitle(p.title.replace(/\$/g, ''));
  const cites = x.cites;
  const located = cites.archive.length + cites.arxiv.length + cites.dois.length;
  const others = Object.entries(x.by_author);
  const conf = ['regime', 'layer', 'nature'].map((f) => `${facetDef(f).label.toLowerCase()} ${p.conf[f]}`).join(', ');
  const meta = [
    `Announced ${esc(longDate(date))}`, p.submitted ? `submitted ${esc(p.submitted.slice(0, 10))}` : '',
    `arXiv:${esc(p.id)}v${p.v}`, `categories: ${p.cats.map(esc).join(', ')}`,
  ].filter(Boolean).join(' · ');
  main.innerHTML = `<a class="back" href="${href({ day: date }, true)}">← ${esc(longDate(date))}</a>
  <article class="paper-page">
    <h1>${tex(p.title)}${badges(p)}</h1>
    ${authorsHtml(p.authors, 60)}
    <p class="meta">${meta}</p>
    ${p.comment ? `<p class="meta">Comment: ${tex(p.comment)}</p>` : ''}
    ${p.journal_ref ? `<p class="meta">Journal reference: ${esc(p.journal_ref)}</p>` : ''}
    ${p.doi ? `<p class="meta">DOI: <a href="https://doi.org/${esc(p.doi)}" target="_blank" rel="noopener">${esc(p.doi)}</a></p>` : ''}
    <p class="links"><a class="btn primary" href="https://arxiv.org/abs/${esc(p.id)}" target="_blank" rel="noopener">Abstract on arXiv</a>
      <a class="btn" href="https://arxiv.org/pdf/${esc(p.id)}" target="_blank" rel="noopener">PDF</a>
      <a class="btn" href="${issueUrl(p)}" target="_blank" rel="noopener">Report an error</a></p>
    <h2>Tags</h2>${tagChips(p, null)}
    <p class="small muted">Model confidence: ${esc(conf)}. Tags marked “?” are low confidence.</p>
    <h2>Summary</h2><p>${tex(p.summary)}</p>
    <p class="kw">Keywords: ${p.keywords.map((k) => `<a href="${searchHref('"' + k + '"')}">${esc(k)}</a>`).join(' · ')}</p>
    ${p.builds_on ? `<h2>Builds on</h2><p>${tex(p.builds_on)}</p>` : ''}
    <h2>Key facts</h2>${factsTable(p)}
    <h2>Authors' abstract</h2><p>${tex(p.abstract)}</p>
    <h2>Cited papers</h2>
    ${cites.n ? `<p class="small muted">${plural(cites.n, 'reference')} found in the paper; ${located} could be matched to an arXiv id or DOI.</p>` : `<p class="muted">${p.source === 'abstract' ? 'Only the abstract was read, so the reference list is not available.' : 'No reference list was found.'}</p>`}
    ${cites.archive.length ? `<h3 class="small">In this archive</h3><ul class="reflist">${cites.archive.map(titled).join('')}</ul>` : ''}
    ${cites.arxiv.length ? `<details class="abs"><summary>${plural(cites.arxiv.length, 'other arXiv paper')}</summary><p class="idlist">${cites.arxiv.map((r) => `<a href="https://arxiv.org/abs/${esc(r)}" target="_blank" rel="noopener">${esc(r)}</a>`).join('')}</p></details>` : ''}
    ${cites.dois.length ? `<details class="abs"><summary>${plural(cites.dois.length, 'reference')} with a DOI only</summary><p class="idlist">${cites.dois.map((d) => `<a href="https://doi.org/${esc(d)}" target="_blank" rel="noopener">${esc(d)}</a>`).join('')}</p></details>` : ''}
    ${x.cited_by.length ? `<h2>Cited by, in this archive</h2><ul class="reflist">${x.cited_by.map(titled).join('')}</ul>` : ''}
    <h2>Other archived papers by these authors</h2>
    ${others.length ? others.map(([name, ids]) => `<h3 class="small">${esc(name)}</h3><ul class="reflist">${ids.map(titled).join('')}</ul>`).join('') + '<p class="small muted">Matched by name only, so different people with the same name are not told apart.</p>' : '<p class="muted">None yet.</p>'}
    <h2>How this entry was made</h2>
    <p class="small muted">Read from ${p.source === 'fulltext' ? `the HTML full text${p.truncated ? ' (long paper: the middle was skipped)' : ''}` : 'the abstract only'}
      by ${esc(p.model)}${p.effort ? ` at ${esc(p.effort)} effort` : ''}, taxonomy ${esc(p.taxonomy)}. The summary, tags and key facts are AI-generated and may be wrong.</p>
  </article>`;
}

// ---------- trends ----------
function buckets(tr) {
  // one bar per day while there are few days, then one point per week (Monday date)
  if (tr.days.length <= 30) return { labels: tr.days.map((d) => shortDate(d)), index: tr.days.map((_, i) => [i]), unit: 'day', keys: tr.days };
  const groups = new Map();
  tr.days.forEach((d, i) => {
    const t = new Date(d + 'T00:00:00Z');
    t.setUTCDate(t.getUTCDate() - ((t.getUTCDay() + 6) % 7));
    const k = t.toISOString().slice(0, 10);
    groups.has(k) ? groups.get(k).push(i) : groups.set(k, [i]);
  });
  const keys = [...groups.keys()];
  return { labels: keys.map((k) => 'week of ' + fmtDate(k, { day: 'numeric', month: 'short' })), index: [...groups.values()], unit: 'week', keys };
}
function miniChart(values, shares, b, top, mode) {
  const W = 220, H = 64, padB = 13, padT = 10;
  const n = values.length;
  const band = W / n;
  const data = mode === 'share' ? shares : values;
  const y = (v) => H - padB - (top ? (v / top) * (H - padB - padT) : 0);
  const fmt = (v) => (mode === 'share' ? Math.round(v * 100) + '%' : String(v));
  const tipOf = (i) => `${b.labels[i]}: ${plural(values[i], 'paper')} (${Math.round(shares[i] * 100)}% of the ${b.unit})`;
  let marks = '';
  if (b.unit === 'day') {
    const bw = Math.min(band - 2, 26);
    for (let i = 0; i < n; i++) {
      const x = i * band + (band - bw) / 2;
      const h = H - padB - y(data[i]);
      const r = Math.min(4, bw / 2, h);
      const bar = h > 0 ? `<path class="bar" d="M${x},${H - padB}v${-(h - r)}q0,${-r} ${r},${-r}h${bw - 2 * r}q${r},0 ${r},${r}v${h - r}z"/>` : '';
      marks += `<g data-tip="${esc(tipOf(i))}"><rect class="hit" x="${i * band}" y="0" width="${band}" height="${H - padB}"/>${bar}</g>`;
    }
  } else {
    const pts = data.map((v, i) => `${(i + 0.5) * band},${y(v)}`);
    marks += `<polyline class="line" points="${pts.join(' ')}"/>`;
    for (let i = 0; i < n; i++) marks += `<g data-tip="${esc(tipOf(i))}"><rect class="hit" x="${i * band}" y="0" width="${band}" height="${H - padB}"/></g>`;
    marks += `<circle class="pt" cx="${(n - 0.5) * band}" cy="${y(data[n - 1])}" r="4"/>`;
  }
  const peak = data.indexOf(Math.max(...data));
  const peakLabel = data[peak] > 0 ? `<text x="${Math.min(W - 2, Math.max(2, (peak + 0.5) * band))}" y="${y(data[peak]) - 3}" text-anchor="${peak === 0 ? 'start' : peak === n - 1 ? 'end' : 'middle'}">${fmt(data[peak])}</text>` : '';
  return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(b.labels.map((l, i) => `${l} ${fmt(data[i])}`).join(', '))}">
    <line class="base" x1="0" x2="${W}" y1="${H - padB}" y2="${H - padB}"/>${marks}${peakLabel}
    <text x="0" y="${H - 2}">${esc(b.labels[0].replace('week of ', ''))}</text><text x="${W}" y="${H - 2}" text-anchor="end">${esc(b.labels[n - 1].replace('week of ', ''))}</text></svg>`;
}
async function trendsPage(st, alive) {
  setTab('trends');
  setTitle('Trends');
  const tr = await load('trends.json');
  if (!alive()) return;
  if (!tr.days.length) { main.innerHTML = '<p class="empty">No data yet.</p>'; return; }
  const b = buckets(tr);
  const sum = (arr, idx) => idx.reduce((s, i) => s + arr[i], 0);
  const totals = b.index.map((idx) => sum(tr.totals, idx));
  const facet = facetDef(st.facet);
  const series = facet.values.map((v) => {
    const values = b.index.map((idx) => sum(tr.facets[st.facet][v.id], idx));
    return { v, values, shares: values.map((n, i) => (totals[i] ? n / totals[i] : 0)), total: values.reduce((s, n) => s + n, 0) };
  }).sort((a, c) => c.total - a.total);
  const live = series.filter((s) => s.total > 0);
  const top = Math.max(...live.flatMap((s) => (st.mode === 'share' ? s.shares : s.values)), 0);
  const all = tr.totals.reduce((s, n) => s + n, 0);
  const seg = (param, current, opts) => `<span class="seg">${opts.map(([v, label, dflt]) => `<a href="${href({ [param]: dflt ? null : v })}" data-keep ${current === v ? 'aria-current="true"' : ''}>${label}</a>`).join('')}</span>`;
  const prelim = tr.days.length < 20;
  let body;
  if (st.as === 'table') {
    body = `<div class="scroll-x"><table class="data"><thead><tr><th>${esc(facet.label)}</th>${b.labels.map((l) => `<th>${esc(l.replace('week of ', ''))}</th>`).join('')}<th>Total</th></tr></thead><tbody>
      ${series.map((s) => `<tr><td>${esc(s.v.label)}</td>${s.values.map((n, i) => `<td>${st.mode === 'share' ? Math.round(s.shares[i] * 100) + '%' : n}</td>`).join('')}<td>${s.total}</td></tr>`).join('')}
      <tr><td><b>All papers</b></td>${totals.map((n) => `<td>${n}</td>`).join('')}<td>${all}</td></tr></tbody></table></div>`;
  } else {
    const none = series.filter((s) => !s.total).map((s) => s.v.label);
    body = `<div class="multiples">${live.map((s) => `<div class="mini" title="${esc(s.v.definition)}"><h3>${esc(s.v.label)}</h3>
        <div class="tot">${plural(s.total, 'paper')} · ${Math.round((s.total / all) * 100)}% of all</div>${miniChart(s.values, s.shares, b, top, st.mode)}</div>`).join('')}</div>
      ${none.length ? `<p class="small muted">No papers yet: ${none.map(esc).join(', ')}.</p>` : ''}`;
  }
  main.innerHTML = `<h1>Papers per tag over time${prelim ? '<span class="prelim">Preliminary</span>' : ''}</h1>
    <p class="count-line">${plural(all, 'paper')} over ${plural(tr.days.length, 'announcement day')}, ${esc(shortDate(tr.days[0]))} to ${esc(shortDate(tr.days[tr.days.length - 1]))} ${tr.days[tr.days.length - 1].slice(0, 4)}.
      ${prelim ? 'With less than four weeks of data these counts show day-to-day noise, not trends.' : ''}
      ${facet.type === 'multi' ? 'A paper can carry several of these tags, so shares add up to more than 100%.' : ''}</p>
    <div class="controls">${seg('facet', st.facet, FACETS.map((f) => [f, esc(facetDef(f).label), f === 'research_area']))}
      ${seg('mode', st.mode, [['count', 'Papers', true], ['share', `Share of ${b.unit}`]])}
      ${seg('as', st.as, [['charts', 'Charts', true], ['table', 'Table']])}</div>
    <p class="small muted">One panel per tag, all on the same vertical scale; each ${b.unit === 'day' ? 'bar is one announcement day' : 'point is one week'}. The number marks the highest value.</p>
    ${body}`;
}

async function statusPage(st, alive) {
  setTab('status');
  setTitle('Status');
  const s = await load('status.json');
  if (!alive()) return;
  const last = s.runs[0];
  const when = (iso) => new Intl.DateTimeFormat('en-GB', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'Europe/Berlin' }).format(new Date(iso)) + ' CET';
  const pct = (x) => (x * 100).toFixed(x === 1 ? 0 : 1) + '%';
  const tile = (k, v, small) => `<div class="tile"><div class="k">${k}</div><div class="v ${small ? 'small' : ''}">${v}</div></div>`;
  const older = Object.entries(s.taxonomy_versions || {}).filter(([v]) => v !== s.taxonomy_version);
  const olderNote = older.length ? ` ${older.map(([v, n]) => `${n} of ${s.papers} papers carry tags given under taxonomy ${esc(v)}`).join('; ')}; the paper page shows the version for each paper.` : '';
  const failures = (r) => (r.failures?.length ? r.failures.map((f) => { const id = typeof f === 'string' ? f : f.id; return `<a href="https://arxiv.org/abs/${esc(id)}" target="_blank" rel="noopener">${esc(id)}</a>`; }).join(', ') : 'none');
  main.innerHTML = `<h1>Status</h1>
    <div class="tiles">
      ${last ? tile('Last run', esc(when(last.run_at)), true) + tile(`Coverage, ${esc(shortDate(last.date))}`, `<span class="${last.coverage >= 0.98 ? 'ok' : 'bad'}">${pct(last.coverage)}</span>`) : tile('Last run', 'none yet')}
      ${tile('Papers in the archive', s.papers)}${tile('Announcement days', s.days)}
      ${tile('Taxonomy version', esc(s.taxonomy_version))}
      ${tile('Model', Object.keys(s.models).map(esc).join('<br>'), true)}
      ${tile('Read from full text', `${s.read_from.fulltext || 0} of ${s.papers}`)}
    </div>
    <p class="small muted">Coverage is the share of the day's listed arXiv ids that have a valid record; the target is at least 98%. Papers that failed are retried on the next run.
      Papers without an HTML version on arXiv are read from the abstract only.${olderNote} Site built ${esc(when(s.generated_at))}.</p>
    <h2>Runs</h2>
    <div class="scroll-x"><table class="data"><thead><tr><th>Day</th><th>Listed</th><th>Valid records</th><th>Coverage</th><th>Full text</th><th>Model</th><th>Run finished</th><th>Failures</th></tr></thead><tbody>
    ${s.runs.map((r) => `<tr><td><a href="${href({ day: r.date }, true)}">${esc(shortDate(r.date))} ${r.date.slice(0, 4)}</a></td><td>${r.listed}</td><td>${r.valid}</td>
      <td><span class="${r.coverage >= 0.98 ? 'ok' : 'bad'}">${pct(r.coverage)}</span></td><td>${r.fulltext}</td><td>${esc(r.model)}</td><td>${esc(when(r.run_at))}</td><td>${failures(r)}</td></tr>`).join('')}
    </tbody></table></div>`;
}

function aboutPage() {
  setTab('about');
  setTitle('About');
  const t = META.taxonomy;
  main.innerHTML = `<div class="prose"><h1>About</h1>
    <p>quant-ph Navigator lists the papers arXiv announces in <a href="https://arxiv.org/list/quant-ph/new" target="_blank" rel="noopener">quant-ph</a> each working day,
      new submissions and cross-lists, already read, summarised and tagged, so that a day's listing can be triaged in a few minutes.</p>
    <h2>What is AI-generated</h2>
    <p>The summary, tags, key facts and keywords of every paper are written by an AI model from the paper's HTML full text, or from the abstract when arXiv has no HTML version.
      They can be wrong. Numbers in the key facts are only those stated in the paper, with the section they came from; nothing is estimated.
      If you see a mistake, <a href="${issueUrl(null)}" target="_blank" rel="noopener">report it</a>.</p>
    <h2>What is stored</h2>
    <p>Only arXiv metadata (CC0), the generated summaries and tags, and links back to arxiv.org. Full texts are read once and never stored or republished.
      The summaries, tags and taxonomy are released under <a href="https://creativecommons.org/publicdomain/zero/1.0/" target="_blank" rel="noopener">CC0 1.0</a>; the code is under the MIT licence.</p>
    <h2>Views</h2>
    <p><b>Summaries</b> is the day's listing. <b>Key facts</b> shows the main claim, method, platform and headline numbers of each paper.
      <b>Shortlist</b> ranks the day with a profile of tag weights and keywords that you set; the profile stays in your browser.
      <b>Trends</b> counts papers per tag over time. Filters and search terms are kept in the address bar, so any view can be bookmarked or shared.</p>
    <h2>Taxonomy, version ${esc(t.version)}</h2>
    <p>Tags come from a fixed list; the model cannot invent new ones.</p>
    ${FACETS.map((f) => `<h3><span class="dot" style="--c:var(--f-${f})"></span> ${esc(t.facets[f].label)} <span class="muted small">(${t.facets[f].type === 'single' ? 'exactly one' : 'zero or more'})</span></h3>
      <p class="small muted">${esc(t.facets[f].question)}</p><dl>${t.facets[f].values.map((v) => `<dt>${esc(v.label)}</dt><dd>${esc(v.definition)}</dd>`).join('')}</dl>`).join('')}
    <p class="small muted">Source code and data: <a href="https://github.com/${esc(META.repo)}" target="_blank" rel="noopener">github.com/${esc(META.repo)}</a>.</p></div>`;
}

// ---------- routing and events ----------
async function render(keepScroll = false) {
  const run = ++renderRun;
  const alive = () => run === renderRun;
  try {
    if (!META) {
      META = await load('meta.json');
      document.getElementById('report-general').href = issueUrl(null);
      document.getElementById('build-line').textContent = `Taxonomy ${META.taxonomy.version}. Site built ${META.build.replace('T', ' ').replace('+00:00', ' UTC')}.`;
    }
    const st = readState();
    if (!st.q) document.getElementById('q').value = '';
    if (st.paper) await paperPage(st, alive);
    else if (st.page === 'trends') await trendsPage(st, alive);
    else if (st.page === 'status') await statusPage(st, alive);
    else if (st.page === 'about') aboutPage();
    else if (st.q) await searchPage(st, alive);
    else await dayPage(st, alive);
  } catch (err) {
    if (!alive()) return;
    console.error(err);
    main.innerHTML = `<p class="empty">This page could not be loaded (${esc(err.message)}). <a href="./">Go to the latest day</a>.</p>`;
  }
  if (!alive()) return;
  if (!keepScroll) window.scrollTo(0, 0);
  if (refocus) {
    document.querySelector(`[data-key="${CSS.escape(refocus)}"]`)?.focus({ preventScroll: true });
    refocus = null;
  }
}

document.addEventListener('click', (e) => {
  const act = e.target.closest('[data-act]');
  if (act) {
    e.preventDefault();
    if (act.dataset.act === 'filters-toggle') {
      filtersOpen = !filtersOpen;
      document.querySelector('.filters')?.classList.toggle('open', filtersOpen);
    } else profileAction(act.dataset.act, act);
    return;
  }
  const a = e.target.closest('a[href]');
  if (!a || a.target || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey || e.button) return;
  const url = a.getAttribute('href');
  if (url === '#') return e.preventDefault();
  if (!(url.startsWith('?') || url === './')) return;
  e.preventDefault();
  go(url, a.hasAttribute('data-keep'));
});
document.addEventListener('change', (e) => {
  const el = e.target;
  if (el.matches('.filters input[type=checkbox]')) {
    refocus = el.dataset.key;
    go(toggleHref(readState(), el.dataset.facet, el.dataset.value), true);
  } else if (el.id === 'day-select') {
    const latest = META.days[META.days.length - 1].date;
    go(href({ day: el.value === latest ? null : el.value, n: null }));
  } else if (el.dataset.weight) {
    const pr = loadProfile();
    const w = Number(el.value);
    w ? (pr.weights[el.dataset.weight] = w) : delete pr.weights[el.dataset.weight];
    saveProfile(pr);
    profileOpen = true;
    refocus = el.dataset.key;
    render(true);
  } else if (el.id === 'profile-import' && el.files[0]) {
    el.files[0].text().then((text) => {
      saveProfile(cleanProfile(JSON.parse(text)));
      profileOpen = true;
      render(true);
    }).catch(() => alert('That file is not a profile exported from this site.'));
  }
});
document.addEventListener('toggle', (e) => {
  const el = e.target;
  if (el.matches?.('details.facet')) el.open ? facetClosed.delete(el.dataset.facet) : facetClosed.add(el.dataset.facet);
  else if (el.matches?.('details.profile')) profileOpen = el.open;
}, true);
document.addEventListener('keydown', (e) => {
  if (e.key === 'Enter' && e.target.id === 'kw-term') { e.preventDefault(); profileAction('kw-add'); }
});
document.getElementById('search').addEventListener('submit', (e) => {
  e.preventDefault();
  const q = document.getElementById('q').value.trim();
  if (q) go(searchHref(q));
});
// chart tooltips
document.addEventListener('pointermove', (e) => {
  const g = e.target.closest?.('[data-tip]');
  if (!g) { tipBox.hidden = true; return; }
  tipBox.textContent = g.dataset.tip;
  tipBox.hidden = false;
  const w = tipBox.offsetWidth;
  tipBox.style.left = Math.max(6, Math.min(window.innerWidth - w - 6, e.clientX - w / 2)) + 'px';
  tipBox.style.top = Math.max(6, e.clientY - tipBox.offsetHeight - 12) + 'px';
});
window.addEventListener('popstate', () => render(true));
render();
