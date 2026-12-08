/* Excel export, loaded on the first download click (not part of the page's first load). A plain .xlsx writer without a library, and the data model of every chart and table. */
(() => {
'use strict';
const crcT = (() => { const t = []; for (let n = 0; n < 256; n++) { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xEDB88320 ^ (c >>> 1) : c >>> 1; t[n] = c >>> 0; } return t; })();
const crc32 = b => { let c = 0xFFFFFFFF; for (const x of b) c = crcT[(c ^ x) & 255] ^ (c >>> 8); return (c ^ 0xFFFFFFFF) >>> 0; };
function zipStore(files) {
  const enc = new TextEncoder(), parts = [], cd = []; let off = 0;
  const u16 = n => [n & 255, (n >> 8) & 255], u32 = n => [n & 255, (n >>> 8) & 255, (n >>> 16) & 255, (n >>> 24) & 255];
  for (const [name, text] of files) {
    const nm = enc.encode(name), data = enc.encode(text), crc = crc32(data);
    const lh = new Uint8Array([0x50, 0x4b, 3, 4, ...u16(20), ...u16(0x0800), ...u16(0), ...u16(0), ...u16(0x21), ...u32(crc), ...u32(data.length), ...u32(data.length), ...u16(nm.length), ...u16(0)]);
    parts.push(lh, nm, data);
    cd.push(new Uint8Array([0x50, 0x4b, 1, 2, ...u16(20), ...u16(20), ...u16(0x0800), ...u16(0), ...u16(0), ...u16(0x21), ...u32(crc), ...u32(data.length), ...u32(data.length), ...u16(nm.length), ...u16(0), ...u16(0), ...u16(0), ...u16(0), ...u32(0), ...u32(off)]), nm);
    off += lh.length + nm.length + data.length;
  }
  const cdLen = cd.reduce((a, b) => a + b.length, 0);
  const end = new Uint8Array([0x50, 0x4b, 5, 6, 0, 0, 0, 0, ...u16(files.length), ...u16(files.length), ...u32(cdLen), ...u32(off), 0, 0]);
  return new Blob([...parts, ...cd, end], { type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' });
}
function xlsxBlob(sheets) {            // sheets: [{ name, rows: [[cell...]] }]; strings and numbers, right-to-left, bold header row
  const xesc = t => String(t).replace(/[&<>]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' }[c]));
  const col = i => { let r = ''; i++; while (i) { const m = (i - 1) % 26; r = String.fromCharCode(65 + m) + r; i = Math.floor((i - 1) / 26); } return r; };
  const sheetXml = rows => `<?xml version="1.0" encoding="UTF-8" standalone="yes"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetViews><sheetView rightToLeft="1" workbookViewId="0"/></sheetViews><cols><col min="1" max="1" width="40" customWidth="1"/><col min="2" max="2" width="14" customWidth="1"/><col min="3" max="60" width="12" customWidth="1"/></cols><sheetData>` +
    rows.map((r, ri) => `<row r="${ri + 1}">` + r.map((v, ci) => v == null || v === '' ? '' : typeof v === 'number' ? `<c r="${col(ci)}${ri + 1}"><v>${v}</v></c>` : `<c r="${col(ci)}${ri + 1}" t="inlineStr"${ri === 0 ? ' s="1"' : ''}><is><t xml:space="preserve">${xesc(v)}</t></is></c>`).join('') + '</row>').join('') + '</sheetData></worksheet>';
  const files = [
    ['[Content_Types].xml', `<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>${sheets.map((_, i) => `<Override PartName="/xl/worksheets/sheet${i + 1}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>`).join('')}</Types>`],
    ['_rels/.rels', '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>'],
    ['xl/workbook.xml', `<?xml version="1.0" encoding="UTF-8" standalone="yes"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>${sheets.map((x, i) => `<sheet name="${xesc(x.name)}" sheetId="${i + 1}" r:id="rId${i + 1}"/>`).join('')}</sheets></workbook>`],
    ['xl/_rels/workbook.xml.rels', `<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">${sheets.map((_, i) => `<Relationship Id="rId${i + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet${i + 1}.xml"/>`).join('')}<Relationship Id="rId${sheets.length + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>`],
    ['xl/styles.xml', '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><fonts count="2"><font><sz val="11"/><name val="Calibri"/></font><font><b/><sz val="11"/><name val="Calibri"/></font></fonts><fills count="2"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill></fills><borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders><cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs><cellXfs count="2"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/><xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1"/></cellXfs><cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>'],
    ...sheets.map((x, i) => [`xl/worksheets/sheet${i + 1}.xml`, sheetXml(x.rows)])
  ];
  return zipStore(files);
}

/* ---------------------------------------------------------------- what each chart or table exports
   Every model returns sheets [{ title, rows }]: ALL periods the data holds (not only the visible ones), the user's current selections applied (chosen lines, region, month, tab = real or
   current prices), a second sheet with the rebased values when the chart is rebased, Arabic headers, and an info block under the data (title, unit, source, release, notes). */
const r6 = v => typeof v === 'number' && isFinite(v) ? +v.toFixed(6) : v == null ? '' : v;
const REBASE_NOTE = 'الأرقام المعاد أساسها ليست أرقام الهيئة: نحسبها في هذا الموقع بقسمة كل رقم على رقم الفترة الأولى الظاهرة.';
const periodsOf = series => [...new Set(series.flatMap(s => s.points.map(p => p[0])))].sort();
function seriesRows(series, head0 = 'الفترة') {
  const per = periodsOf(series), maps = series.map(s => new Map(s.points.map(p => [p[0], p[1]])));
  return [[head0, ...series.map(s => s.label)], ...per.map(p => [p, ...maps.map(m => r6(m.get(p)))])];
}
function info(c, ctx, extra = []) {
  const src = c.source || {}, rep = ctx.rep, rows = [[], ['معلومات'], ['العنوان', c.title], ['الوحدة', c.unit || ''], ['المقياس', c.scale && c.scale !== 1 ? String(c.scale) : 'كما في الوحدة أعلاه'],
    ['المصدر', `الهيئة العامة للإحصاء، ${rep.name_ar}${src.sheet ? '، ورقة ' + src.sheet : ''}`], ['رابط الملف', src.file || ''], ['تاريخ الإصدار', src.release || rep.release_date || ''], ['آخر فترة', ctx.plabel(c.period || rep.period)]];
  for (const [k, v] of extra) if (v != null && v !== '') rows.push([k, v]);
  if (c.note) rows.push(['ملاحظة', c.note]);
  if (typeof c.computed === 'string') rows.push(['ملاحظة', c.computed]); else if (c.computed) rows.push(['ملاحظة', 'الأرقام محسوبة من نسب الهيئة المنشورة، وليست رقماً منشوراً بذاته.']);
  return rows;
}
const H = {};
H.line = H.gbars = (c, st, ctx) => {
  let ser = c.series, sel = [];
  if (c.selectable) { const want = (st && st.chosen) || (c.compare_levels ? c.default.slice(0, 1) : c.default); ser = want.map(l => c.series.find(s => s.label === l)).filter(Boolean); sel = [['الخطوط المختارة', ser.map(s => s.label).join('، ')]]; }
  const out = [{ title: c.title, rows: [...seriesRows(ser.map(s => ({ ...s, label: s.weight != null ? `${s.label} (الوزن ${s.weight}%)` : s.label }))), ...info(c, ctx, sel)] }];
  if ((c.rebase || (c.compare_levels && ser.length >= 2)) && c.selectable) {
    const n = st && st.n != null ? st.n : ctx.defaultN(c, c.series), r = ctx.rebaseAt(ctx.lastN(ser, n));
    out.push({ title: c.title + ' معاد الأساس', rows: [...seriesRows(r.series.map(s => ({ label: s.label, points: s.points.map(p => [p[0], p[1]]) }))), ...info(c, ctx, [...sel, ['الأساس', `100 = ${ctx.plabel(r.first)} (أول فترة ظاهرة، وتتغير بتغيير الفترة المعروضة)`], ['تنبيه', REBASE_NOTE]])] });
  }
  return out;
};
H.donuts = (c, st, ctx) => {          // every group, every period held: the shares (and the amounts when the chart carries them), the picked period named in the info block
  const out = [], pk = (st && st.period) || c.default;
  for (const g of c.groups) {
    const keys = Object.keys(g.periods), labels = [...new Set(keys.flatMap(k => g.periods[k].slices.map(s => s.label)))];
    const sh = labels.map(l => ({ label: l, points: keys.map(k => { const f = g.periods[k].slices.find(s => s.label === l); return [k, f ? f.value : null]; }) }));
    out.push({ title: (g.title ? g.title + ' ' : '') + c.title, rows: [...seriesRows(sh), ...info(c, ctx, [['الفترة المختارة على الشاشة', (c.options.find(o => o.key === pk) || {}).label || pk]])] });
    if (keys.some(k => g.periods[k].slices.some(s => s.amount != null))) {
      const am = labels.map(l => ({ label: l, points: keys.map(k => { const f = g.periods[k].slices.find(s => s.label === l); return [k, f ? f.amount : null]; }) }));
      out.push({ title: (g.title ? g.title + ' ' : '') + 'القيم', rows: [...seriesRows(am), ...info(c, ctx, [['الوحدة', c.amount_unit || '']])] });
    }
  }
  return out;
};
H.panels = (c, st, ctx) => {
  const a = c.series[0], b = c.series2[0];
  return [{ title: c.title, rows: [...seriesRows([{ label: `${a.label} (${c.unit})`, points: a.points }, { label: `${b.label} (${c.unit2})`, points: b.points }]), ...info(c, ctx)] }];
};
H.bars = (c, st, ctx) => {
  const h = c.history, out = [];
  if (h) out.push({ title: c.title, rows: [...seriesRows(h.rows.map(r => ({ label: r.label, points: h.periods.map((p, i) => [p, r.values[i]]) }))), ...info(c, ctx)] });
  else out.push({ title: c.title, rows: [['البند', 'القيمة', 'الوزن %'], ...c.bars.map(b => [b.label, r6(b.value), r6(b.weight)]), ...info(c, ctx, [['ملاحظة', 'تحتوي هذه الورقة آخر فترة فقط؛ لا يحمل الموقع لهذا الرسم أكثر منها.']])] });
  if (h && c.bars.some(b => b.weight != null)) out.push({ title: c.title + ' آخر فترة', rows: [['البند', 'القيمة', 'الوزن %'], ...c.bars.map(b => [b.label, r6(b.value), r6(b.weight)]), ...info(c, ctx)] });
  return out;
};
H.bars_pair = (c, st, ctx) => {
  const h = c.history, order = c.bars.map(b => b.label), cols = [];
  for (const l of order) { const ra = h.a.rows.find(r => r.label === l), rb = h.b.rows.find(r => r.label === l); cols.push({ label: `${l} (${c.labels[0]})`, points: h.a.periods.map((p, i) => [p, ra.values[i]]) }, { label: `${l} (${c.labels[1]})`, points: h.b.periods.map((p, i) => [p, rb.values[i]]) }); }
  return [{ title: c.title, rows: [...seriesRows(cols), ...info(c, ctx)] }];
};
H.table_months = (c, st, ctx) => {
  const h = c.history;
  return [{ title: c.title, rows: [...seriesRows(h.rows.map(r => ({ label: r.label, points: h.periods.map((p, i) => [p, r.values[i]]) }))), ...info(c, ctx, [['ملاحظة', 'مستويات الرقم القياسي الشهرية كاملة؛ الجدول المعروض في الورقة التالية.']])] },
    { title: c.title + ' الجدول', rows: [['النشاط', 'الوزن %', ...c.periods.map(ctx.plabel), 'التغير السنوي %', 'التغير الشهري %'], ...c.rows.map(r => [r.label, r6(r.weight), ...r.vals.map(r6), r6(r.yoy), r6(r.mom)]), ...info(c, ctx)] }];
};
H.table_series = (c, st, ctx) => {
  const h = c.history, lab = r => (r.group ? r.group + ' / ' : '') + r.label;
  return [{ title: c.title, rows: [...seriesRows(h.rows.map(r => ({ label: r.label, points: h.periods.map((p, i) => [p, r.values[i]]) }))), ...info(c, ctx, [['ملاحظة', 'السلسلة الكاملة لكل بند؛ الجدول المعروض في الورقة التالية']])] },
    { title: c.title + ' الجدول', rows: [[c.corner || 'البند', ...c.periods.map(ctx.plabel)], ...c.rows.map(r => [lab(r), ...r.vals.map(r6)]), ...info(c, ctx)] }];
};
H.bars_period = (c, st, ctx) => [{ title: c.title, rows: [...seriesRows(c.items.map(it => ({ label: it.label, points: c.periods.map((p, i) => [p, it.values[i]]) }))), ...info(c, ctx, [['الشهر المختار على الشاشة', ctx.plabel((st && st.period) || c.default)]])] }];
H.bars_filter = async (c, st, ctx) => {
  const f = (st && st.filter) || c.default, cl = s => String(s).replace(/^.*\s\/\s/, '').trim(), g = c.groups[f] || [];
  const regions = (c.groups[c.filters[0]] || []).map(b => cl(b.label));
  const out = [{ title: c.title, rows: [[c.hist_src ? 'المنطقة' : 'البند', 'القيمة'], ...g.map(b => [cl(b.label), r6(b.value)]), ...info(c, ctx, [['الاختيار المختار', f], ['ملاحظة', c.hist_src ? 'تنشر الهيئة تفصيل الأقسام حسب المنطقة لآخر شهر فقط؛ التاريخ الكامل للرقم العام في الورقة الثالثة.' : 'الجدول لآخر فترة منشورة؛ كل الاختيارات الأخرى في الورقة الثانية.']])] },
    { title: c.title + ' كل الاختيارات', rows: [[c.hist_src ? 'المنطقة' : 'البند', ...c.filters], ...regions.map(r => [r, ...c.filters.map(fl => { const b = (c.groups[fl] || []).find(x => cl(x.label) === r); return b ? r6(b.value) : ''; })]), ...info(c, ctx)] }];
  if (c.hist_src) {
    const h = await ctx.getJson(c.hist_src), names = Object.keys(h.series);
    out.push({ title: c.title + ' تاريخ الرقم العام', rows: [...seriesRows(names.map(n => ({ label: n, points: h.periods.map((p, i) => [p, h.series[n][i]]) }))), ...info(c, ctx, [['المحتوى', `التغير الشهري للرقم العام لكل منطقة، كل الأشهر (الجدول 4.3 للهيئة)`]])] });
  }
  return out;
};
H.waterfall = (c, st, ctx) => {
  const labs = []; for (const p of c.periods) for (const [l] of c.data[p]) if (!labs.includes(l)) labs.push(l);
  const rows = [['الفترة', ...labs, 'التضخم السنوي (المجموع)'], ...c.periods.map(p => { const m = new Map(c.data[p]); return [p, ...labs.map(l => r6(m.get(l))), r6(c.totals[p])]; })];
  return [{ title: c.title, rows: [...rows, ...info(c, ctx, [['الشهر المختار على الشاشة', ctx.plabel((st && st.period) || c.default)]])] }];
};
H.table_sections = async (c, st, ctx) => {
  const cols = Object.entries(c.sections[0].columns), rows = [['القسم', 'البند', 'المستوى', ...cols.map(x => x[1])]];
  for (const s of c.sections) for (const r of s.rows) rows.push([s.label, r.label, r.level || 1, ...cols.map(([k]) => r6(r[k]))]);
  const out = [{ title: c.title, rows: [...rows, ...info(c, ctx, [['ملاحظة', 'الجدول لآخر شهر؛ التاريخ الكامل لما تنشره الهيئة منه في الورقتين التاليتين.']])] }];
  if (c.hist_src) {
    const h = await ctx.getJson(c.hist_src), cs = [];
    for (const s of c.sections) for (const r of s.rows) if (r.hk && h.series[r.hk]) cs.push({ hk: r.hk, label: `${s.label} › ${r.label}` });
    const mk = k => cs.map(x => ({ label: x.label, points: h.periods.map((p, i) => [p, h.series[x.hk][k][i]]) }));
    const note = `البنود المشمولة ${cs.length} من ${c.sections.reduce((n, s) => n + s.rows.length, 0)}؛ البنود الأعمق تنشرها الهيئة لآخر شهر فقط`;
    const yoy = c.hist_measure === 'yoy';
    out.push({ title: c.title + ' مستوى الرقم القياسي', rows: [...seriesRows(mk('index')), ...info(c, ctx, [['المحتوى', 'الرقم القياسي الشهري لكل قسم ومجموعة (الجدول 5.1 للهيئة)'], ['ملاحظة', note]])] },
      { title: c.title + (yoy ? ' التغير السنوي' : ' التغير الشهري'), rows: [...seriesRows(mk(c.hist_measure)), ...info(c, ctx, [['المحتوى', yoy ? 'معدل التغير السنوي المنشور (الجدول 5.2 للهيئة)' : 'معدل التغير الشهري المنشور (الجدول 5.3 للهيئة)'], ['ملاحظة', note]])] });
  }
  return out;
};
H.trade_matrix = async (c, st, ctx) => {
  const d = await ctx.getJson(c.src), cols = [];
  for (const r of d.rows) cols.push({ label: `${r.label} - الصادرات`, points: d.periods.map((p, i) => [p, r.x[i]]) }, { label: `${r.label} - الواردات`, points: d.periods.map((p, i) => [p, r.m[i]]) },
    { label: `${r.label} - الصافي`, points: d.periods.map((p, i) => [p, r.x[i] == null && r.m[i] == null ? null : (r.x[i] || 0) - (r.m[i] || 0)]) });
  return [{ title: c.title, rows: [...seriesRows(cols), ...info(c, ctx, [['الفترة المختارة على الشاشة', ctx.plabel((st && st.period) || d.default)]])] }];
};
H.trade_cs = async (c, st, ctx) => {
  const d = await ctx.getJson(c.src), si = st && st.sec != null ? st.sec : 0, rows = [['الفترة', 'الدولة', 'الصادرات', 'الواردات', 'الصافي']];
  d.periods.forEach((p, i) => { for (const [n, x, m] of d.data[si + '|' + i] || []) rows.push([p, n, r6(x), r6(m), x == null && m == null ? '' : r6((x || 0) - (m || 0))]); });
  return [{ title: c.title, rows: [...rows, ...info(c, ctx, [['القسم المختار', d.sections[si]], ['الفترة المختارة على الشاشة', ctx.plabel((st && st.period) || d.default)]])] }];
};
H.avg_picker = async (c, st, ctx) => {
  const d = await ctx.getJson(c.src), P = d.periods, all = [];
  d.divisions.forEach(dv => dv.groups.forEach(g => g.items.forEach(it => all.push({ ...it, key: dv.label + '|' + g.label + '|' + it.label }))));
  let its = st && st.its;
  if (!its || !its.length) its = (d.default || []).map(l => all.find(x => x.label === l)).filter(Boolean);
  if (!its.length) its = [all[0]];
  const head = it => `${it.label} (${it.unit})`, notes = its.filter(it => it.breaks && it.breaks.length).map(it => `${it.label}: تغيرت الوحدة عند ${it.breaks.map(b => ctx.plabel(P[b])).join('، ')} فلا تُقارن الأسعار قبلها وبعدها`);
  const out = [{ title: c.title, rows: [['الفترة', ...its.map(head)], ...P.map((p, i) => [p, ...its.map(it => r6(it.prices[i]))]), ...info(c, ctx, [['المنتجات المختارة', its.map(it => it.label).join('، ')], ['الأسعار', 'بالريال السعودي للوحدة المذكورة بجانب كل منتج'], ...notes.map(n => ['وحدة', n])])] }];
  if (its.length >= 2) {
    const n = st && st.n != null ? st.n : 0, b0 = n ? Math.max(0, P.length - n) : 0, base = its.map(it => { for (let i = b0; i < P.length; i++) if (it.prices[i] != null) return [i, it.prices[i]]; return null; });
    out.push({ title: c.title + ' معاد الأساس', rows: [['الفترة', ...its.map(head)], ...P.map((p, i) => [p, ...its.map((it, j) => base[j] && i >= base[j][0] && it.prices[i] != null ? r6(it.prices[i] / base[j][1] * 100) : '')]).filter((_, i) => i >= b0),
      ...info(c, ctx, [['الأساس', `100 = ${ctx.plabel(P[b0])} (أول فترة ظاهرة)`], ['تنبيه', REBASE_NOTE]])] });
  }
  return out;
};
async function build(c, ctx) {
  const fn = H[c.kind]; if (!fn) throw new Error('no export for ' + c.kind);
  return fn(c, ctx.state(c) || {}, ctx);
}
const SHEET_BAD = /[\[\]:*?\/\\]/g;
function sheetName(s, used) {
  let n = String(s).replace(SHEET_BAD, ' ').replace(/\s+/g, ' ').trim().replace(/^'+|'+$/g, '').slice(0, 31) || 'Sheet', b = n, i = 2;
  while (used.has(n.toLowerCase())) { const suf = ' ' + i++; n = b.slice(0, 31 - suf.length) + suf; }
  used.add(n.toLowerCase()); return n;
}
function save(sheets, file) {
  const used = new Set(), a = document.createElement('a');
  a.href = URL.createObjectURL(xlsxBlob(sheets.map(s => ({ name: sheetName(s.title, used), rows: s.rows })))); a.download = file;
  document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 4000);
}
const flat = (charts, pre = '') => charts.flatMap((c, i) => [[pre + (i + 1), c], ...(c.details ? flat(c.details, pre + (i + 1) + '.') : [])]);
window.GastatExport = {
  version: 1,
  async downloadChart(c, ctx) {
    save(await build(c, ctx), `${ctx.rep.slug}-${c.slug || 'chart'}-${c.period || ctx.rep.period}.xlsx`);
  },
  async downloadCard(rep, ctx, charts) {
    const all = flat(charts), sheets = [];
    const guide = [['البطاقة', rep.name_ar], ['آخر فترة', ctx.plabel(rep.period)], ['تاريخ الإصدار', rep.release_date || ''], ['المصدر', 'الهيئة العامة للإحصاء'], [], ['الورقة', 'العنوان', 'الوحدة']];
    sheets.push({ title: 'عن البطاقة', rows: guide });
    for (const [num, c] of all) {
      let ss; try { ss = await build(c, ctx); } catch (e) { continue; }
      ss.forEach((s, k) => { sheets.push({ title: `${num} ${k ? s.title.slice(c.title.length).trim() || 'ثانية' : (c.tab ? c.tab + ' - ' : '') + c.title}`, rows: s.rows }); });
      guide.push([num, (c.tab ? c.tab + ' - ' : '') + c.title, c.unit || '']);
    }
    save(sheets, `${rep.slug}-card-${rep.period}.xlsx`);
  },
  build,                        // used by tests
};
})();
