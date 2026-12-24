// เกณฑ์ "พื้นที่สีเขียวเพียงพอ" แบบหลายระดับ (คอมเมนต์อาจารย์ 27 พ.ย. 2569)
//
// ใช้ขาของกฎ 3-30-300 ที่ดาวเทียมวัดได้ 2 ขา แล้วจัดระดับตามจำนวนขาที่ผ่าน:
//   "30"  เรือนยอดไม้ปกคลุม ≥ 30% ของพื้นที่ (Konijnendijk 2023)
//   "300" ประชากรอยู่ในระยะ 300 ม. จากต้นไม้ (ใช้แทนระยะถึงพื้นที่สีเขียวสาธารณะ) (Konijnendijk 2023; WHO Europe 2016)
// ข้อมูลมาจาก GET /analysis/sufficiency (อ่าน cache อย่างเดียว · ดู backend
// routers/maps/analysis/sufficiency.py)
//
// ทำไมไม่ใช้ m²/คน: m2_per_person_urban นับพืชพรรณทุกชนิดในเขตเมือง ทุกจังหวัดจึงเกิน
// เกณฑ์ m²/คนที่มีแหล่งอ้างอิงทุกตัว (ต่ำสุด กทม. ~36 ค่ากลาง ~950 m²/คน ปี 2025)
// ระดับจึงเป็น "ระดับของค่าที่วัดได้" ไม่ใช่คำตัดสินว่าจังหวัดผ่านหรือไม่ผ่าน
//
// เส้นผ่านของขา 300 ม. = 100% ตามตัวกฎที่เขียนว่า "ทุกคน" (เจ้าของเคาะ 5 ธ.ค. 2569)
// ผล warm 77 จังหวัด: 73.1-99.5% จึงยังไม่มีจังหวัดใดถึง แผงสรุปจึงแสดงช่วงค่าที่วัดได้คู่ด้วย (legSummary)
// ถ้าพบแหล่งอ้างอิงที่กำหนดสัดส่วนอื่น ให้แก้ target ที่นี่พร้อมแหล่งอ้างอิงใน source
// แก้ค่าที่ไฟล์นี้ที่เดียว ทุกจุดบนหน้าเว็บ (แผงสรุปประเทศ สีแผนที่ คำอธิบายสี) อ่านจากที่นี่

export const SUFFICIENCY_IS_DRAFT = false;

export const SUFFICIENCY_LEGS = [
  {
    id: 'canopy', key: 'canopy_pct', target: 30, rule: '30',
    label: 'เรือนยอดไม้ ≥ 30% ของพื้นที่',
    short: 'ร่มเงาไม้ 30%',
    source: 'Konijnendijk (2023) · ESA WorldCover 2021 ทั้งจังหวัด',
  },
  {
    id: 'access', key: 'access_pct', target: 100, rule: '300',
    label: 'ประชากรทุกคนอยู่ในระยะ 300 ม. จากต้นไม้',
    short: 'เข้าถึงใน 300 ม.',
    source: 'Konijnendijk (2023); WHO Europe (2016) · ใช้ระยะถึงต้นไม้แทนระยะถึงสวน · ESA WorldCover 2021 + WorldPop',
  },
];

// สีเป็นสเกลลำดับสีเดียว (teal อ่อน → เข้ม) ให้ต่างจากสเกล NDVI สีเขียวของแผนที่เดิม
// และไม่ใช้แดง/เขียว เพื่อไม่ให้อ่านเป็นสอบตก/สอบผ่าน
export const SUFFICIENCY_LEVELS = [
  { id: 'met-0', met: 0, label: 'ยังไม่ถึงเกณฑ์ข้อใด', color: '#99f6e4' },
  { id: 'met-1', met: 1, label: 'ถึงเกณฑ์ 1 ข้อ', color: '#2dd4bf' },
  { id: 'met-2', met: 2, label: 'ถึงเกณฑ์ทั้ง 2 ข้อ', color: '#0f766e' },
];

const isNum = (v) => typeof v === 'number' && Number.isFinite(v);

/** ผลรายขาของจังหวัดหนึ่ง: met = จำนวนขาที่ถึงเกณฑ์ · known = จำนวนขาที่มีข้อมูล */
export function legStatus(row) {
  let met = 0, known = 0;
  const legs = {};
  for (const leg of SUFFICIENCY_LEGS) {
    const v = row?.[leg.key];
    if (!isNum(v)) { legs[leg.id] = null; continue; }
    known += 1;
    legs[leg.id] = v >= leg.target;
    if (legs[leg.id]) met += 1;
  }
  return { met, known, legs };
}

/** ระดับของจังหวัด หรือ null ถ้ายังไม่มีข้อมูลขาใดเลย */
export function sufficiencyLevel(row) {
  const { met, known } = legStatus(row);
  if (known === 0) return null;
  return SUFFICIENCY_LEVELS.find(l => l.met === met) || null;
}

