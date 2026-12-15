(() => {
'use strict';
const $ = (s, r = document) => r.querySelector(s);
const el = (tag, cls, html) => { const e = document.createElement(tag); if (cls) e.className = cls; if (html != null) e.innerHTML = html; return e; };
const MONTHS = ['يناير','فبراير','مارس','أبريل','مايو','يونيو','يوليو','أغسطس','سبتمبر','أكتوبر','نوفمبر','ديسمبر'];
const QN = ['الأول','الثاني','الثالث','الرابع'];
const MINUS = '−';
const SERIES_VARS = ['--s1','--s2','--s3','--s4','--s5','--s6'];
const fmt = (v, d = 1) => v == null || isNaN(v) ? '–' : (v < 0 && Math.abs(v) >= Math.pow(10, -d) / 2 ? MINUS : '') + Math.abs(v).toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d });
const ltr = s => `<bdi dir="ltr">${s}</bdi>`;
const RLM = '\u200f';
const plabel = p => {
  if (/^\d{4}-\d{2}$/.test(p)) return MONTHS[+p.slice(5) - 1] + ' ' + p.slice(0, 4);
  const q = /^(\d{4})-Q(\d)$/.exec(p); if (q) return 'الربع ' + QN[q[2] - 1] + ' ' + q[1];
  return p;
};
const pshort = p => {
  if (/^\d{4}-\d{2}$/.test(p)) return '\u200e' + (+p.slice(5)) + '/' + p.slice(0, 4) + '\u200e';   // 9/2025: a numeric month never reads as another word (the 3-letter cuts did)
  const q = /^(\d{4})-Q(\d)$/.exec(p); if (q) return 'ر' + q[2] + RLM + ' ' + q[1];
  return p;
};
const dlabel = iso => { if (!iso) return null; const [y, m, d] = iso.split('-'); return `${+d} ${MONTHS[+m - 1]} ${y}`; };
const shortUnit = u => !u ? '' : u.startsWith('%') ? '%' : u.startsWith('نقطة مئوية') ? ' نقطة مئوية' : ' ' + u.split(' لكل ')[0];
const cardUnit = u => !u ? '' : u === '%' ? '%' : u.split(' لكل ')[0];
const decimalsFor = u => (u && /مرفق|مشتغل/.test(u)) ? 0 : (u && /ريال/.test(u)) ? 2 : 1;      // counts are whole numbers
const ARROW = {
  up: '<svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true"><path d="M7 2l5 8H2z" fill="currentColor"/></svg>',
  down: '<svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true"><path d="M7 12L2 4h10z" fill="currentColor"/></svg>',
  flat: '<svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true"><path d="M2 7h10" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>'
};
const dirOf = v => v == null || Math.abs(v) < 0.005 ? 'flat' : v > 0 ? 'up' : 'down';
const deltaFrom = (c, dir, dec) => {
  const word = dir === 'up' ? 'ارتفاع' : dir === 'down' ? 'انخفاض' : 'دون تغيّر';
  const unit = c.kind === 'pp' ? 'نقطة مئوية' : '%';
  return `<span class="delta" title="${c.ref ? 'مقارنة بـ ' + plabel(c.ref) : ''}">${ARROW[dir]}<span aria-label="${word}">${ltr(fmt(Math.abs(c.value), dec))}</span><span class="u">${unit}</span>${c.basis ? `<span class="basis">${c.basis}</span>` : ''}</span>`;
};
// the arrow's size carries the same number of decimals as the headline reading, so a computed 1.18 is never padded or rounded differently from it
const deltaHTML = (h, all) => deltaFrom(h.change, h.direction, decimalsFor(h.unit)) + (all ? (h.also || []).map(a => deltaFrom(a, dirOf(a.value), decimalsFor(h.unit))).join('') : '');

/* ------------------------------------------------------------ home */
let HOME = null;
const cache = {};
const getReport = id => cache[id] || (cache[id] = fetch(`data/reports/${id}.json`).then(r => { if (!r.ok) throw new Error(r.status); return r.json(); }));

async function init() {
  try { HOME = await (await fetch('data/home.json')).json(); }
  catch (e) { $('#home').innerHTML = '<p class="empty">تعذّر تحميل البيانات.</p>'; return; }
  const main = $('#home');
  main.innerHTML = '';
  main.append(sectorBox());
  if (HOME.quick_read) main.append(quickRead(HOME.quick_read));
  if (HOME.news) main.append(newsBlock(HOME.news));
  if (HOME.releases) main.append(releaseStrip(HOME.releases));
  for (const g of HOME.groups) {
    const sec = el('section', 'group g-' + g.id);
    sec.append(el('h2', null, g.name_ar));
    const grid = el('div', 'grid');
    for (const c of g.cards) grid.append(card(c, g.id));
    sec.append(grid); main.append(sec);
  }
  $('#stamp').textContent = 'آخر تحديث: ' + dlabel(HOME.generated_at.slice(0, 10));
  route();
}

const arDate = d => { try { return new Date(d + 'T00:00:00').toLocaleDateString('ar-SA-u-nu-latn-ca-gregory', { day: 'numeric', month: 'long', year: 'numeric' }); } catch (e) { return d; } };
function newsItem(it) {          // title, date, GASTAT's own lead (verbatim) and the link to the full news item; the cards it is about link to the cards
  const a = el('article', 'ni');
  const h = el('h3'); const l = el('a', null, it.title); l.href = it.url; l.target = '_blank'; l.rel = 'noopener'; h.append(l);
  a.append(h, el('div', 'ni-d', arDate(it.date)), el('p', 'ni-l', it.lead));
  const f = el('div', 'ni-f'); const more = el('a', null, 'اقرأ الخبر كاملاً'); more.href = it.url; more.target = '_blank'; more.rel = 'noopener'; f.append(more);
  for (const c of it.cards || []) { const t = el('a', 'ni-c', c.name_ar); t.href = '#' + c.id; f.append(t); }
  a.append(f); return a;
}
function newsBlock(n) {          // the latest in-scope news on the home page, after «قراءة سريعة»
  const box = el('section', 'news'); box.setAttribute('aria-label', n.title);
  box.append(el('h2', null, n.title));
  for (const it of n.items) box.append(newsItem(it));
  const m = el('a', 'ni-more', n.more); m.href = '#news'; box.append(m);
  return box;
}
function releaseStrip(r) {       // releases due in the next days for the platform's cards, each linking to its card
  const box = el('section', 'rs'); box.setAttribute('aria-label', r.title);
  box.append(el('h2', null, r.title), el('span', 'rs-n', `خلال ${r.days} يوماً`));
  const ul = el('ul', 'rs-l');
  for (const it of r.items) {
    const a = el('a', 'rs-i'); a.href = '#' + it.card; a.title = it.title_ar;
    a.append(el('span', 'rs-d', it.days === 0 ? 'اليوم' : it.days === 1 ? 'غداً' : arDate(it.date).replace(/\s?\d{4}.*$/, '')), el('span', 'rs-c', it.name_ar));
    const li = el('li'); li.append(a); ul.append(li);
  }
  box.append(ul); return box;
}
async function openNews() {
  lastFocus = null; hideTip();
  const ov = $('#overlay'), body = $('#sheet-body'), sheet = $('.sheet', ov);
  body.innerHTML = '<p class="empty">جارٍ التحميل…</p>';
  ov.hidden = false; document.body.style.overflow = 'hidden'; sheet.focus({ preventScroll: true });
  sheet.className = 'sheet g-prices';
  try {
    const d = await (await fetch('data/news.json')).json();
    if (ov.hidden) return;
    body.innerHTML = '';
    body.append(el('h2', null, d.title));
    const bar = el('div', 'nf'), list = el('div', 'nl'); let all = false;
    const draw = () => {
      list.innerHTML = '';
      const items = d.items.filter(i => all || i.in_scope);
      items.sort((a, b) => (b.in_scope - a.in_scope) || (a.date < b.date ? 1 : -1));
      for (const it of items) list.append(newsItem(it));
      cnt.textContent = all ? `${d.count} خبراً، المرتبطة بالبطاقات أولاً` : `${d.in_scope} خبراً مرتبطاً بالبطاقات`;
      b1.setAttribute('aria-pressed', String(!all)); b2.setAttribute('aria-pressed', String(all));
    };
    const b1 = el('button', 'chip', 'المرتبطة بالبطاقات'), b2 = el('button', 'chip', 'كل الأخبار'), cnt = el('span', 'nf-c');
    b1.type = b2.type = 'button';
    b1.addEventListener('click', () => { all = false; draw(); }); b2.addEventListener('click', () => { all = true; draw(); });
    bar.append(b1, b2, cnt); body.append(bar, list); draw();
    const src = el('p', 'ni-src'); src.innerHTML = `المصدر: <a href="${d.source}" target="_blank" rel="noopener">أخبار الهيئة العامة للإحصاء</a>`; body.append(src);
  } catch (e) { body.innerHTML = '<p class="empty">تعذّر تحميل الأخبار.</p>'; }
}

