// คำอธิบายผลแนวโน้มเป็นภาษาคน ใช้ร่วมกันทั้งแท็บ CSV และ PDF เพื่อให้พูดตรงกันเสมอ
import { LATEST_FULL_YEAR } from '../constants';

export const MONTHS_TH = [
  'มกราคม', 'กุมภาพันธ์', 'มีนาคม', 'เมษายน', 'พฤษภาคม', 'มิถุนายน',
  'กรกฎาคม', 'สิงหาคม', 'กันยายน', 'ตุลาคม', 'พฤศจิกายน', 'ธันวาคม',
];

export const TREND_METRICS = {
  ndvi_mean:      { label: 'NDVI', unit: '', diffUnit: '', digits: 3, limits: [-1, 1] },
  green_area_pct: { label: 'พื้นที่สีเขียว', unit: '%', diffUnit: ' จุดเปอร์เซ็นต์', digits: 1, limits: [0, 100] },
  lst_mean:       { label: 'อุณหภูมิผิวพื้น', unit: '°C', diffUnit: ' °C', digits: 1 },
};

// ชื่อตัวชี้วัดกลางประโยค · คำอังกฤษต้องเว้นวรรคจากคำไทยรอบข้าง คำไทยเขียนติดกันได้เลย
export const trendInText = (metric) => {
  const { label } = TREND_METRICS[metric];
  return /[A-Za-z]$/.test(label) ? ` ${label} ` : label;
};

// NDVI กับพื้นที่สีเขียวมาในคำตอบเดียวกัน สลับดูได้โดยไม่ต้องโหลดใหม่
export const trendGroup = (metric) => (metric === 'lst_mean' ? 'lst' : 'ndvi');

// Mann-Kendall ที่ p < 0.05 เป็นไปไม่ได้เลยเมื่อมีไม่ถึง 5 จุด (4 จุดที่เพิ่มทุกปียังได้ p = 0.089)
const MIN_TEST_YEARS = 3;
const MIN_CLEAR_YEARS = 5;

export const formatTrendValue = (metric, value) => {
  if (value == null) return '—';
  const { unit, digits } = TREND_METRICS[metric];
  return `${value.toFixed(digits)}${unit === '%' ? '%' : unit && ` ${unit}`}`;
};
/** ช่วง 95% เป็นข้อความ · null เมื่อเส้นชนขอบที่เป็นไปได้ (เช่น 100%) ช่วงจะหดเหลือค่าเดียวทั้งที่ไม่ได้แม่นขึ้น */
export const forecastRange = (metric, { lo, hi }) => (
  lo === hi ? null : `${formatTrendValue(metric, lo)} ถึง ${formatTrendValue(metric, hi)}`);
export const trendMetricName = (metric) => {
  const { label, unit } = TREND_METRICS[metric];
  return unit ? `${label} (${unit})` : label;
};
export const trendPeriod = (month) => (month ? `เฉพาะเดือน${MONTHS_TH[month - 1]}` : 'ทั้งปี');
export const trendTitle = (month) => (month ? `แนวโน้ม${trendPeriod(month)}` : 'แนวโน้มรายปี');

// ชื่อเขตของกรุงเทพฯ มีคำว่า "เขต" ติดมาแล้ว ส่วนอำเภอไม่มี
export const trendArea = ({ selectedProvince, selectedDistrict }) => {
  if (!selectedDistrict) return selectedProvince || '';
  const district = /^(เขต|อำเภอ)/.test(selectedDistrict) ? selectedDistrict : `อำเภอ${selectedDistrict}`;
  return `${district} ${selectedProvince === 'กรุงเทพมหานคร' ? '' : 'จังหวัด'}${selectedProvince || ''}`;
};

/** เวลาถ่ายภาพ (ISO) เป็นเวลาไทย · หน้านี้ใช้ปี ค.ศ. เป็นหลัก จึงต้องเขียน พ.ศ. กำกับ */
export const formatImageTime = (iso) => {
  const at = new Date(iso);
  if (!iso || Number.isNaN(at.getTime())) return '—';
  const parts = Object.fromEntries(new Intl.DateTimeFormat('th-TH-u-ca-buddhist-nu-latn', {
    day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit',
    hourCycle: 'h23', timeZone: 'Asia/Bangkok',
  }).formatToParts(at).map(p => [p.type, p.value]));
  return `${parts.day} ${parts.month} พ.ศ. ${parts.year} เวลา ${parts.hour}:${parts.minute} น.`;
};

const formatP = (p) => (p < 0.001 ? 'p < 0.001' : `p = ${p.toFixed(3)}`);

const forecastNotesOf = (forecast, metric, test) => {
  const notes = [];
  const { limits } = TREND_METRICS[metric];
  const stuck = limits && forecast?.points.find(p => p.lo === p.hi && limits.includes(p.value));
  if (stuck) {
    const end = stuck.value === limits[1] ? 'สูงสุด' : 'ต่ำสุด';
    notes.push(`เส้นแนวโน้มไปถึงค่า${end}ที่เป็นไปได้ (${formatTrendValue(metric, stuck.value)}) ตั้งแต่ปี ${stuck.x} จึงบอกช่วงของค่าไม่ได้`);
  }
  if (forecast && test?.trend === 'no trend') notes.push('ผลทดสอบยังไม่ชัดเจน ค่าที่คาดไว้จึงเป็นเพียงแนวทาง');
  return notes;
};

