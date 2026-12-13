// quant-ph Navigator: one page, no framework, no build step.
// Everything the reader sees is derived from the URL, so any view can be shared.

const FACETS = ['regime', 'layer', 'nature', 'research_area', 'application_area', 'impact_field'];
const LISTING = { label: 'Listing', values: [{ id: 'new', label: 'New submission' }, { id: 'cross', label: 'Cross-list' }] };
const VIEWS = [['summaries', 'Summaries'], ['facts', 'Key facts'], ['shortlist', 'Shortlist']];
const PROFILE_KEY = 'qpn.profile.v1';
const PAGE_SIZE = 50;
const MAX_DAYS = 31;          // announcement days listed together; Search and Affiliations accept any selection
const GROUP_MAX_AUTHORS = 30; // papers with more authors do not link co-authors or author groups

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
const tagsOf = (p, f) => (f === 'org' ? orgKeys(p) : f === 'listing' ? [p.cross ? 'cross' : 'new'] : [].concat(p.tags[f] ?? []));
// A paper's institutions as grouping keys; none when its arXiv HTML marks no affiliation or it has no HTML.
const orgKeys = (p) => (p._org ??= [...new Set((p.aff?.inst || []).map(instKey).filter(Boolean))]);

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
const PARAM_ORDER = ['paper', 'page', 'q', 'who', 'inst', 'author', 'group', 'day', 'days', 'view', 'facet', 'mode', 'as', ...FACETS, 'listing', 'org', 'n'];
function readState() {
  const p = new URLSearchParams(location.search);
  const sel = {};
  for (const f of [...FACETS, 'listing']) {
    const known = new Set(facetDef(f).values.map((v) => v.id));
    const picked = (p.get(f) || '').split(',').filter((v) => known.has(v));
    if (picked.length) sel[f] = new Set(picked);
  }
  // Institutions are grouping keys (see instKey); a name can hold a comma, so they are separated by "|".
  const org = (p.get('org') || '').split('|').map((k) => instKey(k)).filter(Boolean);
  if (org.length) sel.org = new Set(org);
  return {
    paper: p.get('paper'), page: p.get('page'), q: (p.get('q') || '').trim(), day: p.get('day'),
    days: parseDays(p.get('days')), who: (p.get('who') || '').trim(),
    inst: p.get('inst'), author: p.get('author'), group: p.get('group'),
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
// Links to the affiliations page keep the date selection, if there is one.
const scopeHref = (changes) => href({ ...changes, days: new URLSearchParams(location.search).get('days') }, true);
const instKey = (s) => fold(s).replace(/[\s|]+/g, ' ').trim(); // "|" separates keys in the address
const instHref = (name) => scopeHref({ page: 'people', inst: name });
const authorHref = (name) => scopeHref({ page: 'people', author: name });
const moreLink = (total, shown, st) => (total > shown
  ? `<p class="more"><a class="btn" href="${href({ n: st.n + PAGE_SIZE })}" data-keep>Show ${Math.min(PAGE_SIZE, total - shown)} more</a></p>` : '');
const searchHref = (q) => href({ q }, true);
function toggleHref(st, f, v) {
  const set = new Set(st.sel[f] || []);
  set.has(v) ? set.delete(v) : set.add(v);
  if (f === 'org') return href({ org: [...set].join('|'), n: null });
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
  html += orgFilterHtml(papers, st);
  return `<aside class="filters ${filtersOpen ? 'open' : ''}" aria-label="Filters">${html}</aside>`;
}
// The institutions of the papers on the page, with how many papers each has, among those the other filters keep.
const ORG_TOP = 12; // shown before "Show all"
const orgNames = new Map(); // grouping key -> how it is written in the papers (most common form on the latest page that had it)
// A ticked institution that no paper here names has no written form to show: its key is shown, marked as such.
const orgLabel = (k) => orgNames.get(k) ?? `${k} (not among these papers)`;
let orgAll = false;
let orgQuery = '';
function orgFilterHtml(papers, st) {
  const written = new Map();
  for (const p of papers) for (const name of p.aff?.inst || []) {
    const k = instKey(name);
    if (!k) continue;
    if (!written.has(k)) written.set(k, new Map());
    bump(written.get(k), name);
  }
  for (const [k, m] of written) orgNames.set(k, topOf(m, 1)[0][0]);
  const pool = papers.filter((p) => matches(p, st.sel, 'org'));
  const counts = new Map();
  for (const p of pool) for (const k of orgKeys(p)) bump(counts, k);
  const picked = st.sel.org || new Set();
  const keys = topOf(counts).map(([k]) => k);
  for (const k of picked) if (!counts.has(k)) keys.unshift(k); // a choice that matches nothing stays, to be unticked
  const q = fold(orgQuery).trim();
  const hit = (k) => !q || fold(orgLabel(k)).includes(q);
  const rows = keys.map((k, i) => {
    const name = orgLabel(k);
    const n = counts.get(k) || 0;
    const on = picked.has(k);
    // A ticked institution always stays in view, whatever the find box holds.
    const cls = [n || on ? '' : 'zero', i >= ORG_TOP && !on ? 'extra' : '', on || hit(k) ? '' : 'miss'].join(' ').trim();
    return `<label class="${cls}" data-name="${esc(fold(name))}" title="${esc(name)}">
      <input type="checkbox" data-facet="org" data-value="${esc(k)}" data-key="f:org:${esc(k)}" ${on ? 'checked' : ''}>
      <span>${esc(name)}</span><span class="n">${n}</span></label>`;
  }).join('');
  const none = pool.filter((p) => !orgKeys(p).length).length;
  const body = keys.length
    ? `<input type="search" class="org-find" placeholder="Find an institution" aria-label="Find an institution" data-key="org-find" value="${esc(orgQuery)}">
      <div class="org-list ${orgAll ? 'all' : ''} ${q ? 'finding' : ''}">${rows}</div>
      <p class="org-none small muted" ${q && !keys.some((k) => !picked.has(k) && hit(k)) ? '' : 'hidden'}>No institution on this page matches.</p>
      ${keys.length > ORG_TOP ? `<button class="linkish" data-act="org-all">${orgAll ? 'Show fewer' : `Show all ${keys.length}`}</button>` : ''}
      ${none ? `<p class="small muted">${plural(none, 'paper')} here ${none === 1 ? 'has' : 'have'} no affiliation marked in the arXiv HTML and never ${none === 1 ? 'matches' : 'match'} an institution.</p>` : ''}`
    : '<p class="small muted">None of these papers has an affiliation marked in its arXiv HTML.</p>';
  return `<details class="facet" data-facet="org" ${facetClosed.has('org') && !picked.size ? '' : 'open'}>
    <summary><span class="dot" style="--c:var(--accent)"></span>Institution${picked.size ? ` (${picked.size})` : ''}</summary>${body}</details>`;
}
function orgFind(value) {
  orgQuery = value;
  const q = fold(value).trim();
  const list = document.querySelector('.org-list');
  if (!list) return;
  list.classList.toggle('finding', !!q);
  let any = false;
  for (const l of list.querySelectorAll('label')) {
    if (l.querySelector('input').checked) continue; // a ticked institution always stays in view
    const miss = !!q && !l.dataset.name.includes(q);
    l.classList.toggle('miss', miss);
    any ||= !miss;
  }
  const none = document.querySelector('.org-none');
  if (none) none.hidden = !q || any;
}

function activeFiltersHtml(st) {
  const chips = [];
  for (const f in st.sel) {
    for (const v of st.sel[f]) {
      const label = f === 'org' ? `Institution: ${orgLabel(v)}` : `${facetDef(f).label}: ${valueLabel(f, v)}`;
      chips.push(`<a class="x" href="${toggleHref(st, f, v)}" data-keep title="Remove this filter">${esc(label)}</a>`);
    }
  }
  if (!chips.length) return '';
  const clear = Object.fromEntries([...FACETS, 'listing', 'org', 'n'].map((f) => [f, null]));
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
function authorsHtml(authors, max = 8, terms, aff) {
  const shown = authors.slice(0, max).map((a, i) => `<a href="${authorHref(a)}" title="Papers, affiliations and co-authors of ${esc(a)}">${mark(a, terms)}</a>${
    aff?.by?.[i] ? `<sup>${aff.by[i].map((j) => j + 1).join(',')}</sup>` : ''}`);
  const more = authors.length - shown.length;
  return `<p class="authors">${shown.join(', ')}${more > 0 ? ` and ${more} more` : ''}</p>`;
}
// One line of institutions under the authors; the full affiliation text is in the tooltip.
function affHtml(p, max = 4) {
  const a = p.aff;
  if (!a?.list?.length) return '';
  const seen = new Map();
  a.inst.forEach((name, i) => {
    const k = instKey(name);
    if (!seen.has(k)) seen.set(k, [name, []]);
    seen.get(k)[1].push(a.list[i]);
  });
  const items = [...seen.values()];
  const shown = items.slice(0, max).map(([name, texts]) => `<a href="${instHref(name)}" title="${esc(texts.join('\n'))}">${esc(name)}</a>`);
  return `<p class="affs">${shown.join(' · ')}${items.length > max ? ` and ${items.length - max} more` : ''}</p>`;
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
function summaryCard(p, st, terms, showDate = true) {
  return `<article class="paper">
    <h3><a href="${paperHref(p.id)}">${mark(p.title, terms)}</a>${badges(p)}</h3>
    ${authorsHtml(p.authors, 8, terms)}${affHtml(p)}
    ${tagChips(p, st)}
    ${p.summary ? `<p class="summary">${mark(p.summary, terms)}</p>` : ''}
    ${p.keywords?.length ? `<p class="kw">Keywords: ${p.keywords.map((k) => mark(k, terms)).join(' · ')}</p>` : ''}
    ${p.abstract ? `<details class="abs"><summary>Authors' abstract</summary><p>${tex(p.abstract)}</p></details>` : ''}
    ${p.date && showDate ? `<p class="kw">Announced ${esc(shortDate(p.date))} ${p.date.slice(0, 4)}</p>` : ''}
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
    ${authorsHtml(p.authors, 4)}${affHtml(p)}${tagChips(p, st)}${factsTable(p)}${linksHtml(p)}</article>`;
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
function shortlistHtml(papers, st, limit = Infinity) {
  const pr = loadProfile();
  if (profileEmpty(pr)) {
    const page = papers.slice(0, limit);
    return profileHtml(pr) + `<p class="count-line">The neutral profile gives every paper the same score, so the list is in arXiv's order. Set a few weights or keywords above to rank it.</p>`
      + page.map((p) => summaryCard(p, st)).join('') + moreLink(papers.length, page.length, st);
  }
  const scored = papers.map((p, i) => ({ p, i, ...scorePaper(p, pr) })).sort((a, b) => b.score - a.score || a.i - b.i);
  const top = scored.filter((s) => s.score > 0);
  const rest = scored.filter((s) => s.score <= 0);
  const row = (s, n) => `<article class="paper rank"><div class="score"><b>${signed(s.score)}</b><span>${n ? '#' + n : 'score'}</span></div><div class="body">
    <h3><a href="${paperHref(s.p.id)}">${tex(s.p.title)}</a>${badges(s.p)}</h3>${authorsHtml(s.p.authors, 4)}${affHtml(s.p)}${tagChips(s.p, st)}
    <p class="summary">${tex(s.p.summary)}</p>
    ${s.p.date ? `<p class="kw">Announced ${esc(shortDate(s.p.date))} ${s.p.date.slice(0, 4)}</p>` : ''}
    ${s.why.length ? `<p class="why">Why: ${s.why.map(([l, w]) => `${esc(l)} ${signed(w)}`).join(', ')}</p>` : ''}${linksHtml(s.p)}</div></article>`;
  return profileHtml(pr)
    + `<p class="count-line">${plural(top.length, 'paper')} with a positive score, most relevant first.</p>`
    + top.slice(0, limit).map((s, i) => row(s, i + 1)).join('') + moreLink(top.length, Math.min(top.length, limit), st)
    + (rest.length ? `<details class="more"><summary class="divider">${plural(rest.length, 'other paper')} with a score of zero or less</summary>${rest.slice(0, limit).map((s) => row(s, 0)).join('')}${
      rest.length > limit ? `<p class="small muted">The first ${limit} are shown.</p>` : ''}</details>` : '');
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

const viewTabs = (st) => `<nav class="tabs" aria-label="Views">${VIEWS.map(([v, label]) => `<a href="${href({ view: v === 'summaries' ? null : v, n: null })}" ${st.view === v ? 'aria-current="page"' : ''}>${label}</a>`).join('')}</nav>`;

async function dayPage(st, alive) {
  if (st.days) return multiDayPage(st, alive);
  setTab(st.view === 'shortlist' ? 'shortlist' : 'day');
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
      <select class="btn" id="day-select" aria-label="Go to day">${options}</select>
      <a class="btn" href="${href({ page: 'dates', n: null })}" title="Show several days or a date range together">Select dates</a></div>
    ${viewTabs(st)}`;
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
  const scope = st.days;
  const inScope = scope ? new Set(scope) : null;
  const months = scope ? META.months.filter((m) => scope.some((d) => d.startsWith(m))) : META.months;
  const within = scope?.length ? ` Within ${esc(daysLabel(scope))} (<a href="${href({ days: null, n: null })}">search all dates</a>).` : '';
  let hits = [];
  const draw = (done) => {
    const shown = hits.filter((h) => matches(h.p, st.sel));
    const page = shown.slice(0, st.n);
    const progress = done < months.length ? ` Searching… ${done} of ${plural(months.length, 'month')} so far.` : '';
    const head = `<h1>Search results</h1><p class="count-line">${plural(shown.length, 'paper')} for <b>${esc(st.q)}</b> in titles, summaries, keywords and authors.${within}${progress}</p>`;
    const more = shown.length > page.length ? `<p class="more"><a class="btn" href="${href({ n: st.n + PAGE_SIZE })}" data-keep>Show ${Math.min(PAGE_SIZE, shown.length - page.length)} more</a></p>` : '';
    const body = page.length ? page.map((h) => summaryCard(h.p, st, terms)).join('') + more
      : (done < months.length ? '' : '<p class="empty">Nothing found. All words must match; put a phrase in "quotes" to match it exactly.</p>');
    main.innerHTML = listLayout(hits.map((h) => h.p), st, head, body);
  };
  if (!terms.length) { main.innerHTML = '<p class="empty">Type one or more words to search.</p>'; return; }
  if (scope && !scope.length) { main.innerHTML = noDays(); return; }
  main.innerHTML = '<p class="loading">Searching…</p>';
  for (let i = 0; i < months.length; i++) {
    const rows = await load(`search/${months[i]}.json`);
    if (!alive()) return;
    for (const r of rows) {
      if (inScope && !inScope.has(r.d)) continue;
      const f = r._f || (r._f = [fold(r.t), fold(r.k.join(' | ')), fold(r.a.join(' | ')), fold(r.s)]);
      let score = 0;
      for (const t of terms) {
        const s = (f[0].includes(t) ? 5 : 0) + (f[1].includes(t) ? 3 : 0) + (f[2].includes(t) ? 3 : 0) + (f[3].includes(t) ? 1 : 0);
        if (!s) { score = 0; break; }
        score += s;
      }
      if (score) hits.push({ score, p: { id: r.id, date: r.d, title: r.t, authors: r.a, keywords: r.k, summary: r.s, tags: r.g, cross: r.x, aff: r.f } });
    }
    hits.sort((a, b) => b.score - a.score || (a.p.date < b.p.date ? 1 : a.p.date > b.p.date ? -1 : 0) || (a.p.id < b.p.id ? 1 : -1));
    draw(i + 1);
  }
  if (!months.length) draw(0);
}

function affSection(p) {
  const a = p.aff;
  if (!a) return `<h2>Affiliations</h2><p class="small muted">None shown: affiliations are read from the paper's arXiv HTML version, and none has been read for this paper.</p>`;
  if (!a.list?.length) return `<h2>Affiliations</h2><p class="small muted">The paper's arXiv HTML version marks no affiliations.</p>`;
  const unmatched = a.by.filter((x) => !x).length;
  return `<h2>Affiliations</h2><ol class="afflist">${a.list.map((t, i) => `<li>${esc(t)} <a class="small" href="${instHref(a.inst[i])}" title="All papers listing ${esc(a.inst[i])}">${esc(a.inst[i])} →</a></li>`).join('')}</ol>
    <p class="small muted">As marked in the paper's arXiv HTML version (arXiv's metadata has no affiliations). The numbers after the author names tie authors to these entries by name${
      unmatched ? `; ${plural(unmatched, 'author')} could not be tied to an entry` : ''}.</p>`;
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
    ${authorsHtml(p.authors, 60, null, p.aff)}
    <p class="meta">${meta}</p>
    ${p.comment ? `<p class="meta">Comment: ${tex(p.comment)}</p>` : ''}
    ${p.journal_ref ? `<p class="meta">Journal reference: ${esc(p.journal_ref)}</p>` : ''}
    ${p.doi ? `<p class="meta">DOI: <a href="https://doi.org/${esc(p.doi)}" target="_blank" rel="noopener">${esc(p.doi)}</a></p>` : ''}
    <p class="links"><a class="btn primary" href="https://arxiv.org/abs/${esc(p.id)}" target="_blank" rel="noopener">Abstract on arXiv</a>
      <a class="btn" href="https://arxiv.org/pdf/${esc(p.id)}" target="_blank" rel="noopener">PDF</a>
      <a class="btn" href="${issueUrl(p)}" target="_blank" rel="noopener">Report an error</a></p>
    ${affSection(p)}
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
    ${others.length ? others.map(([name, ids]) => `<h3 class="small"><a href="${authorHref(name)}">${esc(name)}</a></h3><ul class="reflist">${ids.map(titled).join('')}</ul>`).join('') + '<p class="small muted">Matched by name only, so different people with the same name are not told apart.</p>' : '<p class="muted">None yet.</p>'}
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
    <h2>Visits</h2>
    <p>Visits are counted with <a href="https://www.goatcounter.com/" target="_blank" rel="noopener">GoatCounter</a>, which sets no cookies and does not keep IP addresses.
      For each view it records the kind of page (Daily, Search, Affiliations and so on; for a paper, its arXiv id), the screen width, the browser and system, the approximate country,
      and, on the first view of a visit, the web site you came from. The filters, search terms, institutions or authors you look at and your shortlist profile are never sent.</p>
    <h2>Views</h2>
    <p><b>Summaries</b> is the day's listing. <b>Key facts</b> shows the main claim, method, platform and headline numbers of each paper.
      <b>Shortlist</b> ranks the day with a profile of tag weights and keywords that you set; the profile stays in your browser.
      <b>Select dates</b> shows several announcement days, or a date range, together with the same views and filters.
      <b>Affiliations</b> finds papers by institution or author, with the institutions that appear on the same papers and the groups of authors linked by shared papers.
      <b>Trends</b> counts papers per tag over time. Filters and search terms are kept in the address bar, so any view can be bookmarked or shared.</p>
    <h2>Affiliations</h2>
    <p>arXiv's metadata has no affiliations. They are taken from the author block of each paper's HTML version on arXiv, and only where that block marks them as affiliations;
      the text is shown as written. Papers without an HTML version, or whose HTML marks no affiliation, show none.
      To group papers by institution, the part of each affiliation that names the university, institute, laboratory or company is used; the full text stays on the paper page.
      Authors are tied to affiliations by name, and different people with the same name are not told apart.</p>
    <h2>Taxonomy, version ${esc(t.version)}</h2>
    <p>Tags come from a fixed list; the model cannot invent new ones.</p>
    ${FACETS.map((f) => `<h3><span class="dot" style="--c:var(--f-${f})"></span> ${esc(t.facets[f].label)} <span class="muted small">(${t.facets[f].type === 'single' ? 'exactly one' : 'zero or more'})</span></h3>
      <p class="small muted">${esc(t.facets[f].question)}</p><dl>${t.facets[f].values.map((v) => `<dt>${esc(v.label)}</dt><dd>${esc(v.definition)}</dd>`).join('')}</dl>`).join('')}
    <p class="small muted">Source code and data: <a href="https://github.com/${esc(META.repo)}" target="_blank" rel="noopener">github.com/${esc(META.repo)}</a>.</p></div>`;
}

// ---------- several days ----------
// The selection lives in the URL as `days`: dates and ranges of announcement days,
// e.g. days=2026-12-07..2026-12-09,2026-12-11. Only days in the archive count.
const ISO_DAY = /^\d{4}-\d{2}-\d{2}$/;
function parseDays(raw) {
  if (!raw) return null;
  const all = META.days.map((d) => d.date);
  const pick = new Set();
  for (const part of raw.split(',')) {
    const [a, b = a, extra] = part.trim().split('..');
    if (extra !== undefined || !ISO_DAY.test(a) || !ISO_DAY.test(b)) continue;
    const [lo, hi] = a <= b ? [a, b] : [b, a];
    for (const d of all) if (d >= lo && d <= hi) pick.add(d);
  }
  return all.filter((d) => pick.has(d));
}
// The shortest form: runs of consecutive announcement days become ranges.
function daysParam(list) {
  const pick = new Set(list);
  const runs = [];
  let run = null;
  for (const { date } of META.days) {
    if (!pick.has(date)) { run = null; continue; }
    if (run) run[1] = date; else runs.push(run = [date, date]);
  }
  return runs.map(([a, b]) => (a === b ? a : `${a}..${b}`)).join(',');
}
function daysLabel(list) {
  if (list.length === 1) return longDate(list[0]);
  const all = META.days.map((d) => d.date);
  const at = all.indexOf(list[0]);
  const together = all.slice(at, at + list.length).join() === list.join();
  const first = list[0], last = list[list.length - 1];
  const range = `${shortDate(first)}${first.slice(0, 4) !== last.slice(0, 4) ? ' ' + first.slice(0, 4) : ''} to ${shortDate(last)} ${last.slice(0, 4)}`;
  return together ? range : `${list.length} days, ${range.replace(' to ', ' … ')}`;
}
function datesPicker(selected) {
  const days = META.days;
  if (!days.length) return '<p class="empty">No papers have been published yet.</p>';
  const pick = new Set(selected || []);
  const first = days[0].date, last = days[days.length - 1].date;
  const leaving = new URLSearchParams(location.search).get('page') === 'dates' ? { page: null } : {};
  const to = (list) => href({ days: daysParam(list), day: null, n: null, ...leaving });
  const months = new Map();
  for (const d of days) {
    const m = d.date.slice(0, 7);
    months.has(m) ? months.get(m).push(d) : months.set(m, [d]);
  }
  const quick = [];
  if (days.length > 1) quick.push([`Last ${Math.min(5, days.length)} days`, days.slice(-5)]);
  if (days.length > 5) quick.push([`Last ${Math.min(10, days.length)} days`, days.slice(-10)]);
  for (const [m, list] of [...months].reverse().slice(0, 3)) quick.push([fmtDate(m + '-01', { month: 'long', year: 'numeric' }), list]);
  const groups = [...months].reverse().map(([m, list]) => `<fieldset class="month"><legend>${esc(fmtDate(m + '-01', { month: 'long', year: 'numeric' }))}
      <button type="button" class="linkish" data-act="dates-month">tick or untick all</button></legend>
      ${list.map((d) => `<label><input type="checkbox" name="d" value="${d.date}" ${pick.has(d.date) ? 'checked' : ''}>
        <span>${esc(fmtDate(d.date, { weekday: 'short', day: 'numeric' }))}</span><span class="n">${d.n}</span></label>`).join('')}</fieldset>`).join('');
  const from = selected?.length ? selected[0] : days[Math.max(0, days.length - 5)].date;
  const until = selected?.length ? selected[selected.length - 1] : last;
  return `<form id="datepick" class="datepick" autocomplete="off">
    <div class="row"><label>From <input type="date" name="from" min="${first}" max="${last}" value="${from}" required></label>
      <label>to <input type="date" name="to" min="${first}" max="${last}" value="${until}" required></label>
      <button type="button" class="btn primary" data-act="dates-range">Show this range</button></div>
    <div class="row quick"><span class="muted small">Quick choice:</span>${quick.map(([label, list]) => `<a class="btn" href="${to(list.map((d) => d.date))}">${esc(label)}</a>`).join('')}</div>
    <p class="muted small">Or tick single days (the number is the papers announced that day):</p>
    <div class="months">${groups}</div>
    <div class="row"><button type="button" class="btn primary" data-act="dates-pick">Show the ticked days</button>
      <button type="button" class="btn" data-act="dates-none">Untick all</button>
      <span class="datemsg" role="status"></span></div>
    <p class="muted small">The archive runs from ${esc(longDate(first))} to ${esc(longDate(last))}. Up to ${MAX_DAYS} days are listed together;
      search and the Affiliations page accept any selection.</p>
  </form>`;
}
function datesAction(act, el) {
  const form = el.closest('form');
  const boxes = (root) => [...root.querySelectorAll('input[name="d"]')];
  if (act === 'dates-month') {
    const list = boxes(el.closest('fieldset'));
    const on = list.some((b) => !b.checked);
    list.forEach((b) => { b.checked = on; });
    return;
  }
  if (act === 'dates-none') { boxes(form).forEach((b) => { b.checked = false; }); return; }
  let list;
  if (act === 'dates-range') {
    const { from, to } = form.elements;
    list = from.value && to.value ? parseDays(`${from.value}..${to.value}`) : [];
  } else list = boxes(form).filter((b) => b.checked).map((b) => b.value);
  if (!list.length) {
    form.querySelector('.datemsg').textContent = act === 'dates-range' ? 'No announcement day in the archive falls in that range.' : 'Tick at least one day.';
    return;
  }
  const leaving = new URLSearchParams(location.search).get('page') === 'dates' ? { page: null } : {};
  go(href({ days: daysParam(list), day: null, n: null, ...leaving }));
}
function datesPage(st) {
  setTab('dates');
  setTitle('Select dates');
  main.innerHTML = `<h1>Select dates</h1>
    <p class="count-line">See several announcement days, or a date range, on one page, with the same views and filters as the daily page.</p>
    ${datesPicker(st.days || [])}`;
}
const noDays = () => `<p class="empty">None of the dates in the address is an announcement day in the archive. <a href="${href({ days: null, n: null })}">Use all dates</a>.</p>`;
const datePanel = (list) => `<details class="datepanel"><summary class="btn">${list ? 'Change dates' : 'Select dates'}</summary>${datesPicker(list)}</details>`;

async function multiDayPage(st, alive) {
  setTab('dates');
  const list = st.days;
  if (!list.length || list.length > MAX_DAYS) {
    setTitle('Select dates');
    main.innerHTML = `<h1>Select dates</h1><p class="empty">${list.length
      ? `That selection holds ${list.length} announcement days; up to ${MAX_DAYS} are listed together, to keep the page fast. Pick fewer days, or use the search box or the <a href="${href({ page: 'people', n: null })}">Affiliations</a> page, which accept any selection.`
      : 'None of the chosen dates is an announcement day in the archive.'}</p>${datesPicker(list)}`;
    return;
  }
  const loaded = await Promise.all(list.map((d) => load(`day/${d}.json`)));
  if (!alive()) return;
  setTitle(daysLabel(list));
  const papers = [];
  for (const day of loaded.slice().reverse()) for (const p of day.papers) papers.push({ ...p, date: day.date });
  const shown = papers.filter((p) => matches(p, st.sel));
  const perDay = new Map();
  for (const p of shown) perDay.set(p.date, (perDay.get(p.date) || 0) + 1);
  const latest = META.days[META.days.length - 1].date;
  const dayLinks = list.slice().reverse().map((d) => `<a href="${href({ days: null, day: d === latest ? null : d, n: null })}" title="Open ${esc(longDate(d))} on its own">${esc(shortDate(d))} <span class="n">${perDay.get(d) || 0}</span></a>`).join('');
  const head = `<div class="daybar"><h1>${esc(daysLabel(list))}</h1><a class="btn" href="${href({ days: null, n: null })}">Latest day</a></div>
    ${datePanel(list)}${viewTabs(st)}`;
  const cross = shown.filter((p) => p.cross).length;
  const count = `<p class="count-line">${shown.length === papers.length ? plural(papers.length, 'paper') : `${shown.length} of ${plural(papers.length, 'paper')}`}
    over ${plural(list.length, 'announcement day')}: ${shown.length - cross} new, ${cross} cross-listed. Newest day first.</p>
    <p class="daylinks">${dayLinks}</p>`;
  let body;
  if (!shown.length) body = count + '<p class="empty">No paper on these days matches these filters.</p>';
  else if (st.view === 'shortlist') body = count + shortlistHtml(shown, st, st.n);
  else {
    const page = shown.slice(0, st.n);
    let html = '';
    let last = null;
    for (const p of page) {
      if (p.date !== last) {
        last = p.date;
        html += `<h2 class="dayhead">${esc(longDate(p.date))} <span class="muted small">${plural(perDay.get(p.date), 'paper')}</span></h2>`;
      }
      html += st.view === 'facts' ? factsCard(p, st) : summaryCard(p, st, null, false);
    }
    body = count + html + moreLink(shown.length, page.length, st);
  }
  main.innerHTML = listLayout(papers, st, head, body);
}

// ---------- affiliations and author groups ----------
// Built in the browser from the monthly search files of the selected dates (all dates by default).
let peopleCache = { key: null, index: null };
const bump = (m, k, n = 1) => m.set(k, (m.get(k) || 0) + n);
const topOf = (m, k = Infinity) => [...m].sort((a, b) => b[1] - a[1] || String(a[0]).localeCompare(String(b[0]))).slice(0, k);
function buildPeople(rows) {
  const papers = rows.map((r) => ({ id: r.id, date: r.d, title: r.t, authors: r.a, tags: r.g, cross: r.x, aff: r.f }))
    .sort((a, b) => b.date.localeCompare(a.date) || a.cross - b.cross || a.id.localeCompare(b.id));
  const insts = new Map();
  const authors = new Map();
  const parent = new Map();
  const find = (x) => {
    while (parent.get(x) !== x) { parent.set(x, parent.get(parent.get(x))); x = parent.get(x); }
    return x;
  };
  let withAff = 0;
  papers.forEach((p, i) => {
    for (const name of new Set(p.authors)) {
      if (!authors.has(name)) {
        authors.set(name, { name, papers: [], insts: new Map(), coauthors: new Map() });
        parent.set(name, name);
      }
      authors.get(name).papers.push(i);
    }
    p.instKeys = [];
    const a = p.aff;
    if (a?.list?.length) {
      withAff++;
      a.list.forEach((text, j) => {
        const k = instKey(a.inst[j]);
        if (!insts.has(k)) insts.set(k, { key: k, names: new Map(), texts: new Map(), papers: [], authors: new Map(), partners: new Map() });
        const e = insts.get(k);
        bump(e.names, a.inst[j]);
        bump(e.texts, text);
        if (!p.instKeys.includes(k)) { p.instKeys.push(k); e.papers.push(i); }
      });
      for (const k of p.instKeys) for (const o of p.instKeys) if (o !== k) bump(insts.get(k).partners, o);
      const counted = new Set();
      p.authors.forEach((name, n) => {
        if (counted.has(name)) return;
        counted.add(name);
        for (const k of new Set((a.by[n] || []).map((j) => instKey(a.inst[j])))) {
          bump(insts.get(k).authors, name);
          bump(authors.get(name).insts, k);
        }
      });
    }
    const names = [...new Set(p.authors)];
    if (names.length > 1 && names.length <= GROUP_MAX_AUTHORS) {
      for (const name of names.slice(1)) {
        const r = find(name), r0 = find(names[0]);
        if (r !== r0) parent.set(r, r0);
      }
      for (const x of names) for (const y of names) if (x !== y) bump(authors.get(x).coauthors, y);
    }
  });
  for (const e of insts.values()) e.name = topOf(e.names, 1)[0][0];
  const groups = new Map();
  for (const name of authors.keys()) {
    const r = find(name);
    if (!groups.has(r)) groups.set(r, { members: [], papers: new Set() });
    groups.get(r).members.push(name);
    authors.get(name).group = groups.get(r);
  }
  const byPapers = (x, y) => authors.get(y).papers.length - authors.get(x).papers.length || x.localeCompare(y);
  for (const g of groups.values()) {
    for (const m of g.members) for (const i of authors.get(m).papers) g.papers.add(i);
    g.members.sort(byPapers);
  }
  return { papers, insts, authors, groups: [...groups.values()], withAff };
}
const chip = (url, label, n, title) => `<a class="chip" href="${url}"${title ? ` title="${esc(title)}"` : ''}>${esc(label)}${n === undefined ? '' : ` <span class="n">${n}</span>`}</a>`;
const chips = (items, max) => `<p class="chips">${items.slice(0, max).join('')}${items.length > max ? `<span class="muted small">and ${items.length - max} more</span>` : ''}</p>`;
function groupInsts(ix, g) {
  const m = new Map();
  for (const i of g.papers) for (const k of ix.papers[i].instKeys) bump(m, k);
  return m;
}
function paperList(papers, st, head) {
  const shown = papers.filter((p) => matches(p, st.sel));
  const page = shown.slice(0, st.n);
  const body = `<p class="count-line">${shown.length === papers.length ? plural(papers.length, 'paper') : `${shown.length} of ${plural(papers.length, 'paper')}`}, newest first. Open a paper for its summary and key facts.</p>`
    + (page.length ? page.map((p) => summaryCard(p, st)).join('') : '<p class="empty">No paper matches these filters.</p>')
    + moreLink(shown.length, page.length, st);
  return listLayout(papers, st, head, body);
}
async function peoplePage(st, alive) {
  setTab('people');
  const scope = st.days;
  const key = scope ? scope.join() : '*';
  if (scope && !scope.length) { setTitle('Affiliations'); main.innerHTML = '<h1>Affiliations and author groups</h1>' + noDays(); return; }
  if (peopleCache.key !== key) {
    // One month at a time, newest first, from the slim files (no summaries or keywords).
    const months = scope ? META.months.filter((m) => scope.some((d) => d.startsWith(m))) : META.months;
    const inScope = scope ? new Set(scope) : null;
    const rows = [];
    for (let i = 0; i < months.length; i++) {
      main.innerHTML = `<p class="loading">Loading affiliations… ${i} of ${plural(months.length, 'month')}.</p>`;
      const file = await load(`people/${months[i]}.json`);
      if (!alive()) return;
      for (const r of file) if (!inScope || inScope.has(r.d)) rows.push(r);
    }
    peopleCache = { key, index: buildPeople(rows) };
  }
  const ix = peopleCache.index;
  const scopeLine = `<p class="count-line">${scope
    ? `${esc(daysLabel(scope))}: ${plural(ix.papers.length, 'paper')}` : `All ${plural(META.days.length, 'announcement day')}: ${plural(ix.papers.length, 'paper')}`};
    affiliations are marked in the arXiv HTML of ${ix.withAff}.${scope ? ` <a href="${href({ days: null, n: null })}">Use all dates</a>.` : ''}</p>`;
  const form = `<form id="people-search" class="people-search" role="search" autocomplete="off">
    <input name="who" type="search" value="${esc(st.who)}" placeholder="Institution, place or author, e.g. Kansas" aria-label="Institution, place or author">
    <button class="btn primary">Find</button></form>`;
  const top = `${form}${datePanel(scope)}${scopeLine}`;
  const back = `<a class="back" href="${href({ inst: null, author: null, group: null, n: null })}">← ${st.who ? `Results for “${esc(st.who)}”` : 'Affiliations'}</a>`;
  const note = '<p class="small muted">Names and affiliations are matched as written, so one person or institution written two ways counts twice, and two people with the same name count once.</p>';

  if (st.inst) {
    const e = ix.insts.get(instKey(st.inst));
    setTitle(e ? e.name : st.inst);
    if (!e) { main.innerHTML = `${back}${top}<p class="empty">No paper in this selection lists “${esc(st.inst)}”.</p>`; return; }
    const head = `${back}<h1>${esc(e.name)}</h1>${top}
      <details class="abs"><summary>${plural(e.texts.size, 'way')} this affiliation is written in the papers</summary>
        <ul class="reflist">${topOf(e.texts).map(([t, n]) => `<li>${esc(t)} <span class="muted small">(${plural(n, 'time')})</span></li>`).join('')}</ul></details>
      <h2>Authors listed with this affiliation</h2>
      ${e.authors.size ? chips(topOf(e.authors).map(([a, n]) => chip(authorHref(a), a, n)), 40) : '<p class="small muted">No author could be tied to it by name.</p>'}
      <h2>Institutions on the same papers</h2>
      ${e.partners.size ? chips(topOf(e.partners).map(([k, n]) => chip(instHref(ix.insts.get(k).name), ix.insts.get(k).name, n, 'Papers in common')), 30) : '<p class="small muted">None: no paper here lists another institution.</p>'}
      ${note}<h2>Papers</h2>`;
    main.innerHTML = paperList(e.papers.map((i) => ix.papers[i]), st, head);
    return;
  }
  if (st.author || st.group) {
    const name = st.author || st.group;
    const a = ix.authors.get(name);
    setTitle(st.group ? `Author group of ${name}` : name);
    if (!a) { main.innerHTML = `${back}${top}<p class="empty">No paper in this selection has an author written exactly “${esc(name)}”. Try part of the name in the box above.</p>`; return; }
    const g = a.group;
    const gInsts = groupInsts(ix, g);
    const groupHtml = g.members.length > 1
      ? `<p class="small">${plural(g.members.length, 'author')} and ${plural(g.papers.size, 'paper')}, linked through shared papers.
          ${st.group ? '' : `<a href="${scopeHref({ page: 'people', group: name })}">All papers of the group →</a>`}</p>
        ${chips(g.members.map((m) => chip(authorHref(m), m, ix.authors.get(m).papers.length)), st.group ? 300 : 40)}
        ${gInsts.size ? `<h3 class="small">Institutions of the group</h3>${chips(topOf(gInsts).map(([k, n]) => chip(instHref(ix.insts.get(k).name), ix.insts.get(k).name, n)), 30)}` : ''}`
      : `<p class="small muted">None: no co-author on a paper with up to ${GROUP_MAX_AUTHORS} authors in this selection.</p>`;
    const groupNote = `<p class="small muted">An author group is everyone joined to this author by a chain of shared papers in the selected dates. Papers with more than ${GROUP_MAX_AUTHORS} authors do not join a group, so that one large collaboration does not merge everyone.</p>`;
    let head;
    if (st.group) {
      head = `${back}<h1>Author group of ${esc(name)}</h1>${top}<h2>Authors</h2>${groupHtml}${groupNote}${note}<h2>Papers</h2>`;
      main.innerHTML = paperList([...g.papers].sort((x, y) => x - y).map((i) => ix.papers[i]), st, head);
      return;
    }
    head = `${back}<h1>${esc(name)}</h1>${top}
      <h2>Affiliations</h2>
      ${a.insts.size ? chips(topOf(a.insts).map(([k, n]) => chip(instHref(ix.insts.get(k).name), ix.insts.get(k).name, n, 'Papers with this affiliation')), 20)
        : '<p class="small muted">None tied to this name: the papers mark no affiliation, or the name could not be matched to one.</p>'}
      <h2>Co-authors</h2>
      ${a.coauthors.size ? chips(topOf(a.coauthors).map(([c, n]) => chip(authorHref(c), c, n, 'Papers together')), 40) : `<p class="small muted">None on papers with up to ${GROUP_MAX_AUTHORS} authors.</p>`}
      <h2>Author group</h2>${groupHtml}${groupNote}${note}<h2>Papers</h2>`;
    main.innerHTML = paperList(a.papers.map((i) => ix.papers[i]), st, head);
    return;
  }

  // overview, or the results of a search
  setTitle(st.who ? `Affiliations: ${st.who}` : 'Affiliations');
  const terms = instKey(st.who).split(' ').filter(Boolean);
  const hit = (s) => { const f = instKey(s); return terms.every((t) => f.includes(t)); };
  let insts = [...ix.insts.values()];
  if (terms.length) insts = insts.filter((e) => hit(e.name) || [...e.texts.keys()].some(hit));
  insts.sort((x, y) => y.papers.length - x.papers.length || x.name.localeCompare(y.name));
  const instRows = insts.slice(0, terms.length ? 100 : 30).map((e) => `<tr><td><a href="${instHref(e.name)}">${esc(e.name)}</a></td>
    <td>${e.papers.length}</td><td>${e.authors.size}</td><td>${e.partners.size}</td></tr>`).join('');
  const instTable = insts.length ? `<div class="scroll-x"><table class="data"><thead><tr><th>Institution</th><th>Papers</th><th>Authors</th><th>Partner institutions</th></tr></thead>
    <tbody>${instRows}</tbody></table></div>${insts.length > (terms.length ? 100 : 30) ? `<p class="small muted">${plural(insts.length, 'institution')} in all; the first ${terms.length ? 100 : 30} are shown.</p>` : ''}`
    : '<p class="empty">No institution matches.</p>';
  let second;
  if (terms.length) {
    const people = [...ix.authors.values()].filter((a) => hit(a.name)).sort((x, y) => y.papers.length - x.papers.length || x.name.localeCompare(y.name));
    second = `<h2>Authors</h2>${people.length ? chips(people.map((a) => chip(authorHref(a.name), a.name, a.papers.length)), 80) : '<p class="empty">No author matches.</p>'}`;
  } else {
    const groups = ix.groups.filter((g) => g.members.length > 1).sort((x, y) => y.members.length - x.members.length || y.papers.size - x.papers.size).slice(0, 15);
    second = `<h2>Largest author groups</h2>${groups.length ? `<div class="scroll-x"><table class="data"><thead><tr><th>Most active authors</th><th>Authors</th><th>Papers</th><th>Main institutions</th></tr></thead><tbody>
      ${groups.map((g) => `<tr><td><a href="${scopeHref({ page: 'people', group: g.members[0] })}">${esc(g.members.slice(0, 3).join(', '))}</a></td><td>${g.members.length}</td><td>${g.papers.size}</td>
        <td>${topOf(groupInsts(ix, g), 3).map(([k]) => `<a href="${instHref(ix.insts.get(k).name)}">${esc(ix.insts.get(k).name)}</a>`).join(', ') || '<span class="muted">none marked</span>'}</td></tr>`).join('')}
      </tbody></table></div>` : '<p class="empty">No author group yet.</p>'}
      <p class="small muted">An author group is a set of authors joined by chains of shared papers in the selected dates; papers with more than ${GROUP_MAX_AUTHORS} authors do not join groups.
        Over many weeks most active authors end up in one large group; select fewer dates to see smaller ones.</p>`;
  }
  main.innerHTML = `<h1>${terms.length ? `Affiliations and authors matching “${esc(st.who)}”` : 'Affiliations and author groups'}</h1>${top}
    <h2>${terms.length ? 'Institutions' : 'Institutions with the most papers'}</h2>${instTable}${second}${note}`;
}

// ---------- visit counting ----------
// GoatCounter (no cookies, no personal data), on the published site only. No third-party script
// runs: each view is sent straight to the counter's /count address. Path and title are built from
// a fixed list of page kinds only, never from the address as typed or from the page title, so
// filters, search terms, institutions, authors and the shortlist profile can never be sent.
// The site changes views without loading a page, so each view is counted here once, and a filter
// change within a view is not counted again.
const COUNTER = 'https://jafanello.goatcounter.com/count';
const COUNTED_HOST = 'jafanello.github.io';
const COUNTED_PAGES = { trends: 'Trends', status: 'Status', about: 'About', dates: 'Select dates', people: 'Affiliations' };
const ARXIV_ID = /^\d{4}\.\d{4,5}$/;
let lastCounted = null;
function viewKind(st) {
  const base = location.pathname;
  if (st.paper) return ARXIV_ID.test(st.paper) ? [`${base}?paper=${st.paper}`, 'Paper'] : [`${base}?paper`, 'Paper'];
  if (COUNTED_PAGES[st.page]) return [`${base}?page=${st.page}`, COUNTED_PAGES[st.page]];
  if (st.q) return [`${base}?search`, 'Search'];
  if (st.days) return [`${base}?days`, 'Several days'];
  if (st.view === 'shortlist') return [`${base}?view=shortlist`, 'Shortlist'];
  if (st.view === 'facts') return [`${base}?view=facts`, 'Key facts'];
  return [base, 'Daily'];
}
function countView(st) {
  try {
    if (location.hostname !== COUNTED_HOST) return; // never a local preview
    const [path, title] = viewKind(st);
    if (path === lastCounted) return;
    const first = lastCounted === null;
    lastCounted = path;
    const q = new URLSearchParams({ p: path, t: title, s: String(window.screen?.width || ''), rnd: Math.random().toString(36).slice(2, 7) });
    // Where the visit came from: another web site's address without its query, on the first view only.
    const r = first && document.referrer ? new URL(document.referrer) : null;
    if (r && /^https?:$/.test(r.protocol) && r.hostname !== location.hostname) q.set('r', r.origin + r.pathname);
    const url = `${COUNTER}?${q}`;
    if (!navigator.sendBeacon?.(url)) new Image().src = url;
  } catch { /* counting must never break the page */ }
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
    else if (st.page === 'dates') datesPage(st);
    else if (st.page === 'people') await peoplePage(st, alive);
    else if (st.q) await searchPage(st, alive);
    else await dayPage(st, alive);
  } catch (err) {
    if (!alive()) return;
    console.error(err);
    main.innerHTML = `<p class="empty">This page could not be loaded (${esc(err.message)}). <a href="./">Go to the latest day</a>.</p>`;
  }
  if (!alive()) return;
  countView(readState());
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
    } else if (act.dataset.act === 'org-all') {
      orgAll = !orgAll;
      document.querySelector('.org-list')?.classList.toggle('all', orgAll);
      act.textContent = orgAll ? 'Show fewer' : `Show all ${document.querySelectorAll('.org-list label').length}`;
    } else if (act.dataset.act.startsWith('dates-')) datesAction(act.dataset.act, act);
    else profileAction(act.dataset.act, act);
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
document.addEventListener('input', (e) => {
  if (e.target.matches?.('.org-find')) orgFind(e.target.value);
});
document.addEventListener('keydown', (e) => {
  if (e.key === 'Enter' && e.target.id === 'kw-term') { e.preventDefault(); profileAction('kw-add'); }
});
document.getElementById('search').addEventListener('submit', (e) => {
  e.preventDefault();
  const q = document.getElementById('q').value.trim();
  if (q) go(href({ q, days: new URLSearchParams(location.search).get('days') }, true));
});
document.addEventListener('submit', (e) => {
  const form = e.target;
  if (form.id === 'people-search') {
    e.preventDefault();
    const who = form.elements.who.value.trim();
    go(href({ who: who || null, inst: null, author: null, group: null, n: null }));
  } else if (form.id === 'datepick') {
    e.preventDefault();
    datesAction('dates-range', form.querySelector('[data-act="dates-range"]'));
  }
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