/* ------------------------------------------------------------ sectors (round 10): search box, the list of sectors, and the story page of a sector */
const anorm = s => (s || '').normalize('NFKC').replace(/[ً-ٰـ]/g, '').replace(/[أإآٱ]/g, 'ا').replace(/ى/g, 'ي').replace(/ة/g, 'ه').replace(/ؤ/g, 'و').replace(/ئ/g, 'ي').replace(/[^\p{L}\p{N}\s]/gu, ' ').replace(/\s+/g, ' ').trim().toLowerCase();
let SECIDX = null;
const secIndex = () => SECIDX || (SECIDX = fetch('data/sectors/index.json').then(r => r.json()));
function secScore(sec, q) {
  const qt = q.split(' ').filter(Boolean); if (!qt.length) return 0;
  let best = 0; const toks = new Set();
  for (const t of sec.terms) {
    const tt = t.split(' '); tt.forEach(x => toks.add(x));
    if (t === q) best = Math.max(best, 4);
    else if (t.startsWith(q)) best = Math.max(best, 3);
    else if (qt.every(w => tt.some(x => x.startsWith(w)))) best = Math.max(best, 2);
  }
  if (!best && qt.every(w => [...toks].some(x => x.startsWith(w)))) best = 1;
  return best;
}
function sectorBox() {
  const box = el('section', 'sb'); box.setAttribute('aria-label', 'الأنشطة الاقتصادية');
  box.innerHTML = '<h2>الأنشطة الاقتصادية</h2><p class="sb-sub">اختر نشاطاً (مثل التعدين) لتقرأ قصته بالأرقام من بيانات الهيئة.</p>';
  const row = el('div', 'sb-row'), wrap = el('div', 'sb-in'), inp = el('input'), list = el('ul', 'sb-list'), btn = el('button', 'chip', 'الأنشطة المتاحة');
  inp.type = 'search'; inp.placeholder = 'ابحث عن نشاط: تعدين، فنادق، بناء…'; inp.setAttribute('role', 'combobox'); inp.setAttribute('aria-expanded', 'false'); inp.setAttribute('aria-autocomplete', 'list'); inp.setAttribute('aria-label', 'ابحث عن نشاط اقتصادي'); inp.autocomplete = 'off';
  list.setAttribute('role', 'listbox'); list.hidden = true; btn.type = 'button'; btn.setAttribute('aria-expanded', 'false');
  wrap.append(inp, list); row.append(wrap, btn); box.append(row);
  const all = el('div', 'sb-all'); all.hidden = true; box.append(all);
  let cur = -1, hits = [];
  const go = id => { list.hidden = true; inp.setAttribute('aria-expanded', 'false'); location.hash = 'sector/' + id; };
  const draw = () => {
    list.innerHTML = ''; hits.forEach((h, i) => { const li = el('li', i === cur ? 'on' : '', `<b>${h.short_ar}</b><small>${h.name_ar}${h.parent ? '' : ' · ' + h.coverage}</small>`); li.setAttribute('role', 'option'); li.addEventListener('mousedown', e => { e.preventDefault(); go(h.id); }); list.append(li); });
    list.hidden = !hits.length; inp.setAttribute('aria-expanded', String(!!hits.length));
  };
  inp.addEventListener('input', async () => {
    const q = anorm(inp.value); cur = -1;
    if (!q) { hits = []; return draw(); }
    const ix = await secIndex();
    hits = ix.sectors.map(s => [s, secScore(s, q)]).filter(x => x[1]).sort((a, b) => b[1] - a[1] || (a[0].parent ? 1 : 0) - (b[0].parent ? 1 : 0)).slice(0, 8).map(x => x[0]);
    if (!hits.length) { list.innerHTML = '<li class="none">لا يوجد نشاط بهذا الاسم</li>'; list.hidden = false; return; }
    draw();
  });
  inp.addEventListener('keydown', e => {
    if (e.key === 'ArrowDown') { cur = Math.min(hits.length - 1, cur + 1); draw(); e.preventDefault(); }
    else if (e.key === 'ArrowUp') { cur = Math.max(0, cur - 1); draw(); e.preventDefault(); }
    else if (e.key === 'Enter' && hits.length) { go(hits[Math.max(0, cur)].id); e.preventDefault(); }
    else if (e.key === 'Escape') { list.hidden = true; }
  });
  inp.addEventListener('blur', () => setTimeout(() => { list.hidden = true; }, 120));
  btn.addEventListener('click', async () => {
    const open = all.hidden; all.hidden = !open; btn.setAttribute('aria-expanded', String(open));
    if (open && !all.childElementCount) {
      const ix = await secIndex();
      for (const s of ix.sectors.filter(x => !x.parent)) {
        const a = el('a', 'sb-chip'); a.href = '#sector/' + s.id;
        a.innerHTML = `<b>${s.short_ar}</b><small>${s.coverage}</small>`;
        all.append(a);
        for (const c of s.children || []) { const k = ix.sectors.find(x => x.id === c); const b = el('a', 'sb-chip sub'); b.href = '#sector/' + k.id; b.innerHTML = `<b>${k.short_ar}</b><small>جزء من ${s.short_ar} · ${k.coverage}</small>`; all.append(b); }
      }
    }
  });
  return box;
}
const SECTOR_CACHE = {};
const getSector = id => SECTOR_CACHE[id] || (SECTOR_CACHE[id] = fetch(`data/sectors/${id}.json`).then(r => { if (!r.ok) throw new Error(r.status); return r.json(); }));
async function openSector(id) {
  lastFocus = null; hideTip();
  const ov = $('#overlay'), body = $('#sheet-body'), sheet = $('.sheet', ov);
  body.innerHTML = '<p class="empty">جارٍ التحميل…</p>';
  ov.hidden = false; document.body.style.overflow = 'hidden'; sheet.focus({ preventScroll: true });
  sheet.className = 'sheet g-growth';
  try {
    const [s, ix] = await Promise.all([getSector(id), secIndex()]);
    if (ov.hidden) return;
    renderSector(s, ix, body);
  } catch (e) { body.innerHTML = '<p class="empty">تعذّر تحميل صفحة النشاط.</p>'; }
}
function renderSector(s, ix, body) {
  body.innerHTML = '';
  const meta = ix.sectors.find(x => x.id === s.id);
  const head = el('div', 'rep-head');
  head.innerHTML = `<h2 id="sheet-title">${s.short_ar}</h2><p class="sec-en" dir="ltr">${s.name_en} · ISIC4 ${s.isic}</p><p class="cov" title="الأقسام التي فيها بيانات منشورة لهذا النشاط، من أصل سبعة أقسام بيانات">${s.coverage.text}</p>`;
  body.append(head);
  if (s.opening) {
    const o = el('p', 'sent opening', s.opening.text);
    const d = el('details', 'refs'); d.innerHTML = `<summary>المصدر</summary>` + s.opening.refs.map(r => `<span>${r[0]} · ورقة ${r[1]} · خلية ${r[2] || '–'} · ${plabel(r[3])}: ${ltr(fmt(r[4], Math.abs(r[4]) >= 1000 ? 0 : 1))}</span>`).join('');
    o.append(d); body.append(o);
  }
  const fam = meta.parent ? ix.sectors.find(x => x.id === meta.parent) : meta;          // mining: the whole section and its two parts
  if (fam.children && fam.children.length) {
    const bar = el('div', 'sec-toggle'); bar.setAttribute('role', 'group'); bar.setAttribute('aria-label', 'تفصيل النشاط');
    for (const k of [fam.id, ...fam.children]) {
      const m = ix.sectors.find(x => x.id === k), a = el('a', 'chip', k === fam.id ? `${m.short_ar} (الكل)` : m.short_ar);
      a.href = '#sector/' + k; a.setAttribute('aria-pressed', String(k === s.id)); bar.append(a);
    }
    if (fam.id === 'B') bar.append(el('p', 'sec-note', 'تفصل الهيئة النفط الخام والغاز الطبيعي عن بقية التعدين في الناتج المحلي والتجارة؛ وفي صفحة التعدين يأتي المجموع أولاً ثم كل نشاط فرعي في سطره.'));
    body.append(bar);
  }
  const dl = el('div', 'sec-dl'); const a = el('a', 'chip dl', 'تنزيل ملف Excel لهذا النشاط'); a.href = s.xlsx; a.setAttribute('download', ''); dl.append(a);
  dl.append(el('span', 'sec-dl-n', 'أوراق: كل قسم، ثم «المصادر» و«غير متوفر».')); body.append(dl);
  CUR = { name_ar: 'نشاط ' + s.short_ar, release_date: s.generated_at ? s.generated_at.slice(0, 10) : '', period: '' };
  for (const sec of s.sections) {
    const w = el('section', 'ss ss-' + sec.id + (sec.status === 'missing' ? ' na' : ''));
    w.append(el('h3', null, sec.title));
    if (sec.status === 'broader' && sec.broader && sec.broader.length) w.append(el('p', 'tag-broader', 'ضمن مجموعة أوسع: ' + sec.broader.join('، ')));
    if (sec.status === 'missing') { w.append(el('p', 'na-line', sec.missing_line)); body.append(w); continue; }
    for (const x of sec.sentences) {
      const p = el('p', 'sent' + (x.missing ? ' na-line' : '') + (x.group ? ' grp' : '') + (x.component ? ' comp' : ''));
      if (x.group_id) { const g = el('a', 'grp-l', x.group + ': '); g.href = '#sector/' + x.group_id; p.append(g); p.append(document.createTextNode(x.text.startsWith(x.group + ':') ? x.text.slice(x.group.length + 1).trim() : x.text)); } else p.append(document.createTextNode(x.text));
      if (x.broader && sec.status !== 'broader') p.append(el('span', 'tag-broader inline', 'ضمن مجموعة أوسع: ' + x.broader));
      if (x.refs && x.refs.length) {
        const d = el('details', 'refs'); d.innerHTML = `<summary>المصدر</summary>` + x.refs.map(r => `<span>${r[0]} · ورقة ${r[1]} · خلية ${r[2] || '–'} · ${plabel(r[3])}: ${ltr(fmt(r[4], Math.abs(r[4]) >= 1000 ? 0 : 1))}</span>`).join('') + (x.computed ? '<span class="cmp">النسبة أو الفرق محسوب هنا من الأرقام أعلاه، وليس رقماً منشوراً بذاته.</span>' : '');
        p.append(d);
      }
      w.append(p);
    }
    if (sec.id === 'what' && sec.children && sec.children.length) {
      const ch = el('p', 'kids', 'الأنشطة الفرعية: ');
      sec.children.forEach((k, i) => { const a = el('a', null, k.short); a.href = '#sector/' + k.id; if (i) ch.append(document.createTextNode('، ')); ch.append(a); });
      w.append(ch);
    }
    if (sec.id === 'what') {
      const d = sec.definition, q = el('div', 'defn');
      q.innerHTML = `<p dir="ltr" lang="en">${d.text_en}</p><p class="q">${d.text_ar ? d.text_ar : 'التعريف العربي من دليل الهيئة غير متاح بعد؛ النص أعلاه من تصنيف الأمم المتحدة (ISIC Rev. 4) المعتمد أساساً لتصنيف الهيئة.'}</p><p class="q">المصدر: ${d.source}</p>`;
      w.append(q);
    }
    if (sec.chart) { const c = sec.chart; if (c.kind === 'line') c.series.forEach(x => x.points = x.points.map(p => [p[0], p[1]])); w.append(chart2(c)); }
    if (sec.note) w.append(el('p', 'note', sec.note));
    body.append(w);
  }
  const f = el('p', 'sec-src', `المصدر: الهيئة العامة للإحصاء. كل جملة مبنية من أرقام منشورة في جداولها، والنسب المحسوبة تحمل ملاحظة بذلك.`); body.append(f);
}
function quickRead(q) {          // «قراءة سريعة»: the first sentences of every card's «نظرة سريعة», grouped by theme; each sentence links to its card
  const box = el('section', 'qr'); box.setAttribute('aria-label', q.title);
  box.append(el('h2', null, q.title));
  for (const g of q.groups) {
    const blk = el('div', 'qr-g');
    blk.append(el('h3', null, g.name_ar));
    if (g.link) blk.append(el('p', 'qr-link', g.link));
    for (const it of g.items) {
      const p = el('p', 'qr-t');
      for (const s of it.sentences) p.append(el('span', null, s.replace(/(\d[\d.,]*%)/g, m => '\u202A' + m + '\u202C') + ' '));
      const a = el('a', 'qr-src', '← ' + it.name); a.href = '#' + it.card; p.append(a);
      blk.append(p);
    }
    box.append(blk);
  }
  box.append(el('div', 'qr-note', q.note));
  return box;
}

function card(c, gid) {
  const h = c.headline || { label: plabel(c.face.period), value: c.face.count, unit: 'سلعة وخدمة' };
  const d = el('div', 'card g-' + gid);
  d.tabIndex = 0; d.setAttribute('role', 'button'); d.dataset.id = c.id;
  d.setAttribute('aria-label', `${c.name_ar}: ${h.label} ${fmt(h.value, c.headline ? decimalsFor(h.unit) : 0)} ${cardUnit(h.unit)}`);
  d.innerHTML = `<h3>${c.name_ar}</h3>
    <div class="read"><span class="lab">${h.label}</span><span class="val">${ltr(fmt(h.value, c.headline ? decimalsFor(h.unit) : 0))}<small>${cardUnit(h.unit)}</small></span></div>
    ${c.headline ? deltaHTML(h) : ''}
    ${c.new ? '<span class="badge">جديد</span>' : ''}
    ${c.stale ? '<span class="stale"><i></i>قد تكون البيانات متأخرة</span>' : ''}
    <button class="info" aria-label="معلومات عن التقرير"><svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"><circle cx="12" cy="12" r="9" fill="none" stroke="currentColor" stroke-width="1.6"/><path d="M12 11v6" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/><circle cx="12" cy="7.6" r="1.1" fill="currentColor"/></svg></button>`;
  d.addEventListener('click', e => { if (e.target.closest('.info')) return; openReport(c.id, d); });
  d.addEventListener('keydown', e => { if ((e.key === 'Enter' || e.key === ' ') && e.target === d) { e.preventDefault(); openReport(c.id, d); } });
  const tipText = () => `<b>آخر إصدار:</b> ${dlabel(c.release_date) || '–'}<br><b>الإصدار القادم:</b> ${dlabel(c.next_release) || 'غير معلن'}<br>${c.description_ar}`;
  d.addEventListener('mouseenter', () => { if (matchMedia('(hover:hover)').matches) showTip(d, tipText()); });
  d.addEventListener('mouseleave', hideTip);
  d.addEventListener('focus', () => { if (matchMedia('(hover:hover)').matches) showTip(d, tipText()); });
  d.addEventListener('blur', hideTip);
  $('.info', d).addEventListener('click', e => { e.stopPropagation(); const t = $('#tip'); if (!t.hidden && t.dataset.for === c.id) hideTip(); else showTip(d, tipText(), true); });
  return d;
}

const tip = () => $('#tip');
function showTip(anchor, html, touch) {
  const t = tip(); t.innerHTML = html; t.hidden = false; t.dataset.for = anchor.dataset.id; t.classList.toggle('touch', !!touch);
  const r = anchor.getBoundingClientRect(), tw = t.offsetWidth, th = t.offsetHeight;
  let x = r.left + r.width / 2 - tw / 2; x = Math.max(8, Math.min(innerWidth - tw - 8, x));
  let y = r.top - th - 8; if (y < 8) y = r.bottom + 8;
  t.style.left = x + 'px'; t.style.top = y + 'px';
}
function hideTip() { tip().hidden = true; }
document.addEventListener('click', e => { if (!e.target.closest('.info') && !e.target.closest('#tip')) hideTip(); });
addEventListener('scroll', hideTip, { passive: true });

/* ------------------------------------------------------------ report sheet */
let lastFocus = null;
async function openReport(id, from) {
  lastFocus = from || null; hideTip();
  const ov = $('#overlay'), body = $('#sheet-body'), sheet = $('.sheet', ov);
  body.innerHTML = '<p class="empty">جارٍ التحميل…</p>';
  ov.hidden = false; document.body.style.overflow = 'hidden'; sheet.focus({ preventScroll: true });
  const grp = HOME.groups.find(g => g.cards.some(c => c.id === id));
  sheet.className = 'sheet g-' + (grp ? grp.id : 'prices');
  if (location.hash !== '#' + id) history.replaceState(null, '', '#' + id);
  try { const rep = await getReport(id); if (ov.hidden) return; render(rep, body); }
  catch (e) { body.innerHTML = '<p class="empty">تعذّر تحميل التقرير.</p>'; }
}
function closeReport() {
  const ov = $('#overlay'); if (ov.hidden) return;
  ov.hidden = true; document.body.style.overflow = ''; history.replaceState(null, '', location.pathname);
  if (lastFocus) lastFocus.focus({ preventScroll: true });
}
document.addEventListener('click', e => { if (e.target.closest('[data-close]')) closeReport(); });
addEventListener('keydown', e => { if (e.key === 'Escape') closeReport(); });
const route = () => { const id = location.hash.slice(1); if (id.startsWith('sector/')) openSector(id.slice(7)); else if (id === 'news') openNews(); else if (id && HOME.groups.some(g => g.cards.some(c => c.id === id))) openReport(id); };
addEventListener('hashchange', () => { if (!location.hash) closeReport(); else route(); });