/** แปลผลของตัวชี้วัดที่เลือกเป็นประโยค
 *  verdict = คำตอบหลัก (ตัวหนา) · change = ต่างกันเท่าไหร่ · notes = ข้อจำกัด · forecastNotes = ข้อควรระวังของค่าที่คาดไว้
 *  advice = ควรกดอะไรต่อ แสดงเฉพาะบนจอ ไม่ลงไฟล์ส่งออก
 *  usable = ปีที่ใช้ทดสอบได้ · unfinished = ปีที่มีค่าแต่ภาพยังไม่ครบ จึงแสดงแต่ไม่ใช้ทดสอบ */
export function describeTrend({ trendData = [], trendMetric, trendMonth = null, trendTest = null, trendForecast = null, trendGaps = [] }) {
  const { digits, diffUnit } = TREND_METRICS[trendMetric];
  const name = trendInText(trendMetric).trimStart();
  const withValue = trendData.filter(d => d[trendMetric] != null);
  const missing = trendTest?.missing?.[trendMetric] ?? trendGaps.map(g => g.year);
  // โหมดเดือน: มีค่าอยู่แต่ระบบไม่นับ แปลว่าคิดไว้ตอนที่เดือนนั้นยังไม่จบ
  const unfinished = trendMonth
    ? withValue.map(d => d.year).filter(y => missing.includes(y))
    : withValue.map(d => d.year).filter(y => (trendTest?.excluded ?? []).includes(y) || y > LATEST_FULL_YEAR);
  const usable = withValue.filter(d => !unfinished.includes(d.year));
  const test = trendTest?.results?.[trendMetric] ?? null;
  const month = trendMonth && MONTHS_TH[trendMonth - 1];

  // เทียบปีแรกกับปีสุดท้ายที่ใช้ได้ คนอ่านอยากรู้ว่าต่างกันเท่าไหร่ ไม่ใช่แค่ทิศทาง
  // ลบจากเลขที่ปัดแล้วเท่าที่แสดง ไม่งั้นคนที่ลบเองจากตารางจะได้ไม่ตรงกับประโยคนี้
  let change = null;
  if (usable.length >= 2) {
    const first = usable[0], last = usable[usable.length - 1];
    const shown = (row) => Number(row[trendMetric].toFixed(digits));
    const diff = shown(last) - shown(first);
    const size = Math.abs(diff).toFixed(digits);
    change = Number(size) === 0
      ? `ค่าปี ${last.year} แทบไม่ต่างจากปี ${first.year}`
      : `ค่าปี ${last.year} ${diff > 0 ? 'สูง' : 'ต่ำ'}กว่าปี ${first.year} อยู่ ${size}${diffUnit}`;
  }

  let verdict, advice = null;
  const notes = [];
  if (test) {
    const numbers = `(Mann-Kendall ${formatP(test.p_value)} จาก ${test.n} ปี)`;
    if (test.trend === 'increasing') verdict = `${name}มีแนวโน้มเพิ่มขึ้นชัดเจนทางสถิติ ${numbers}`;
    else if (test.trend === 'decreasing') verdict = `${name}มีแนวโน้มลดลงชัดเจนทางสถิติ ${numbers}`;
    else {
      verdict = `${name}ยังสรุปไม่ได้ว่าเพิ่มหรือลด ${numbers}`;
      if (test.n < MIN_CLEAR_YEARS) {
        notes.push(`ข้อมูล ${test.n} ปีน้อยเกินกว่าจะได้ผลที่ชัดเจน`);
        advice = `ลองเลือกเพิ่มเป็น ${MIN_CLEAR_YEARS} ปีขึ้นไป`;
      }
    }
  } else if (usable.length < MIN_TEST_YEARS) {
    const need = `ต้องมีข้อมูลอย่างน้อย ${MIN_TEST_YEARS} ปีจึงจะทดสอบแนวโน้มและคาดการณ์ได้ ตอนนี้ใช้ได้ ${usable.length} ปี`;
    // สองปีก็เทียบกันได้แล้ว ให้คำตอบนั้นขึ้นก่อน เงื่อนไขของการทดสอบเป็นบรรทัดรอง
    verdict = change ?? need;
    if (change) notes.push(need);
    change = null;
  } else if (trendTest?.failed) {
    verdict = 'โหลดผลทดสอบและค่าคาดการณ์ไม่สำเร็จ';
    advice = `ค่าในกราฟยังใช้ได้ ${trendTest.reason ?? 'กดดูแนวโน้มอีกครั้งเพื่อลองใหม่'}`;
  } else if (trendMonth && missing.length) {
    verdict = `ไม่มีค่าเดือน${month}ที่ใช้ได้ของปี ${missing.join(', ')} จึงไม่ทดสอบแนวโน้มและไม่คาดการณ์`;
    advice = 'เอาปีนั้นออก แล้วกดดูแนวโน้มอีกครั้ง';
  } else {
    verdict = 'ยังทดสอบแนวโน้มของช่วงนี้ไม่ได้';
  }
  if (unfinished.length) {
    notes.push(trendMonth
      ? `ค่าของปี ${unfinished.join(', ')} คิดไว้ตอนที่ภาพเดือน${month}ยังไม่ครบ จึงไม่ใช้ทดสอบและคาดการณ์`
      : `ปี ${unfinished.join(', ')} ยังไม่จบ จึงไม่ใช้ทดสอบและคาดการณ์`);
  }

  const forecast = trendForecast?.[trendMetric]?.points?.length ? trendForecast[trendMetric] : null;
  return {
    verdict, advice, notes, change, test, forecast, usable, unfinished,
    forecastNotes: forecastNotesOf(forecast, trendMetric, test),
  };
}