/** นับจำนวนจังหวัดในแต่ละระดับ · partial = จังหวัดที่มีข้อมูลไม่ครบทุกขา */
export function countByLevel(rows = []) {
  const counts = Object.fromEntries(SUFFICIENCY_LEVELS.map(l => [l.id, 0]));
  let noData = 0, partial = 0;
  for (const r of rows) {
    const { known } = legStatus(r);
    const lv = sufficiencyLevel(r);
    if (!lv) { noData += 1; continue; }
    counts[lv.id] += 1;
    if (known < SUFFICIENCY_LEGS.length) partial += 1;
  }
  return { counts, noData, partial };
}

/** จำนวนจังหวัดที่มีข้อมูลของแต่ละขา */
export function legCoverage(rows = []) {
  return Object.fromEntries(SUFFICIENCY_LEGS.map(leg =>
    [leg.id, rows.filter(r => isNum(r?.[leg.key])).length]));
}

/** สรุปค่าจริงของแต่ละขา: n · passed (จำนวนที่ถึงเส้น) · min · median · max (null ถ้าไม่มีข้อมูล)
 *  ใช้แสดงตัวเลขจริงคู่กับจำนวนที่ผ่าน เพราะขา 300 ม. ตั้งเส้นไว้ 100% อาจไม่มีจังหวัดใดถึง */
export function legSummary(rows = []) {
  return Object.fromEntries(SUFFICIENCY_LEGS.map(leg => {
    const vs = rows.map(r => r?.[leg.key]).filter(isNum).sort((a, b) => a - b);
    const n = vs.length;
    if (!n) return [leg.id, { n: 0, passed: 0, min: null, median: null, max: null }];
    const mid = Math.floor(n / 2);
    const median = n % 2 ? vs[mid] : (vs[mid - 1] + vs[mid]) / 2;
    return [leg.id, {
      n, passed: vs.filter(v => v >= leg.target).length, min: vs[0], median, max: vs[n - 1],
    }];
  }));
}

const hexToRgb = (hex) => [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16));

/** สีระบายจังหวัดบนแผนที่ — ไม่มีข้อมูลใช้สีเดียวกับ "ยังไม่มีข้อมูล" ของสเกลอื่น */
export function getSufficiencyRgba(row, alpha = 200) {
  const lv = sufficiencyLevel(row);
  if (!lv) return [225, 228, 222, alpha];
  return [...hexToRgb(lv.color), alpha];
}

// ── สหสัมพันธ์ (ใช้กับกราฟประชากรเทียบอุณหภูมิ) ─────────────────────────────

/** Pearson r · คืน null ถ้าข้อมูลน้อยกว่า 3 คู่หรือค่าคงที่ */
export function pearson(xs, ys) {
  const n = Math.min(xs.length, ys.length);
  if (n < 3) return null;
  const mx = xs.reduce((a, b) => a + b, 0) / n;
  const my = ys.reduce((a, b) => a + b, 0) / n;
  let sxy = 0, sxx = 0, syy = 0;
  for (let i = 0; i < n; i++) {
    const dx = xs[i] - mx, dy = ys[i] - my;
    sxy += dx * dy; sxx += dx * dx; syy += dy * dy;
  }
  if (sxx === 0 || syy === 0) return null;
  return sxy / Math.sqrt(sxx * syy);
}

// อันดับแบบเฉลี่ยเมื่อค่าซ้ำ (average ranks) — มาตรฐานของ Spearman
function ranks(values) {
  const idx = values.map((v, i) => [v, i]).sort((a, b) => a[0] - b[0]);
  const out = new Array(values.length);
  for (let i = 0; i < idx.length;) {
    let j = i;
    while (j + 1 < idx.length && idx[j + 1][0] === idx[i][0]) j++;
    const avg = (i + j) / 2 + 1;
    for (let k = i; k <= j; k++) out[idx[k][1]] = avg;
    i = j + 1;
  }
  return out;
}

/** Spearman ρ = Pearson ของอันดับ */
export function spearman(xs, ys) {
  const n = Math.min(xs.length, ys.length);
  if (n < 3) return null;
  return pearson(ranks(xs.slice(0, n)), ranks(ys.slice(0, n)));
}

/**
 * จับคู่แถว ranking กับค่า LST รายจังหวัดของปีเดียวกัน
 * x = ความหนาแน่นประชากรเขตเมือง (คน/km²), y = LST เฉลี่ยทั้งจังหวัด (°C)
 * ตัดจังหวัดที่ขาดค่าใดค่าหนึ่งทิ้ง (ไม่เดาค่าแทน)
 */
export function joinPopulationLst(rows = [], lstByProvince = {}, year) {
  const out = [];
  for (const r of rows) {
    const lst = lstByProvince?.[r.province]?.[String(year)];
    const pop = r.population_urban, area = r.urban_area_km2;
    if (!isNum(lst) || !isNum(pop) || !isNum(area) || area <= 0 || pop <= 0) continue;
    out.push({ province: r.province, density: pop / area, lst, m2: r.m2_per_person_urban });
  }
  return out;
}