function render(rep, body) {
  CUR = rep;
  if (rep.schema === 3) return render3(rep, body);
  if (rep.schema === 2) return render2(rep, body);
  const h = rep.headline;
  body.innerHTML = '';
  const head = el('div', 'rep-head');
  head.innerHTML = `<h2 id="sheet-title">${rep.name_ar}</h2>
    <div class="hl"><span class="val">${ltr(fmt(h.value, decimalsFor(h.unit)))}<small class="lab"> ${cardUnit(h.unit)}</small></span><span class="lab">${h.label} · ${plabel(h.period)}</span>${deltaHTML(h, true)}</div>`;
  body.append(head);
  body.append(chartBlock(rep.level1, rep, 'line', [ 'var(--accent)' ]));
  if (rep.level2) body.append(chartBlock(rep.level2, rep, rep.level2.kind));
  if (rep.level3 && rep.level3.length) {
    const more = el('div', 'more'); const btn = el('button', null, 'تفاصيل أكثر'); btn.setAttribute('aria-expanded', 'false'); more.append(btn);
    const box = el('div', 'l3'); box.hidden = true;
    btn.addEventListener('click', () => {
      const open = box.hidden; box.hidden = !open; btn.textContent = open ? 'إخفاء التفاصيل' : 'تفاصيل أكثر'; btn.setAttribute('aria-expanded', String(open));
      if (open && !box.childElementCount) for (const s of rep.level3) box.append(chartBlock(s, rep, s.kind));
      else if (open) box.querySelectorAll('.plot').forEach(p => p._redraw && p._redraw());
    });
    body.append(more, box);
  }
}