const GAP_TEXT = { empty: 'ไม่มีข้อมูล', unfinished: 'เดือนนี้ยังไม่จบ', failed: 'โหลดไม่สำเร็จ' };
export const trendGapText = (reason) => GAP_TEXT[reason];

/** แถวของกราฟ หนึ่งแถวต่อปี · ปีที่ยังไม่จบกับปีที่คาดการณ์อาจเป็นปีเดียวกัน จึงรวมตามปี */
export function trendChartRows({ trendData, trendMetric, summary }) {
  // ค่าที่ภาพยังไม่ครบอยู่คนละช่อง (partial) จะได้เป็นจุดเดี่ยว ไม่มีเส้นทึบลากไปหา
  const byYear = new Map(trendData.filter(d => d[trendMetric] != null).map(d => [d.year,
    { year: d.year, [summary.unfinished.includes(d.year) ? 'partial' : 'value']: d[trendMetric] }]));
  const last = summary.usable[summary.usable.length - 1];
  if (summary.forecast && last) {
    // จุดสุดท้ายของค่าจริงใส่ forecast ด้วย เส้นประจะได้ลากต่อจากเส้นทึบพอดี
    byYear.get(last.year).forecast = last[trendMetric];
    summary.forecast.points.forEach(p => byYear.set(p.x, {
      year: p.x, ...byYear.get(p.x), forecast: p.value, band: [p.lo, p.hi], predicted: true,
    }));
  }
  return [...byYear.values()].sort((a, b) => a.year - b.year);
}

/** แกนอุณหภูมิพอดีกับค่าจริงและค่าที่คาดไว้ · ไม่ยืดตามแถบ 95% เพราะข้อมูล 3-4 ปีแถบกว้างได้
 *  หลายสิบองศาจนเส้นแบนราบ (bandCut = แถบล้นแกน ต้องบอกผู้ใช้)
 *  ticks กำหนดเองให้ห่างเท่ากันและเป็นองศาเต็ม ปล่อยให้กราฟเลือกจะได้ช่องไม่เท่ากัน เช่น 33, 35, 37, 38 */
export function trendAxis(rows, metric) {
  let domain = metric === 'ndvi_mean' ? [0, 1] : [0, 100];
  let ticks;
  if (metric === 'lst_mean') {
    const values = rows.flatMap(r => [r.value, r.partial, r.forecast]).filter(v => v != null);
    const lo = Math.min(...values), hi = Math.max(...values);
    const room = Math.max(1, (hi - lo) / 2);
    const bottom = Math.floor(lo - room);
    const step = Math.ceil((hi + room - bottom) / 4);
    ticks = values.length ? [0, 1, 2, 3, 4].map(i => bottom + step * i) : undefined;
    domain = values.length ? [bottom, bottom + step * 4] : [0, 50];
  }
  return { domain, ticks, bandCut: rows.some(r => r.band && (r.band[0] < domain[0] || r.band[1] > domain[1])) };
}

/** จำนวนภาพในรายการคือภาพที่มีในวันนี้ ถ้าไม่เท่าตอนที่คิดค่าต้องบอก ไม่งั้นจะเข้าใจว่าค่ามาจากภาพชุดนี้พอดี
 *  used = จำนวนที่จดไว้ตอนคิดค่า (อุณหภูมิทั้งปีไม่ได้จดไว้) */
export function imageCountNote({ used, listed, unfinished }) {
  if (used == null) {
    return unfinished
      ? 'ค่านี้คิดไว้ตอนที่ภาพยังไม่ครบ จำนวนภาพที่เห็นตอนนี้อาจมากกว่าที่ใช้คิดค่า'
      : 'รายการนี้คือภาพที่มีในวันนี้ อาจไม่เท่ากับตอนที่คิดค่า';
  }
  if (used === listed) return null;
  return `ตอนคิดค่านี้ใช้ ${used.toLocaleString('th-TH')} ภาพ แต่วันนี้มี ${listed.toLocaleString('th-TH')} ภาพ รายการนี้จึงไม่ตรงกับที่ใช้คิดค่าทั้งหมด`;
}