/* ------------------------------------------------------------ schema 2: one chart, up to three, then tabs; caption, explanation, weights */
function render2(rep, body) {
  const h = rep.headline;
  body.innerHTML = '';
  const head = el('div', 'rep-head');
  head.innerHTML = `<h2 id="sheet-title">${rep.name_ar}</h2>
    <div class="hl"><span class="val">${ltr(fmt(h.value, decimalsFor(h.unit)))}<small class="lab"> ${cardUnit(h.unit)}</small></span><span class="lab">${h.label} · ${plabel(h.period)}</span>${deltaHTML(h, true)}</div>`;
  body.append(head);
  head.append(xButton('تنزيل البطاقة كاملة', ex => ex.downloadCard(rep, xctx(), [rep.level1, ...(rep.level2 || []), ...(rep.level3 || [])])));
  body.append(chart2(rep.level1));
  for (const c of rep.level2 || []) body.append(chart2(c));
  if (rep.level3 && rep.level3.length) {
    const more = el('div', 'more'); const btn = el('button', null, 'تفاصيل أكثر'); btn.setAttribute('aria-expanded', 'false'); more.append(btn);
    const box = el('div', 'l3'); box.hidden = true;
    btn.addEventListener('click', () => {
      const open = box.hidden; box.hidden = !open; btn.textContent = open ? 'إخفاء التفاصيل' : 'تفاصيل أكثر'; btn.setAttribute('aria-expanded', String(open));
      if (open && !box.childElementCount) tabs(box, rep.level3);
      else if (open) box.querySelectorAll('.plot').forEach(p => p._redraw && p._redraw());
    });
    body.append(more, box);
  }
  if (rep.differs) body.append(differs(rep.differs));
}
/* ------------------------------------------------------------ schema 3 (price cards): charts in the order of GASTAT's bulletin; "تفاصيل" under a chart opens what the Excel adds */
function render3(rep, body) {
  const h = rep.headline;
  body.innerHTML = '';
  const head = el('div', 'rep-head');
  head.innerHTML = h
    ? `<h2 id="sheet-title">${rep.name_ar}</h2><div class="hl"><span class="val">${ltr(fmt(h.value, decimalsFor(h.unit)))}<small class="lab"> ${cardUnit(h.unit)}</small></span><span class="lab">${h.label} · ${plabel(h.period)}</span>${deltaHTML(h, true)}</div>`
    : `<h2 id="sheet-title">${rep.name_ar}</h2><div class="hl"><span class="val">${ltr(rep.card_face.count)}<small class="lab"> سلعة وخدمة</small></span><span class="lab">${plabel(rep.card_face.period)}</span></div>`;
  body.append(head);
  head.append(xButton('تنزيل البطاقة كاملة', ex => ex.downloadCard(rep, xctx(), rep.charts)));
  if (rep.summary) body.append(summaryBox(rep.summary));
  for (const c of rep.charts) body.append(chart2(c));
  if (rep.differs) body.append(differs(rep.differs));
  if (/[?&]details=1/.test(location.search)) body.querySelectorAll('.dmore > button').forEach(b => b.click());   // review aid: open every details panel
}
function summaryBox(sm) {         // «نظرة سريعة»: GASTAT's own words from the bulletin of this edition, checked against the numbers on the card before it is published
  const box = el('section', 'qs'); box.setAttribute('aria-label', sm.title);
  let when = sm.edition_date; try { when = new Date(sm.edition_date + 'T00:00:00').toLocaleDateString('ar-SA-u-nu-latn-ca-gregory', { day: 'numeric', month: 'long', year: 'numeric' }); } catch (e) { /* keep the ISO date */ }
  box.append(el('h3', null, sm.title));
  for (const s of sm.sentences) box.append(el('p', null, s.replace(/(\d[\d.,]*%)/g, m => '\u202A' + m + '\u202C')));
  const f = el('div', 'qs-src'); f.innerHTML = `${sm.source} · ${when} · <a href="${sm.pdf_url}" target="_blank" rel="noopener">النشرة (PDF)</a>`;
  box.append(f); return box;
}
function detailsControl(list) {
  const wrap = el('div', 'dmore'), btn = el('button', null, 'تفاصيل'), box = el('div', 'l3'); box.hidden = true;
  btn.type = 'button'; btn.setAttribute('aria-expanded', 'false');
  btn.addEventListener('click', () => {
    const open = box.hidden; box.hidden = !open; btn.textContent = open ? 'إخفاء التفاصيل' : 'تفاصيل'; btn.setAttribute('aria-expanded', String(open));
    if (open && !box.childElementCount) tabs(box, list); else if (open) box.querySelectorAll('.plot').forEach(p => p._redraw && p._redraw());
  });
  wrap.append(btn, box); return wrap;
}
function tabs(box, charts) {
  const bar = el('div', 'tabs'); bar.setAttribute('role', 'tablist');
  const panel = el('div', 'panel'); panel.setAttribute('role', 'tabpanel');
  const built = new Map();
  const show = i => {
    [...bar.children].forEach((b, j) => { b.setAttribute('aria-selected', String(i === j)); b.tabIndex = i === j ? 0 : -1; });
    if (!built.has(i)) built.set(i, chart2(charts[i]));
    panel.replaceChildren(built.get(i));
    panel.querySelectorAll('.plot').forEach(p => p._redraw && p._redraw());
  };
  charts.forEach((c, i) => { const b = el('button', 'tab', c.tab || c.title); b.setAttribute('role', 'tab'); b.addEventListener('click', () => show(i)); bar.append(b); });
  if (charts.length > 1) box.append(bar);
  box.append(panel); show(0);
}
function chart2(c) {
  const d = el('div', 'chart');
  d.append(el('h4', null, c.title));
  const meta = ['table', 'table_months', 'table_series', 'bars_pair', 'updown', 'bars', 'bars_filter', 'bars_period', 'waterfall', 'table_filter', 'table_sections', 'trade_matrix', 'trade_cs', 'donuts'].includes(c.kind) ? 'الفترة: ' : 'حتى ';
  d.append(el('div', 'meta', `${c.unit ? 'الوحدة: ' + c.unit + ' · ' : ''}${c.span ? 'الفترة: ' + c.span : meta + plabel(c.period)}`));
  if (c.kind === 'line') c.selectable ? pickLine(d, c) : fixedLine(d, c);
  else if (c.kind === 'bars') bars(d, c);
  else if (c.kind === 'bars_filter') barsFilter(d, c);
  else if (c.kind === 'table') table(d, c);
  else if (c.kind === 'updown') updown(d, c);
  else if (c.kind === 'trade_matrix') tradeMatrix(d, c);
  else if (c.kind === 'trade_cs') tradeCs(d, c);
  else if (c.kind === 'bars_period') barsPeriod(d, c);
  else if (c.kind === 'waterfall') waterfall(d, c);
  else if (c.kind === 'table_filter') tableFilter(d, c);
  else if (c.kind === 'table_sections') tableSections(d, c);
  else if (c.kind === 'avg_picker') avgPicker(d, c);
  else if (c.kind === 'gbars') gbars(d, c);
  else if (c.kind === 'donuts') donuts(d, c);
  else if (c.kind === 'panels') panels(d, c);
  else if (c.kind === 'table_months') tableMonths(d, c);
  else if (c.kind === 'table_series') tableSeries(d, c);
  else if (c.kind === 'bars_pair') barsPair(d, c);
  const xr = el('div', 'xrow'); xr.append(xButton('تنزيل Excel', ex => ex.downloadChart(c, xctx()))); d.append(xr);
  d.append(el('p', 'why', c.why));
  const compText = c.computed ? (typeof c.computed === 'string' ? c.computed : 'الأرقام هنا محسوبة من نسب الهيئة المنشورة، وليست رقماً منشوراً بذاته.') : '';
  if (c.fold_notes) {            // the question stays; the notes, the method line and the marker's source go into one collapsible
    const fn = el('details', 'explain notes'), ev = (c.events || []).map(e => `<span>▲ ${plabel(e.period)}: ${e.label_ar} (<a href="${e.url}" target="_blank" rel="noopener">${e.source_ar}</a>)</span>`).join('');
    fn.innerHTML = `<summary>ملاحظات</summary>${c.note ? `<p class="note">${c.note}</p>` : ''}${compText ? `<p class="note">${compText}</p>` : ''}${ev ? `<p class="events">${ev}</p>` : ''}`;
    d.append(fn);
  } else {
    if (c.note) d.append(el('p', 'note', c.note));
    if (compText) d.append(el('p', 'note', compText));
  }
  for (const x of c.explain || []) {
    const e = el('details', 'explain');
    const qs = x.quotes || (x.quote ? [x.quote] : []);
    e.innerHTML = `<summary>${x.term_ar}</summary><p>${x.text_ar}</p>${x.undefined ? '<p class="q">لا يوجد تعريف منشور لدى الهيئة في المصدر المرفق.</p>' : ''}${qs.map(q => `<p class="q">من منهجية الهيئة: «${q}»</p>`).join('')}<p class="s"><a href="${x.url}" target="_blank" rel="noopener">${x.source_ar}</a></p>`;
    d.append(e);
  }
  d.append(srcLine(c.source));
  if (c.details && c.details.length) d.append(detailsControl(c.details));
  return d;
}
/* ------------------------------------------------------------ period buttons, rebasing, monotone curves, a plain .xlsx writer (no library) */
const RANGE_LABELS = ['سنة', 'سنتان', '5 سنوات', 'الكل'];
const RANGE_N = { M: [12, 24, 60, 0], Q: [4, 8, 20, 0] };
const kindOf = series => { const p = series.find(x => x.points.length); const f = p && p.points[0][0]; return /-Q\d$/.test(f) ? 'Q' : /^\d{4}-\d{2}$/.test(f) ? 'M' : null; };
const isChange = u => /شهري|ربعي/.test(u || '');          // month-on-month and quarter-on-quarter change charts open on 2 years, every other chart on 5
function rangeBar(series, unit, onchange, def, custom) {
  const k = kindOf(series), st = { n: 0 };
  if (!k) return { bar: null, st };
  const total = new Set(series.flatMap(x => x.points.map(p => p[0]))).size;
  let opts = custom ? custom.map(r => [r.label, r.n]) : RANGE_LABELS.map((t, i) => [t, RANGE_N[k][i]]);
  let first = custom ? 0 : (def != null ? def : isChange(unit) ? 1 : 2);
  opts = opts.map((o, i) => ({ t: o[0], n: o[1], i }));
  const all = opts[opts.length - 1];
  const shown = opts.filter(o => !o.n || o.n < total);         // a button whose window is the whole history is the same as "الكل": hide it
  if (!shown.some(o => o.i === first)) first = all.i;
  const cur = opts[first]; st.n = cur.n;
  const bar = el('div', 'range'); bar.setAttribute('role', 'group'); bar.setAttribute('aria-label', 'الفترة المعروضة');
  shown.forEach(o => {
    const b = el('button', null, o.t); b.type = 'button'; b.setAttribute('aria-pressed', String(o.i === first));
    b.addEventListener('click', () => { st.n = o.n; [...bar.children].forEach(x => x.setAttribute('aria-pressed', String(x === b))); onchange(); });
    bar.append(b);
  });
  return { bar, st };
}
const lastN = (series, n) => {
  if (!n) return series;
  const keep = new Set([...new Set(series.flatMap(x => x.points.map(p => p[0])))].sort().slice(-n));
  return series.map(x => ({ ...x, points: x.points.filter(p => keep.has(p[0])) }));
};
const rebaseAt = series => {           // 100 at the first period in view (each line starts from its own first value there)
  const first = [...new Set(series.flatMap(x => x.points.filter(p => p[1] != null).map(p => p[0])))].sort()[0];
  const out = series.map(x => { const b = x.points.find(p => p[1] != null); return b && b[1] ? { ...x, points: x.points.map(p => p[1] == null ? p : [p[0], p[1] / b[1] * 100, p[1], p[3]]) } : null; }).filter(Boolean);
  return { first, series: out };
};
function monoPath(pts) {             // monotone cubic (Fritsch-Carlson): smooth, never overshoots the data points
  const n = pts.length, f = v => v.toFixed(1);
  if (n === 1) return `M${f(pts[0][0])} ${f(pts[0][1])}`;
  if (n === 2) return `M${f(pts[0][0])} ${f(pts[0][1])}L${f(pts[1][0])} ${f(pts[1][1])}`;
  const dx = [], m = [], t = [];
  for (let i = 0; i < n - 1; i++) { dx[i] = pts[i + 1][0] - pts[i][0]; m[i] = (pts[i + 1][1] - pts[i][1]) / dx[i]; }
  t[0] = m[0]; t[n - 1] = m[n - 2];
  for (let i = 1; i < n - 1; i++) t[i] = m[i - 1] * m[i] <= 0 ? 0 : (m[i - 1] + m[i]) / 2;
  for (let i = 0; i < n - 1; i++) {
    if (m[i] === 0) { t[i] = t[i + 1] = 0; continue; }
    const a = t[i] / m[i], b = t[i + 1] / m[i], h = a * a + b * b;
    if (h > 9) { const k = 3 / Math.sqrt(h); t[i] = k * a * m[i]; t[i + 1] = k * b * m[i]; }
  }
  let d = `M${f(pts[0][0])} ${f(pts[0][1])}`;
  for (let i = 0; i < n - 1; i++) d += `C${f(pts[i][0] + dx[i] / 3)} ${f(pts[i][1] + t[i] * dx[i] / 3)} ${f(pts[i + 1][0] - dx[i] / 3)} ${f(pts[i + 1][1] - t[i + 1] * dx[i] / 3)} ${f(pts[i + 1][0])} ${f(pts[i + 1][1])}`;
  return d;
}
const colorOf = i => `var(${SERIES_VARS[i]})`;
const seriesColors = c => c.series.map((_, i) => c.neutral && c.emphasis === i ? 'var(--ink)' : colorOf(i % 6));   // GDP (the emphasised line) in the strong neutral colour, its components muted
function fixedLine(d, c) {
  const cols = seriesColors(c);
  const host = el('div', 'plot');
  const draw = () => { line(host, lastN(c.series, rb.st.n), cols, { unit: c.unit, events: c.fold_notes ? null : c.events, force: true, emph: c.emphasis, dots: c.dots, ref: c.ref_line }); host._redraw = draw; };
  const rb = rangeBar(c.series, c.unit, draw, c.default_range);
  if (rb.bar) d.append(rb.bar);
  if (c.series.length > 1) d.append(legend(c.series.map(s => ({ ...s, label: s.label + (s.weight != null ? ' · الوزن ' + fmt(s.weight, 1) + '%' : '') })), cols, c.emphasis));
  d.append(host); draw();
  if (c.annual) d.append(el('p', 'note', 'قيم سنوية منشورة (لا تُوصل بالأشهر): ' + c.annual.map(a => `${a.period}: ` + a.values.map((v, i) => `${c.annual_labels[i]} ${ltr(fmt(v, 1))}`).join('، ')).join(' · ')));
  if (window.ResizeObserver) new ResizeObserver(() => { if (host.clientWidth) draw(); }).observe(host);
  if (c.events) d.append(el('p', 'events', c.events.map(e => `<span>▲ ${plabel(e.period)}: ${e.label_ar} (<a href="${e.url}" target="_blank" rel="noopener">${e.source_ar}</a>)</span>`).join('')));
}
function pickLine(d, c) {
  const slots = Array(6).fill(null), chosen = [];
  const take = l => { let i = slots.indexOf(null); if (i < 0) { const old = chosen.shift(); i = slots.indexOf(old); slots[i] = null; } slots[i] = l; chosen.push(l); };
  const cmp = !!c.compare_levels;      // levels comparison: one line = official values, two or more = all rebased to 100 at the first visible period (the Average Prices behaviour)
  (cmp ? c.default.slice(0, 1) : c.default.slice(0, 6)).forEach(take);
  const isReb = () => !!c.rebase || (cmp && chosen.length >= 2);
  const rb = rangeBar(c.series, c.unit, () => draw(), c.default_range), cur = { official: [], rebased: null, first: null };
  if (rb.bar) d.append(rb.bar);
  let rebTxt = null, warn = null, chg = null;
  if (c.rebase || cmp) { rebTxt = el('div', 'cmpwrap'); warn = el('div', 'warn'); warn.setAttribute('role', 'status'); warn.hidden = true; d.append(rebTxt, warn); }
  const chips = el('div', 'chips'); chips.setAttribute('role', 'group'); chips.setAttribute('aria-label', 'اختر حتى ستة خطوط');
  const host = el('div', 'plot');
  if (c.rebase || cmp) chg = el('div', 'chgbox');
  const draw = () => {
    chips.querySelectorAll('button').forEach(b => { const l = b.dataset.l, i = slots.indexOf(l); b.setAttribute('aria-pressed', String(i >= 0)); b.querySelector('i').style.background = i >= 0 ? colorOf(i) : 'transparent'; });
    let view = lastN(chosen.map(l => c.series.find(s => s.label === l)).filter(Boolean), rb.st.n);
    cur.official = view; cur.rebased = null;
    if (rebTxt && !isReb()) { rebTxt.innerHTML = `<small class="cmphint">${chosen.length === 1 ? 'الأرقام الرسمية. اختر خطاً ثانياً أو أكثر للمقارنة: تُعاد كلها إلى أساس 100 في أول فترة ظاهرة.' : ''}</small>`; warn.hidden = true; chg.hidden = true; }
    if (isReb()) {
      const r = rebaseAt(view), per = [...new Set(c.series.flatMap(s => s.points.map(p => p[0])))].sort(), lastP = per[per.length - 1];
      rebTxt.innerHTML = `<span class="cmplabel">مقارنة: 100 = ${plabel(r.first)}<small>الأرقام المعاد أساسها ليست أرقام الهيئة</small></span>`; chg.hidden = false;
      const hit = (c.breaks || []).filter(b => r.first < b.period && b.period <= lastP);
      warn.hidden = !hit.length; warn.innerHTML = hit.map(b => `⚠ ${b.text_ar} <a href="${b.url}" target="_blank" rel="noopener">${b.source_ar}</a>`).join('<br>');
      view = r.series; cur.rebased = r.series; cur.first = r.first;
      const all = (cmp ? r.series : rebaseAt(lastN(c.series, rb.st.n)).series).map(s => { const lp = [...s.points].reverse().find(p => p[1] != null); return { label: s.label, value: lp[1] - 100, weight: s.weight }; }).sort((a, b) => b.value - a.value);
      chg.innerHTML = ''; chg.append(el('h5', null, 'ما الذي ارتفع وما الذي انخفض خلال الفترة (%)')); bars(chg, { bars: all });
    }
    if (!view.length) { host.innerHTML = '<p class="empty">لا توجد بيانات لهذه الفترة.</p>'; host._redraw = draw; return; }
    line(host, view, view.map(s => colorOf(slots.indexOf(s.label))), { unit: c.unit, force: true, tipUnit: isReb() ? '' : null, official: 'الرسمي', dots: c.dots, ref: isReb() ? null : c.ref_line }); host._redraw = draw;
  };
  for (const s of c.series) {
    const b = el('button', 'chip', `<i></i><span>${s.label}</span>${s.weight != null ? `<small>الوزن ${ltr(fmt(s.weight, 1) + '%')}</small>` : ''}`); b.type = 'button'; b.dataset.l = s.label;
    b.addEventListener('click', () => { const i = chosen.indexOf(s.label); if (i >= 0) { if (chosen.length === 1) return; chosen.splice(i, 1); slots[slots.indexOf(s.label)] = null; } else take(s.label); draw(); });
    chips.append(b);
  }
  d.append(chips, host);
  XSTATE.set(c, () => ({ chosen: chosen.slice(), n: rb.st.n }));
  if (chg) d.append(chg); host._redraw = draw; draw();
  if (window.ResizeObserver) new ResizeObserver(() => { if (host.clientWidth) draw(); }).observe(host);
}
function barsFilter(d, c) {
  const sel = el('select', 'pick'); sel.setAttribute('aria-label', 'القسم');
  for (const f of c.filters) { const o = el('option', null, f); o.value = f; if (f === c.default) o.selected = true; sel.append(o); }
  const box = el('div');
  const draw = () => { box.innerHTML = ''; bars(box, { bars: c.groups[sel.value], base: c.base, int: c.int }); };
  sel.addEventListener('change', draw); d.append(sel, box); draw();
  XSTATE.set(c, () => ({ filter: sel.value }));
}
function chg(v) { return v == null ? '<span class="na">–</span>' : `<span class="chg">${v > 0.005 ? ARROW.up : v < -0.005 ? ARROW.down : ARROW.flat}${ltr(fmt(Math.abs(v), 2))}</span>`; }
function spark(pp) {
  if (!pp || pp.length < 2) return '';
  const pts = pp.map(x => x[1]); const W = 72, H = 22, mn = Math.min(...pts), mx = Math.max(...pts), rg = (mx - mn) || 1;
  const p = pts.map((v, i) => (i / (pts.length - 1) * (W - 4) + 2).toFixed(1) + ',' + (H - 3 - (v - mn) / rg * (H - 6)).toFixed(1)).join(' ');
  return `<svg class="spark" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" aria-hidden="true"><polyline points="${p}" fill="none" stroke="currentColor" stroke-width="1.5"/></svg>`;
}
function table(d, c) {
  const cols = c.columns, keys = Object.keys(cols);
  const w = el('div', 'tblwrap'); const t = el('table', 'tbl');
  t.innerHTML = '<thead><tr><th class="l">البند</th>' + keys.map(k => `<th>${cols[k]}</th>`).join('') + (c.rows.some(r => r.spark) ? '<th>منذ 2025</th>' : '') + '</tr></thead>';
  const tb = el('tbody');
  for (const r of c.rows) {
    const tr = el('tr', 'lv' + (r.level || 1));
    let h = `<td class="l" style="padding-inline-start:${Math.max(0, (r.level || 1) - 1) * 14}px">${r.label}${r.pack ? `<small>${r.pack}</small>` : ''}</td>`;
    for (const k of keys) h += '<td>' + (k === 'weight' ? (r.weight == null ? '' : ltr(fmt(r.weight, 2))) : k === 'value' ? (r.value == null ? '' : ltr(fmt(r.value, 2))) : chg(r[k])) + '</td>';
    if (c.rows.some(x => x.spark)) h += `<td>${spark(r.spark)}</td>`;
    tr.innerHTML = h; tb.append(tr);
  }
  t.append(tb); w.append(t); d.append(w);
}
function updown(d, c) {
  const w = el('div', 'ud');
  w.append(el('div', 'udlg', '<span><i class="u"></i>ارتفع</span><span><i class="f"></i>ثابت</span><span><i class="d"></i>انخفض</span>'));
  const mx = Math.max(...c.rows.map(r => r.total));
  for (const r of c.rows) {
    const row = el('div', 'udr' + (r.label === 'كل البنود' ? ' all' : ''));
    const wd = x => (x / r.total * 100).toFixed(1) + '%';
    row.innerHTML = `<span class="l">${r.label}</span><span class="t" style="width:${Math.max(18, r.total / mx * 100)}%"><i class="u" style="width:${wd(r.up)}"></i><i class="f" style="width:${wd(r.flat)}"></i><i class="d" style="width:${wd(r.down)}"></i></span><span class="v">ارتفع ${ltr(r.up)} · انخفض ${ltr(r.down)}${r.flat ? ' · ثابت ' + ltr(r.flat) : ''}</span>`;
    w.append(row);
  }
  d.append(w);
}
const jsonCache = {};
const getJson = u => jsonCache[u] || (jsonCache[u] = fetch(u).then(r => { if (!r.ok) throw new Error(r.status); return r.json(); }));
const XSTATE = new WeakMap();      // chart object -> () => what the user has selected on it; read when its Excel button is clicked
let CUR = null;                    // the report on screen
let exLib = null;                  // export.js (the .xlsx writer and the data model of every chart) is fetched on the first download click only
const loadEx = () => exLib || (exLib = new Promise((res, rej) => { const s = document.createElement('script'); s.src = 'export.js'; s.onload = () => res(window.GastatExport); s.onerror = () => { exLib = null; rej(new Error('export.js')); }; document.head.append(s); }));
const xctx = () => ({ rep: CUR, plabel, lastN, rebaseAt, getJson, state: c => (XSTATE.get(c) || (() => null))(), defaultN: (c, series) => (RANGE_N[kindOf(series)] || [0, 0, 0, 0])[c.default_range != null ? c.default_range : isChange(c.unit) ? 1 : 2] });
function xButton(label, job) {
  const b = el('button', 'xbtn', label); b.type = 'button';
  b.addEventListener('click', async () => {
    const t = b.textContent; b.disabled = true; b.textContent = 'جارٍ التجهيز…';
    try { await job(await loadEx()); } catch (e) { b.textContent = 'تعذّر التنزيل'; setTimeout(() => { b.textContent = t; b.disabled = false; }, 2500); return; }
    b.textContent = t; b.disabled = false;
  });
  return b;
}
const fnum = v => v == null ? '<span class="na">–</span>' : ltr(fmt(v, 0));
function periodSelect(periods, def) {
  const sel = el('select', 'pick'); sel.setAttribute('aria-label', 'الفترة');
  for (const [n, t] of [['شهري', p => /^\d{4}-\d{2}$/.test(p)], ['ربع سنوي', p => /-Q\d$/.test(p)], ['سنوي', p => /^\d{4}$/.test(p)]]) {
    const og = el('optgroup'); og.label = n;
    periods.filter(t).slice().reverse().forEach(p => { const o = el('option', null, plabel(p)); o.value = p; if (p === def) o.selected = true; og.append(o); });
    if (og.childElementCount) sel.append(og);
  }
  return sel;
}
function flowTable(wrap, rows, groups) {
  const net = r => (r.x || 0) - (r.m || 0);
  let h = '<table class="tbl"><thead><tr><th class="l">البند</th><th>الصادرات</th><th>الواردات</th><th>الصافي</th></tr></thead><tbody>';
  const line = r => `<tr class="${r.total ? 'lv1' : ''}"><td class="l">${r.label}</td><td>${fnum(r.x)}</td><td>${fnum(r.m)}</td><td>${(r.x == null && r.m == null) ? '<span class="na">–</span>' : chg2(net(r))}</td></tr>`;
  const order = rs => [...rs.filter(r => r.total), ...rs.filter(r => !r.total).sort((a, b) => ((b.x || 0) + (b.m || 0)) - ((a.x || 0) + (a.m || 0)))];
  if (groups && groups.length) groups.forEach((g, gi) => { const rs = rows.filter(r => r.g === gi); if (rs.length) { h += `<tr class="grp"><td colspan="4">${g}</td></tr>`; h += order(rs).map(line).join(''); } });
  else h += order(rows).map(line).join('');
  wrap.innerHTML = h + '</tbody></table>';
}
const chg2 = v => `<span class="chg">${v > 0.05 ? ARROW.up : v < -0.05 ? ARROW.down : ARROW.flat}${ltr(fmt(v, 0))}</span>`;   // the net keeps its sign: a negative net is a deficit
function tradeMatrix(d, c) {
  const box = el('div'); box.append(el('p', 'note', 'جارٍ التحميل…')); d.append(box);
  getJson(c.src).then(data => {
    box.innerHTML = '';
    const sel = periodSelect(data.periods, data.default), wrap = el('div', 'tblwrap'); box.append(sel, wrap);
    const draw = () => {
      const i = data.periods.indexOf(sel.value);
      flowTable(wrap, data.rows.map(r => ({ label: r.label, g: r.g, total: r.total, x: r.x[i], m: r.m[i] })).filter(r => r.x != null || r.m != null), data.groups);
    };
    sel.addEventListener('change', draw); draw();
    XSTATE.set(c, () => ({ period: sel.value }));
  }).catch(() => { box.innerHTML = '<p class="empty">تعذّر تحميل الجدول.</p>'; });
}
function tradeCs(d, c) {
  const box = el('div'); box.append(el('p', 'note', 'جارٍ التحميل…')); d.append(box);
  getJson(c.src).then(data => {
    box.innerHTML = '';
    const secSel = el('select', 'pick'); secSel.setAttribute('aria-label', 'القسم');
    data.sections.forEach((n, i) => { const o = el('option', null, n); o.value = i; secSel.append(o); });
    const perSel = el('select', 'pick'); perSel.setAttribute('aria-label', 'الشهر');
    data.periods.slice().reverse().forEach(p => { const o = el('option', null, plabel(p)); o.value = data.periods.indexOf(p); if (p === data.default) o.selected = true; perSel.append(o); });
    const wrap = el('div', 'tblwrap'); box.append(el('div', 'selrow'), wrap); box.firstChild.append(secSel, perSel);
    const draw = () => {
      const rows = (data.data[secSel.value + '|' + perSel.value] || []).map(t => ({ label: t[0], x: t[1], m: t[2] }));
      if (!rows.length) { wrap.innerHTML = '<p class="empty">لا توجد بيانات لهذا القسم في هذا الشهر.</p>'; return; }
      flowTable(wrap, rows, null);
    };
    secSel.addEventListener('change', draw); perSel.addEventListener('change', draw); draw();
    XSTATE.set(c, () => ({ sec: +secSel.value, period: data.periods[+perSel.value] }));
  }).catch(() => { box.innerHTML = '<p class="empty">تعذّر تحميل الجدول.</p>'; });
}

function barsPeriod(d, c) {
  const sel = periodSelect(c.periods, c.default), box = el('div');
  const draw = () => {
    const i = c.periods.indexOf(sel.value);
    const bs = c.items.filter(it => it.values[i] != null).map(it => ({ label: it.label, value: it.values[i], weight: it.weight })).sort((a, b) => b.value - a.value);
    box.innerHTML = ''; if (bs.length) bars(box, { bars: bs }); else box.append(el('p', 'empty', 'لا توجد بيانات لهذه الفترة.'));
  };
  sel.addEventListener('change', draw); d.append(sel, box); draw();
  XSTATE.set(c, () => ({ period: sel.value }));
}
function contribCompare(d, c) {
  const last = c.default, ly = (+last.slice(0, 4) - 1) + last.slice(4);
  const sel = periodSelect(c.periods, c.periods.includes(ly) ? ly : c.periods[0]), box = el('div');
  d.append(el('p', 'rebnote', c.periods.includes(ly) ? 'آخر شهر بجانب الشهر نفسه من العام الماضي' : 'الشهر نفسه من العام الماضي غير متاح بعد، فنقارن بشهر تختاره (الافتراضي: أول شهر يمكن حسابه)'), sel, box);
  const draw = () => {
    const a = new Map(c.data[last]), b = new Map(c.data[sel.value]);
    let h = `<table class="tbl"><thead><tr><th class="l">القسم</th><th>${plabel(last)}</th><th>${plabel(sel.value)}</th><th>الفرق</th></tr></thead><tbody>`;
    for (const [l, v] of c.data[last]) { const w = b.get(l); h += `<tr><td class="l">${l}</td><td>${ltr(fmt(v, 2))}</td><td>${ltr(fmt(w, 2))}</td><td>${w == null ? '' : ltr(fmt(v - w, 2))}</td></tr>`; }
    h += `<tr class="lv1"><td class="l">التضخم السنوي (المجموع)</td><td>${ltr(fmt(c.totals[last], 2))}</td><td>${ltr(fmt(c.totals[sel.value], 2))}</td><td>${ltr(fmt(c.totals[last] - c.totals[sel.value], 2))}</td></tr></tbody></table>`;
    box.innerHTML = '<div class="tblwrap">' + h + '</div>';
  };
  sel.addEventListener('change', draw); draw();
  XSTATE.set(c, () => ({ period: sel.value }));
}
function waterfall(d, c) {
  if (c.compare) return contribCompare(d, c);
  const box = el('div'); let sel = null;
  if (c.picker) { sel = periodSelect(c.periods, c.default); d.append(sel); }
  d.append(box);
  const draw = () => {
    const p = sel ? sel.value : c.default, rows = c.data[p], total = c.totals[p];
    let cum = 0; const segs = rows.map(([l, v]) => { const a = cum; cum += v; return { l, v, a, b: cum }; });
    const lo = Math.min(0, ...segs.map(s => Math.min(s.a, s.b))), hi = Math.max(total, ...segs.map(s => Math.max(s.a, s.b))), rg = (hi - lo) || 1, pos = x => (x - lo) / rg * 100;
    let h = '<div class="wf">';
    for (const s of segs) h += `<div class="wfr"><span class="l">${s.l}</span><span class="t"><span class="f" style="left:${pos(Math.min(s.a, s.b))}%;width:${Math.max(Math.abs(s.b - s.a) / rg * 100, .5)}%"></span></span><span class="v">${ltr(fmt(s.v, 2))}</span></div>`;
    h += `<div class="wfr tot"><span class="l">التضخم السنوي (المجموع)</span><span class="t"><span class="f" style="left:${pos(0)}%;width:${Math.max(total / rg * 100, .5)}%"></span></span><span class="v">${ltr(fmt(total, 2))}</span></div></div>`;
    box.innerHTML = h;
  };
  if (sel) sel.addEventListener('change', draw);
  draw();
  XSTATE.set(c, () => ({ period: sel ? sel.value : c.default }));
}
function tableFilter(d, c) {
  const sel = el('select', 'pick'); sel.setAttribute('aria-label', 'القسم'); const box = el('div');
  for (const f of c.filters) { const o = el('option', null, f); o.value = f; if (f === c.default) o.selected = true; sel.append(o); }
  const draw = () => { box.innerHTML = ''; table(box, c.tables[sel.value]); };
  sel.addEventListener('change', draw); d.append(sel, box); draw();
}
function tableSections(d, c) {
  c.sections.forEach((sec, i) => {
    const det = el('details', 'sec'); if (i === 0) det.open = true;
    det.append(el('summary', null, sec.label)); const box = el('div'); det.append(box); table(box, sec); d.append(det);
  });
}
function avgPicker(d, c) {
  const box = el('div'); box.append(el('p', 'note', 'جارٍ التحميل…')); d.append(box);
  getJson(c.src).then(data => {
    box.innerHTML = '';
    const P = data.periods, all = [];
    data.divisions.forEach(dv => dv.groups.forEach(g => g.items.forEach(it => all.push({ ...it, div: dv.label, grp: g.label, key: dv.label + '|' + g.label + '|' + it.label }))));
    const slots = Array(6).fill(null), chosen = [];
    const take = k => { let i = slots.indexOf(null); if (i < 0) { const old = chosen.shift(); i = slots.indexOf(old); slots[i] = null; } slots[i] = k; chosen.push(k); };
    for (const lab of data.default || []) { const it = all.find(x => x.label === lab); if (it) take(it.key); }
    if (!chosen.length) take(all[0].key);
    let cur = data.divisions[0].label, q = '', shown = null;
    const divs = el('div', 'chips'); divs.setAttribute('role', 'group'); divs.setAttribute('aria-label', 'المجموعة');
    const search = el('input', 'pick'); search.type = 'search'; search.placeholder = 'ابحث عن منتج…'; search.setAttribute('aria-label', 'ابحث عن منتج');
    const list = el('div', 'plist'), sel = el('div', 'chips'), host = el('div', 'plot'), unitnote = el('p', 'note'), cmp = el('p', 'cmplabel');
    XSTATE.set(c, () => ({ its: chosen.map(k => all.find(x => x.key === k)).filter(Boolean), n: rb.st.n }));
    const rb = rangeBar([{ points: P.map(p => [p, 1]) }], 'ريال', () => redraw(), 3);       // opens on All: from January 2025
    const redraw = () => {
      divs.querySelectorAll('button').forEach(b => b.setAttribute('aria-pressed', String(!q && b.dataset.d === cur)));
      list.innerHTML = '';
      const vis = all.filter(it => q ? it.label.includes(q) : it.div === cur);
      if (!vis.length) list.append(el('p', 'empty', 'لا نتائج.'));
      let lastG = null;
      for (const it of vis) {
        if (it.grp !== lastG) { lastG = it.grp; list.append(el('h5', null, it.grp + (q ? ' · ' + it.div : ''))); }
        const last = [...it.prices].reverse().find(v => v != null);
        const b = el('button', 'pitem', `<span class="n">${it.label}</span><small>${it.unit}</small><span class="p">${ltr(fmt(last, 2))}</span>`); b.type = 'button';
        b.setAttribute('aria-pressed', String(chosen.includes(it.key)));
        b.addEventListener('click', () => { const i = chosen.indexOf(it.key); if (i >= 0) { if (chosen.length === 1) return; chosen.splice(i, 1); slots[slots.indexOf(it.key)] = null; } else take(it.key); redraw(); });
        list.append(b);
      }
      const its = chosen.map(k => all.find(x => x.key === k));
      sel.innerHTML = '';
      its.forEach(it => { const i = slots.indexOf(it.key); const b = el('button', 'chip', `<i style="background:${colorOf(i)}"></i><span>${it.label}</span><small>${it.unit}</small><span aria-hidden="true">×</span>`); b.type = 'button'; b.setAttribute('aria-pressed', 'true'); b.setAttribute('aria-label', 'أزل ' + it.label);
        b.addEventListener('click', () => { if (chosen.length === 1) return; chosen.splice(chosen.indexOf(it.key), 1); slots[i] = null; redraw(); }); sel.append(b); });
      const series = its.map(it => ({ label: it.label + ' (' + it.unit + ')', points: P.map((p, i) => [p, it.prices[i], null, it.breaks.includes(i)]) }));
      let view = lastN(series, rb.st.n), rebased = null;
      shown = { its, price: view, first: null, rebased: null };
      if (its.length >= 2) { const r = rebaseAt(view); rebased = r.series; shown.first = r.first; shown.rebased = r.series; view = r.series; cmp.innerHTML = `مقارنة: 100 = ${plabel(r.first)}<small>الأرقام معاد أساسها، وليست أرقام الهيئة؛ الريال في التلميح</small>`; }
      else cmp.textContent = 'السعر بالريال';
      unitnote.innerHTML = its.some(it => it.breaks.length) ? '⚠ تغيّرت وحدة أحد المنتجات في الفترة، فانقطع خطه عند التغيير ولم نصل الوحدتين القديمة والجديدة.' : '';
      line(host, view, its.map(it => colorOf(slots.indexOf(it.key))), { unit: its.length >= 2 ? 'معاد الأساس إلى 100' : 'ريال', force: true, tipUnit: its.length >= 2 ? '' : ' ريال', official: 'السعر', officialUnit: ' ريال' }); host._redraw = redraw;
    };
    for (const dv of data.divisions) { const b = el('button', 'chip', `<span>${dv.label}</span>`); b.type = 'button'; b.dataset.d = dv.label; b.addEventListener('click', () => { cur = dv.label; q = ''; search.value = ''; redraw(); }); divs.append(b); }
    search.addEventListener('input', () => { q = search.value.trim(); redraw(); });
    const top = el('div', 'selrow'); if (rb.bar) top.append(rb.bar); 
    box.append(divs, search, list, el('p', 'rebnote', 'اختر حتى ستة منتجات؛ منتج واحد يظهر سعره بالريال، واثنان فأكثر تظهر معاد الأساس إلى 100.'), sel, top, cmp, host, unitnote);
    host._redraw = redraw; redraw();
    if (window.ResizeObserver) new ResizeObserver(() => { if (host.clientWidth) redraw(); }).observe(host);
  }).catch(() => { box.innerHTML = '<p class="empty">تعذّر تحميل الأسعار.</p>'; });
}

function differs(x) {
  const s = el('section', 'differs'); s.append(el('h3', null, x.title_ar));
  const g = el('div', 'dgrid');
  for (const it of x.items) g.append(el('div', 'ditem' + (it.self ? ' self' : ''), `<b>${it.name_ar}</b><p>${it.text_ar}</p><a href="${it.url}" target="_blank" rel="noopener">${it.source_ar}</a>`));
  s.append(g); return s;
}

function chartBlock(c, rep, kind, colors) {
  const d = el('div', 'chart');
  d.append(el('h4', null, c.title));
  d.append(el('div', 'meta', `${c.unit ? 'الوحدة: ' + c.unit + ' · ' : ''}${kind === 'line' || kind === 'small_multiples' ? 'حتى ' : 'الفترة: '}${plabel(c.period)}`));
  if (kind === 'line') {
    if (c.series.length > 1) d.append(legend(c.series, colors || SERIES_VARS.map(v => `var(${v})`)));
    const host = el('div', 'plot'), cols = colors || SERIES_VARS.map(v => `var(${v})`);
    const draw = () => { line(host, lastN(c.series, rb.st.n), cols, { unit: c.unit, force: true }); host._redraw = draw; };
    const rb = rangeBar(c.series, c.unit, draw); if (rb.bar) d.insertBefore(rb.bar, d.querySelector('.legend'));
    d.append(host); draw();
    if (window.ResizeObserver) new ResizeObserver(() => { if (host.clientWidth) draw(); }).observe(host);
  } else if (kind === 'small_multiples') {
    const g = el('div', 'multi');
    for (const s of c.series) {
      const m = el('div', 'mini'); const last = s.points[s.points.length - 1];
      m.innerHTML = `<div class="mt"><b>${s.label}</b><span class="mv">${fmt(last[1], 2)}</span></div><div class="mu">${s.unit}</div>`;
      const host = el('div', 'plot'); m.append(host); g.append(m);
      line(host, [s], ['var(--accent)'], { unit: s.unit, compact: true });
    }
    d.append(g);
  } else bars(d, c);
  d.append(srcLine(c.source));
  return d;
}
function srcLine(s) {
  const r = el('div', 'src');
  r.innerHTML = `<span>المصدر: الهيئة العامة للإحصاء</span>` + (s && s.file ? `<a href="${s.file}" target="_blank" rel="noopener">ملف الإكسل الأصلي${s.sheet ? ' (ورقة ' + s.sheet + ')' : ''}</a>` : '') + (s && s.release ? `<span>نُشر ${dlabel(s.release)}</span>` : '');
  return r;
}
function legend(series, colors, emph) {
  const l = el('div', 'legend');
  series.forEach((s, i) => l.append(el('span', null, `<i style="background:${colors[i % colors.length]};${emph != null && emph !== i ? 'opacity:.55' : ''}"></i>${s.label}`)));
  return l;
}

/* ------------------------------------------------------------ charts */
function niceTicks(min, max, n) {
  if (min === max) { min -= 1; max += 1; }
  const raw = (max - min) / n, p = Math.pow(10, Math.floor(Math.log10(raw))), f = raw / p;
  const step = (f <= 1 ? 1 : f <= 2 ? 2 : f <= 2.5 ? 2.5 : f <= 5 ? 5 : 10) * p;
  const lo = Math.floor(min / step) * step, hi = Math.ceil(max / step) * step, t = [];
  for (let v = lo; v <= hi + step / 2; v += step) t.push(+v.toFixed(10));
  return t;
}
function line(host, series, colors, o) {
  let lastW = 0;
  const draw = () => {
    const W = Math.max(240, host.clientWidth || 600); if (W === lastW && host.firstChild && !o.force) return; lastW = W;
    const compact = o.compact, H = compact ? 96 : (W < 520 ? 210 : 250);
    const L = compact ? 34 : 44, R = compact ? 10 : (series.length <= 4 ? 52 : 14), T = 10, B = compact ? 18 : (o.hideX ? 6 : 24);
    const periods = [...new Set(series.flatMap(s => s.points.map(p => p[0])))].sort();
    const idx = new Map(periods.map((p, i) => [p, i]));
    const vals = series.flatMap(s => s.points.map(p => p[1]).filter(v => v != null));
    let mn = Math.min(...vals), mx = Math.max(...vals);
    const pct = /%|نقطة مئوية/.test(o.unit || '');
    if (pct) { mn = Math.min(mn, 0); mx = Math.max(mx, 0); }
    if (o.ref) { mn = Math.min(mn, o.ref.value); mx = Math.max(mx, o.ref.value); }
    const ticks = niceTicks(mn, mx, compact ? 2 : 4), y0 = ticks[0], y1 = ticks[ticks.length - 1];
    const n = periods.length, X = i => L + (n === 1 ? (W - L - R) / 2 : i / (n - 1) * (W - L - R)), Y = v => T + (1 - (v - y0) / (y1 - y0)) * (H - T - B);
    const stp = (y1 - y0) / (ticks.length - 1), dec = Math.abs(stp - Math.round(stp)) < 1e-9 ? 0 : Math.abs(stp * 10 - Math.round(stp * 10)) < 1e-9 ? 1 : 2;
    let xt = [];
    if (n > 36) { periods.forEach((p, i) => { if (/-(01|Q1)$/.test(p) || /^\d{4}$/.test(p)) xt.push(i); }); const k = Math.ceil(xt.length / 6); xt = xt.filter((_, j) => j % k === 0); }
    else { const m = Math.min(n, compact ? 3 : (W < 520 ? (n <= 6 ? n : 4) : 6)); for (let j = 0; j < m; j++) xt.push(Math.round(j * (n - 1) / Math.max(1, m - 1))); xt = [...new Set(xt)]; }
    const xl = i => n > 36 ? periods[i].slice(0, 4) : pshort(periods[i]);
    let s = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${(series[0] && series[0].label) || ''}">`;
    for (const t of ticks) s += `<line x1="${L}" x2="${W - R}" y1="${Y(t)}" y2="${Y(t)}" style="stroke:var(${t === 0 && y0 < 0 ? '--line' : '--grid'})" stroke-width="1"/><text x="${L - 6}" y="${Y(t) + 4}" text-anchor="end">${fmt(t, dec)}</text>`;
    if (!o.hideX) for (const i of xt) s += `<text x="${X(i)}" y="${H - 4}" text-anchor="${i === 0 ? 'start' : i === n - 1 ? 'end' : 'middle'}">${xl(i)}</text>`;
    if (o.ref) s += `<line x1="${L}" x2="${W - R}" y1="${Y(o.ref.value)}" y2="${Y(o.ref.value)}" style="stroke:var(--ink-3)" stroke-width="1.2" stroke-dasharray="5 4"/><text x="${W - R - 4}" y="${Y(o.ref.value) - 5}" text-anchor="end" style="fill:var(--ink-3);font-size:11px">${o.ref.label}</text>`;
    const ends = [];
    series.forEach((sr, k) => {
      const col = colors[k % colors.length]; let dpath = '', seg = [];
      const flush = () => { if (seg.length) dpath += monoPath(seg); seg = []; };
      for (const pt_ of sr.points) { const p = pt_[0], v = pt_[1]; if (v == null) { flush(); continue; } if (pt_[3]) flush(); seg.push([X(idx.get(p)), Y(v)]); }
      flush();
      const strong = o.emph == null || o.emph === k;
      s += `<path d="${dpath}" fill="none" style="stroke:${col}" stroke-width="${o.emph != null ? (strong ? 3.2 : 1.6) : 2}" stroke-opacity="${strong ? 1 : .55}" stroke-linejoin="round" stroke-linecap="round"/>`;
      const lp = [...sr.points].reverse().find(p => p[1] != null);
      if (o.dots && n <= 60) for (const q of sr.points) if (q[1] != null && q !== lp) s += `<circle cx="${X(idx.get(q[0]))}" cy="${Y(q[1])}" r="${n > 30 ? 2.2 : 3}" style="fill:${col};stroke:var(--surface)" stroke-width="1.5"/>`;
      if (o.extremes && k === 0) {          // value labels on the lowest and highest point of the window (the latest point has its own label)
        const vv = sr.points.filter(q => q[1] != null), hi = vv.reduce((a, b) => b[1] > a[1] ? b : a), lo = vv.reduce((a, b) => b[1] < a[1] ? b : a);
        for (const [q, up] of [[hi, true], [lo, false]]) if (q !== lp && !(hi === lo)) s += `<text x="${X(idx.get(q[0]))}" y="${Y(q[1]) + (up ? -9 : 17)}" text-anchor="middle" style="fill:var(--ink);font-size:11.5px;font-weight:600">${fmt(q[1], decimalsFor(o.unit))}</text>`;
      }
      if (lp) {
        s += `<circle cx="${X(idx.get(lp[0]))}" cy="${Y(lp[1])}" r="4.5" style="fill:${col};stroke:var(--surface)" stroke-width="2"/>`;
        if (series.length <= 4 && !compact) ends.push({ x: X(idx.get(lp[0])) + 9, y: Y(lp[1]), t: fmt(lp[1], decimalsFor(o.unit)) });
      }
    });
    // end-of-line value labels: spread them so close values never overlap (min 14px apart, kept inside the plot)
    ends.sort((a, b) => a.y - b.y);
    for (let i = 1; i < ends.length; i++) if (ends[i].y - ends[i - 1].y < 14) ends[i].y = ends[i - 1].y + 14;
    const over = ends.length ? ends[ends.length - 1].y - (H - B) : 0;
    if (over > 0) { for (const e of ends) e.y -= over; for (let i = ends.length - 2; i >= 0; i--) if (ends[i + 1].y - ends[i].y < 14) ends[i].y = ends[i + 1].y - 14; }
    for (const e of ends) s += `<text x="${e.x}" y="${e.y + 4}" style="fill:var(--ink);font-size:12px;font-weight:500">${e.t}</text>`;
    for (const ev of (o.events || [])) { const k = idx.get(ev.period); if (k == null) continue;
      s += `<line x1="${X(k)}" x2="${X(k)}" y1="${T}" y2="${H - B}" style="stroke:var(--ink-3)" stroke-width="1" stroke-dasharray="2 3"/><path d="M${X(k) - 5} ${H - B} L${X(k) + 5} ${H - B} L${X(k)} ${H - B - 8}Z" style="fill:var(--ink-2)"><title>${ev.label_ar}</title></path>`; }
    s += `<line class="cx" y1="${T}" y2="${H - B}" style="stroke:var(--ink-3)" stroke-width="1" stroke-dasharray="3 3" visibility="hidden"/><g class="dots"></g>`;
    s += `<rect class="hit" x="${L}" y="0" width="${W - L}" height="${H}" fill="transparent"/></svg><div class="ptip" hidden></div>`;
    host.innerHTML = s;
    const svg = host.firstChild, hit = svg.querySelector('.hit'), cx = svg.querySelector('.cx'), dots = svg.querySelector('.dots'), pt = host.querySelector('.ptip');
    const move = e => {
      const r = svg.getBoundingClientRect(), px = (e.clientX - r.left) * (W / r.width);
      const i = Math.max(0, Math.min(n - 1, Math.round((px - L) / (W - L - R) * (n - 1))));
      cx.setAttribute('x1', X(i)); cx.setAttribute('x2', X(i)); cx.setAttribute('visibility', 'visible');
      let rows = '', dd = '';
      series.forEach((sr, k) => { const f = sr.points.find(p => p[0] === periods[i]); if (!f || f[1] == null) return; const col = colors[k % colors.length];
        dd += `<circle cx="${X(i)}" cy="${Y(f[1])}" r="4" style="fill:${col};stroke:var(--surface)" stroke-width="2"/>`;
        rows += `<div class="r"><span><i style="background:${col}"></i>${series.length > 1 ? sr.label : ''}</span><span class="n">${f[2] != null ? ltr(fmt(f[1], 1)) + ' <small>(' + (o.official || 'الرسمي') + ' ' + ltr(fmt(f[2], 2) + (o.officialUnit || '')) + ')</small>' : ltr(fmt(f[1], 2) + shortUnit(o.tipUnit != null ? o.tipUnit : o.unit))}${f[3] ? ' <small>⚠ تغيّرت الوحدة</small>' : ''}</span></div>`; });
      dots.innerHTML = dd; pt.innerHTML = `<div class="p">${plabel(periods[i])}</div>${rows}`; pt.hidden = false;
      const sx = X(i) * (r.width / W), tw = pt.offsetWidth; pt.style.left = Math.max(0, Math.min(r.width - tw, sx + 12 + tw > r.width ? sx - tw - 12 : sx + 12)) + 'px'; pt.style.top = '0px';
    };
    const leave = () => { cx.setAttribute('visibility', 'hidden'); dots.innerHTML = ''; pt.hidden = true; };
    hit.addEventListener('pointermove', move); hit.addEventListener('pointerdown', move); hit.addEventListener('pointerleave', leave);
  };
  host._redraw = () => { lastW = 0; draw(); };
  draw();
  if (window.ResizeObserver && !o.force) new ResizeObserver(() => { if (host.clientWidth) draw(); }).observe(host);
}

const barFmt = v => fmt(v, v != null && v !== 0 && Math.abs(v) < 0.05 ? 2 : 1);
function bars(d, c) {
  const base = c.base || 0;                                  // bars grow from the base value (e.g. 100 for an index), so small gaps stay visible
  const vs = c.bars.map(b => b.value - base), mn = Math.min(0, ...vs), mx = Math.max(0, ...vs), rg = (mx - mn) || 1, z = -mn / rg * 100;
  const dec = c.int ? 0 : Math.max(...c.bars.map(b => Math.abs(b.value))) < 1 ? 2 : 1, hasTotal = c.bars.some(b => b.total);
  if (base) d.append(el('div', 'basenote', 'الأعمدة تقاس من ' + ltr(fmt(base, 0)) + ' (سنة الأساس): كلما طال العمود زاد الارتفاع عن سنة الأساس.'));
  const w = el('div', 'bars' + (c.int ? ' wide' : ''));
  for (const b of c.bars) {
    const bv = b.value - base, len = Math.abs(bv) / rg * 100, left = bv >= 0 ? z : z - len;
    const r = el('div', 'bar' + (b.total ? ' tot' : hasTotal ? ' mut' : ''));
    r.innerHTML = `<span class="l">${b.label}${b.weight != null ? `<small>الوزن ${ltr(fmt(b.weight, 1) + '%')}</small>` : ''}</span><span class="t" style="--z:${z}%"><span class="f" style="left:${left}%;width:${Math.max(len, .4)}%"></span></span><span class="v">${hasTotal ? barFmt(b.value) : fmt(b.value, dec)}</span>`;
    w.append(r);
  }
  d.append(w);
}
/* ---- growth and output (round 4): grouped bars per period, two stacked panels, month tables, paired bars */
function gbars(d, c) {
  const cols = seriesColors(c).map((x, i) => c.neutral ? x : colorOf(i % 6)), host = el('div', 'plot');
  const view = () => c.xorder ? c.series : lastN(c.series, c.window || rb.st.n);        // `window`: the PDF's own window, fixed (no period buttons)
  const draw = () => { barsGroup(host, view(), cols, { unit: c.unit, emph: c.neutral ? c.emphasis : null, labels: c.labels, dec: c.label_dec, lines: c.line_series, xorder: c.xorder, stack: c.stack, ymin: c.ymin }); host._redraw = draw; };
  const rb = c.window || c.xorder ? { bar: null, st: { n: c.window } } : rangeBar(c.series, c.unit, draw, c.default_range != null ? c.default_range : isChange(c.unit) ? 1 : 2);
  if (rb.bar) d.append(rb.bar);
  d.append(legend(c.series.map(s => ({ ...s, label: s.label + (s.weight != null ? ' · الوزن ' + fmt(s.weight, 1) + '%' : '') })), cols, c.neutral ? c.emphasis : null), host); draw();
  if (window.ResizeObserver) new ResizeObserver(() => { if (host.clientWidth) draw(); }).observe(host);
}
function donuts(d, c) {          // the PDF's donut charts: the shares of a total for the main items and "the rest", one donut per group, a period picker when more than one period is held
  const sel = { key: c.default }, host = el('div', 'donuts' + (c.groups.length === 1 ? ' one' : ''));
  const draw = () => {
    host.innerHTML = '';
    for (const g of c.groups) {
      const P = g.periods[sel.key] || g.periods[c.default]; if (!P) continue;
      const box = el('div', 'donut'); if (c.groups.length > 1 || g.title) box.append(el('div', 'dtitle', g.title));
      const R0 = 84, r0 = 48, cxx = 100, cyy = 100; let a0 = -Math.PI / 2, sv = `<svg viewBox="0 0 200 200" width="200" height="200" role="img" aria-label="${g.title || c.title}" style="direction:ltr">`;
      P.slices.forEach((sl, i) => {
        const f = sl.value / 100, a1 = a0 + f * 2 * Math.PI, big = f > .5 ? 1 : 0, pt = (r, a) => `${(cxx + r * Math.cos(a)).toFixed(2)} ${(cyy + r * Math.sin(a)).toFixed(2)}`, col = sl.rest ? 'var(--ink-3)' : colorOf(i % 6);
        sv += `<path d="M${pt(R0, a0)}A${R0} ${R0} 0 ${big} 1 ${pt(R0, a1 - 1e-4)}L${pt(r0, a1 - 1e-4)}A${r0} ${r0} 0 ${big} 0 ${pt(r0, a0)}Z" style="fill:${col};stroke:var(--surface)" stroke-width="2"${sl.rest ? ' opacity=".55"' : ''}><title>${sl.label}: ${fmt(sl.value, 1)}%${sl.amount != null ? ' (' + fmt(sl.amount, 1) + ' ' + (c.amount_unit || '') + ')' : ''}</title></path>`;
        if (f >= .04) { const am = (a0 + a1) / 2, rm = (R0 + r0) / 2; sv += `<text x="${(cxx + rm * Math.cos(am)).toFixed(1)}" y="${(cyy + rm * Math.sin(am) + 4).toFixed(1)}" text-anchor="middle" style="fill:#fff;font-size:11.5px;font-weight:700;pointer-events:none">${fmt(sl.value, c.label_dec != null ? c.label_dec : 0)}%</text>`; }
        a0 = a1;
      });
      box.innerHTML += `${sv}</svg>`;
      const lg = el('div', 'dleg'); P.slices.forEach((sl, i) => lg.append(el('span', null, `<i style="background:${sl.rest ? 'var(--ink-3)' : colorOf(i % 6)};${sl.rest ? 'opacity:.55' : ''}"></i>${sl.label}<b>${ltr(fmt(sl.value, Math.max(1, c.label_dec || 0)) + '%')}</b>`)));
      box.append(lg); host.append(box);
    }
  };
  const opts = c.options || [];
  if (opts.length > 1) {
    const row = el('div', 'dpick'), lab = el('label', null, (c.picker_label || 'الفترة') + ': '), se = el('select'); se.setAttribute('aria-label', c.picker_label || 'الفترة');
    for (const o of opts) { const op = el('option', null, o.label); op.value = o.key; if (o.key === c.default) op.selected = true; se.append(op); }
    se.addEventListener('change', () => { sel.key = se.value; draw(); });
    lab.append(se); row.append(lab); d.append(row);
  }
  XSTATE.set(c, () => ({ period: sel.key }));
  d.append(host); draw();
}
function barsGroup(host, series, cols, o) {
  const W = Math.max(280, host.clientWidth || 600), H = (W < 520 ? 220 : 260) + (o.labels ? 30 : 0), L = 44, R = 14, T = o.labels ? 38 : 12, B = o.xorder && W < 520 ? 54 : 26;
  const present = new Set(series.flatMap(s => s.points.map(p => p[0]))), periods = o.xorder ? o.xorder.filter(k => present.has(k)) : [...present].sort(), n = periods.length, isLine = sr => (o.lines || []).includes(sr.label), kb = series.filter(sr => !isLine(sr)).length || 1;
  if (!n) { host.innerHTML = '<p class="empty">لا توجد بيانات لهذه الفترة.</p>'; return; }
  const vals = series.flatMap(s => s.points.map(p => p[1]).filter(v => v != null));
  const tot = o.stack ? periods.map(p => series.reduce((a, sr) => { const f = sr.points.find(q => q[0] === p); return a + (f && f[1] != null ? f[1] : 0); }, 0)) : null;
  const ticks = niceTicks(o.ymin != null && Math.min(...vals) >= o.ymin ? o.ymin : Math.min(0, ...vals), Math.max(0, ...(tot || vals)), 4), y0 = ticks[0], y1 = ticks[ticks.length - 1], base = y0 > 0 ? y0 : 0;
  const Y = v => T + (1 - (v - y0) / (y1 - y0)) * (H - T - B), slot = (W - L - R) / n, gw = Math.min(slot * .84, kb * (o.labels ? (kb === 1 ? 60 : 30) : 24)), bw = gw / kb, gx = i => L + slot * i + (slot - gw) / 2;
  const dec = (y1 - y0) / (ticks.length - 1) % 1 ? 1 : 0, strong = o.emph != null && n * kb <= 48, ld = o.dec != null ? o.dec : null, lf = v => ld != null ? fmt(v, ld) : barFmt(v), rot = bw < 17;
  let s = `<svg viewBox="0 0 ${W} ${H}" width="100%" height="${H}" role="img" aria-label="أعمدة مجمعة" style="direction:ltr;display:block">`;
  for (const t of ticks) s += `<line x1="${L}" x2="${W - R}" y1="${Y(t)}" y2="${Y(t)}" style="stroke:var(${t === 0 ? '--line' : '--grid'})" stroke-width="1"/><text x="${L - 6}" y="${Y(t) + 4}" text-anchor="end" style="fill:var(--ink-3);font-size:11px">${fmt(t, dec)}</text>`;
  const want = Math.min(n, W < 520 ? (n <= 6 ? n : 4) : (o.labels ? n : 8)), xs = [...new Set(Array.from({ length: want }, (_, j) => Math.round(j * (n - 1) / Math.max(1, want - 1))))];
  const maxc = Math.max(6, Math.floor(slot / 6.4));      // category labels (not periods) wrap onto up to three lines on a phone instead of running into each other
  const wrapLabel = t => { if (!o.xorder || W >= 520 || t.length <= maxc) return [t]; const out = ['']; for (const w of t.split(' ')) { const cur = out[out.length - 1]; if (!cur || (cur + ' ' + w).length <= maxc) out[out.length - 1] = (cur + ' ' + w).trim(); else out.push(w); } return out.slice(0, 3); };
  for (const i of xs) { const ls = wrapLabel(pshort(periods[i])); ls.forEach((t, k) => { s += `<text x="${L + slot * (i + .5)}" y="${ls.length > 1 ? H - B + 16 + 13 * k : H - 6}" text-anchor="middle" style="fill:var(--ink-3);font-size:11px">${t}</text>`; }); }
  if (o.stack) {            // stacked columns with the segment value inside and the total above (the bulletins' stacked figures)
    const sgw = Math.min(slot * .6, 64);
    periods.forEach((p, i) => {
      let acc = 0; const sx = L + slot * i + (slot - sgw) / 2;
      series.forEach((sr, j) => {
        const f = sr.points.find(q => q[0] === p), v = f && f[1] != null ? f[1] : 0; if (!v) return;
        const yT = Y(acc + v), h = Y(acc) - yT;
        s += `<rect x="${sx}" y="${yT}" width="${sgw}" height="${Math.max(1, h - 1)}" style="fill:${cols[j]}"/>`;
        if (h > 15) s += `<text x="${sx + sgw / 2}" y="${yT + h / 2 + 4}" text-anchor="middle" style="fill:#fff;font-size:10.5px;font-weight:700">${lf(v)}</text>`;
        acc += v;
      });
      s += `<text x="${sx + sgw / 2}" y="${Y(acc) - 4}" text-anchor="middle" style="fill:var(--ink);font-size:11px;font-weight:700">${lf(acc)}</text>`;
    });
  }
  let bj = 0;
  series.forEach((sr, j) => {
    if (isLine(sr) || o.stack) return;
    const m = new Map(sr.points.map(p => [p[0], p[1]])), jj = bj++;
    periods.forEach((p, i) => {
      const v = m.get(p); if (v == null) return;
      const y = Math.min(Y(v), Y(base)), h = Math.max(1, Math.abs(Y(v) - Y(base))), cxb = gx(i) + jj * bw + bw / 2;
      s += `<rect x="${gx(i) + jj * bw}" y="${y}" width="${Math.max(2, bw - 1)}" height="${h}" rx="2" style="fill:${cols[j]};opacity:${o.emph != null && o.emph !== j ? .55 : 1}"/>`;
      if (o.labels || (strong && o.emph === j)) {
        const ty = v >= 0 ? y - 4 : y + h + (rot ? 4 : 11);
        s += rot ? `<text transform="translate(${cxb + 4} ${ty}) rotate(-90)" text-anchor="${v >= 0 ? 'start' : 'end'}" style="fill:var(--ink);font-size:10.5px;font-weight:600">${lf(v)}</text>`
                 : `<text x="${cxb}" y="${v >= 0 ? y - 3 : y + h + 11}" text-anchor="middle" style="fill:var(--ink);font-size:10.5px;font-weight:600">${lf(v)}</text>`;
      }
    });
  });
  series.forEach((sr, j) => {            // line series: a smooth curve through the period centres with a labelled marker at every reading, on the same axis
    if (!isLine(sr)) return;
    const pts = periods.map((p, i) => { const f = sr.points.find(q => q[0] === p); return f && f[1] != null ? [L + slot * (i + .5), Y(f[1]), f[1]] : null; }).filter(Boolean);
    if (!pts.length) return;
    s += `<path d="${monoPath(pts)}" fill="none" style="stroke:${cols[j]}" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" opacity=".85"/>`;
    for (const q of pts) s += o.labels ? `<circle cx="${q[0]}" cy="${q[1]}" r="9" style="fill:${cols[j]};stroke:var(--surface)" stroke-width="1.5"/><text x="${q[0]}" y="${q[1] + 3.5}" text-anchor="middle" style="fill:#fff;font-size:9.5px;font-weight:700">${fmt(q[2], 0)}</text>` : `<circle cx="${q[0]}" cy="${q[1]}" r="3" style="fill:${cols[j]};stroke:var(--surface)" stroke-width="1.5"/>`;
  });
  s += `<rect class="hit" x="${L}" y="0" width="${W - L - R}" height="${H}" fill="transparent"/></svg><div class="ptip" hidden></div>`;
  host.innerHTML = s;
  const hit = host.querySelector('.hit'), pt = host.querySelector('.ptip'), svg = host.firstChild;
  const move = e => {
    const r = svg.getBoundingClientRect(), px = (e.clientX - r.left) * (W / r.width), i = Math.max(0, Math.min(n - 1, Math.floor((px - L) / slot)));
    const rows = series.map((sr, j) => { const f = sr.points.find(p => p[0] === periods[i]); return f && f[1] != null ? `<div class="r"><span><i style="background:${cols[j]}"></i>${sr.label}</span><span class="n">${ltr(fmt(f[1], 2))}</span></div>` : ''; }).join('');
    pt.innerHTML = `<div class="p">${plabel(periods[i])}</div>${rows}`; pt.hidden = false;
    const sx = (L + slot * (i + .5)) * (r.width / W), tw = pt.offsetWidth; pt.style.left = Math.max(0, Math.min(r.width - tw, sx + 12 + tw > r.width ? sx - tw - 12 : sx + 12)) + 'px'; pt.style.top = '0px';
  };
  hit.addEventListener('pointermove', move); hit.addEventListener('pointerdown', move); hit.addEventListener('pointerleave', () => { pt.hidden = true; });
}
function panels(d, c) {            // IPI Figure 1 of the GASTAT bulletin, as drawn there: the index as columns on the left axis, the annual growth as a smooth line on the right axis (percent)
  const host = el('div', 'plot'), firstYoy = c.series2[0].points.filter(p => p[1] != null).map(p => p[0]).sort()[0];
  const s1 = c.series[0].points.filter(p => !firstYoy || p[0] >= firstYoy), g = new Map(c.series2[0].points.filter(p => p[1] != null).map(p => [p[0], p[1]]));
  const draw = () => {
    const per = [...new Set(lastN([{ points: s1 }], rb.st.n)[0].points.map(p => p[0]))].sort(), idx = new Map(per.map((p, i) => [p, i])), n = per.length;
    const ix = new Map(s1.map(p => [p[0], p[1]])), W = Math.max(280, host.clientWidth || 600), H = W < 520 ? 270 : 320, L = 44, R = 54, T = 14, B = 30;
    const iv = per.map(p => ix.get(p)), gv = per.map(p => g.get(p)).filter(v => v != null);
    const top = Math.ceil(Math.max(...iv) * 1.1 / 20) * 20, lt = []; for (let v = 0; v <= top; v += 20) lt.push(v);
    const lo = Math.floor(Math.min(...gv, 0) / 5) * 5, hi = Math.ceil(Math.max(...gv, 0) * 1.15 / 5) * 5, rt = []; for (let v = lo; v <= hi; v += 5) rt.push(v);
    const slot = (W - L - R) / n, X = i => L + slot * (i + .5), YL = v => T + (1 - v / top) * (H - T - B), YR = v => T + (1 - (v - lo) / (hi - lo)) * (H - T - B), bw = Math.max(3, Math.min(30, slot * .72));
    let sv = `<svg viewBox="0 0 ${W} ${H}" width="100%" height="${H}" role="img" aria-label="الرقم القياسي العام ومعدلات النمو السنوية" style="direction:ltr;display:block">`;
    for (const t of lt) sv += `<line x1="${L}" x2="${W - R}" y1="${YL(t)}" y2="${YL(t)}" style="stroke:var(--grid)" stroke-width="1"/><text x="${L - 6}" y="${YL(t) + 4}" text-anchor="end" style="fill:var(--ink-3);font-size:11px">${fmt(t, 0)}</text>`;
    for (const t of rt) sv += `<text x="${W - R + 6}" y="${YR(t) + 4}" style="fill:var(--ink-3);font-size:11px">${fmt(t, 0)}%</text>`;
    sv += `<line x1="${L}" x2="${W - R}" y1="${YR(0)}" y2="${YR(0)}" style="stroke:var(--ink-3)" stroke-width="1" stroke-dasharray="3 3" opacity=".6"/>`;
    per.forEach((p, i) => { const v = ix.get(p), y = YL(v); sv += `<rect x="${X(i) - bw / 2}" y="${y}" width="${bw}" height="${YL(0) - y}" rx="2" style="fill:var(--ink-3)" opacity=".8"/>`; });
    const step = slot < 44 ? Math.ceil(44 / slot) : 1, xs = per.map((_, i) => i).filter(i => (n - 1 - i) % step === 0);
    for (const i of xs) sv += `<text x="${X(i)}" y="${H - B + 15}" text-anchor="middle" style="fill:var(--ink-3);font-size:11px">${pshort(per[i])}</text>`;
    const pts = per.map((p, i) => g.has(p) ? [X(i), YR(g.get(p))] : null).filter(Boolean);
    sv += `<path d="${monoPath(pts)}" fill="none" style="stroke:${colorOf(0)}" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>`;
    if (n <= 60) for (const q of pts) sv += `<circle cx="${q[0]}" cy="${q[1]}" r="${n > 30 ? 2.2 : 3.2}" style="fill:${colorOf(0)};stroke:var(--surface)" stroke-width="1.5"/>`;
    sv += `<line class="cx" y1="${T}" y2="${H - B}" style="stroke:var(--ink-3)" stroke-width="1" stroke-dasharray="3 3" visibility="hidden"/><rect class="hit" x="${L}" y="0" width="${W - L - R}" height="${H}" fill="transparent"/></svg><div class="ptip" hidden></div>`;
    host.innerHTML = sv;
    const svg = host.firstChild, hit = svg.querySelector('.hit'), cx = svg.querySelector('.cx'), pt = host.querySelector('.ptip');
    const move = e => {
      const r = svg.getBoundingClientRect(), px = (e.clientX - r.left) * (W / r.width), i = Math.max(0, Math.min(n - 1, Math.floor((px - L) / slot))), p = per[i];
      cx.setAttribute('x1', X(i)); cx.setAttribute('x2', X(i)); cx.setAttribute('visibility', 'visible');
      pt.innerHTML = `<div class="p">${plabel(p)}</div><div class="r"><span><i style="background:var(--ink-3)"></i>الرقم القياسي العام</span><span class="n">${ltr(fmt(ix.get(p), 1))}</span></div>${g.has(p) ? `<div class="r"><span><i style="background:${colorOf(0)}"></i>معدل النمو السنوي</span><span class="n">${ltr(fmt(g.get(p), 1) + '%')}</span></div>` : ''}`; pt.hidden = false;
      const sx = X(i) * (r.width / W), tw = pt.offsetWidth; pt.style.left = Math.max(0, Math.min(r.width - tw, sx + 12 + tw > r.width ? sx - tw - 12 : sx + 12)) + 'px'; pt.style.top = '0px';
    };
    hit.addEventListener('pointermove', move); hit.addEventListener('pointerdown', move); hit.addEventListener('pointerleave', () => { cx.setAttribute('visibility', 'hidden'); pt.hidden = true; });
    host._redraw = draw;
  };
  const rb = rangeBar([{ points: s1 }], c.unit, draw, null, c.ranges);
  if (rb.bar) d.append(rb.bar);
  d.append(host); draw();
  d.append(el('div', 'udlg', `<span><i style="background:var(--ink-3)"></i>الرقم القياسي العام (المحور الأيسر)</span><span><i style="background:${colorOf(0)}"></i>معدل النمو السنوي (المحور الأيمن، %)</span>`));
  if (window.ResizeObserver) new ResizeObserver(() => { if (host.clientWidth) draw(); }).observe(host);
}
function tableMonths(d, c) {
  const w = el('div', 'tblwrap'), t = el('table', 'tbl');
  t.innerHTML = `<thead><tr><th class="l">النشاط</th><th>الوزن %</th>${c.periods.map(p => `<th>${plabel(p)}</th>`).join('')}<th>التغير السنوي %</th><th>التغير الشهري %</th></tr></thead>`;
  const tb = el('tbody');
  for (const r of c.rows) {
    const tr = el('tr'); tr.innerHTML = `<td class="l">${r.label}</td><td>${ltr(fmt(r.weight, 2))}</td>${r.vals.map(v => `<td>${ltr(fmt(v, 1))}</td>`).join('')}<td>${chg1(r.yoy)}</td><td>${chg1(r.mom)}</td>`; tb.append(tr);
  }
  t.append(tb); w.append(t); d.append(w);
}
function tableSeries(d, c) {      // a bulletin table: series as rows and periods as columns (or the other way round with `transpose`); `group` rows head a block of rows
  const w = el('div', 'tblwrap'), t = el('table', 'tbl'), dec = c.dec != null ? c.dec : 1;
  const cell = (v, r) => v == null ? '<span class="na">–</span>' : ltr(fmt(v, r.dec != null ? r.dec : dec)) + (r.suffix || '');
  let h = '', tb = '';
  if (c.transpose) {
    h = `<th class="l">${c.corner || 'الفترة'}</th>` + c.rows.map(r => `<th>${r.label}</th>`).join('');
    c.periods.forEach((p, i) => { tb += `<tr><td class="l">${plabel(p)}</td>` + c.rows.map(r => `<td>${cell(r.vals[i], r)}</td>`).join('') + '</tr>'; });
  } else {
    h = `<th class="l">${c.corner || 'البند'}</th>` + c.periods.map(p => `<th>${plabel(p)}</th>`).join('');
    let g = null;
    for (const r of c.rows) {
      if (r.group && r.group !== g) { g = r.group; tb += `<tr class="lv1"><td class="l" colspan="${c.periods.length + 1}"><b>${g}</b></td></tr>`; }
      tb += `<tr><td class="l"${r.group ? ' style="padding-inline-start:14px"' : ''}>${r.label}</td>` + r.vals.map(v => `<td>${cell(v, r)}</td>`).join('') + '</tr>';
    }
  }
  t.innerHTML = `<thead><tr>${h}</tr></thead><tbody>${tb}</tbody>`; w.append(t); d.append(w);
}
const chg1 = v => v == null ? '<span class="na">–</span>' : `<span class="chg">${v > 0.05 ? ARROW.up : v < -0.05 ? ARROW.down : ARROW.flat}${ltr(fmt(Math.abs(v), 1))}</span>`;
function barsPair(d, c) {          // two bars per category: the first measure (dark) and the second (light), on one shared scale
  const vs = c.bars.flatMap(b => [b.value, b.value2]), mn = Math.min(0, ...vs), mx = Math.max(0, ...vs), rg = (mx - mn) || 1, z = -mn / rg * 100;
  d.append(el('div', 'udlg', `<span><i style="background:var(--ink)"></i>${c.labels[0]}</span><span><i style="background:var(--s1);opacity:.6"></i>${c.labels[1]}</span>`));
  const w = el('div', 'bars pair');
  const one = (v, cls) => { const len = Math.abs(v) / rg * 100, left = v >= 0 ? z : z - len; return `<span class="t" style="--z:${z}%"><span class="f ${cls}" style="left:${left}%;width:${Math.max(len, .4)}%"></span></span><span class="v">${barFmt(v)}</span>`; };
  for (const b of c.bars) { const r = el('div', 'bar2'); r.innerHTML = `<span class="l">${b.label}</span><span class="pr">${one(b.value, 'a')}${one(b.value2, 'b')}</span>`; w.append(r); }
  d.append(w);
}

init();
})();
