import { AVAILABLE_YEARS } from '../../../constants';
import { yearlyLineChart } from '../charts';
import { access300Sections } from './access300';
import { comparisonSections } from './comparison';
import { closingSections } from './conclusions';
import { districtSummarySections } from './districtSummary';
import { ndviSections } from './ndvi';
import { timeseriesSections } from './timeseries';
import { validationCallout, validationMethodNote } from './validation';

// คนอ่านรายงานคือผู้ใช้ ไม่ใช่ผู้พัฒนา (เจ้าของสั่ง 25 ธ.ค. 2569) และข้อความเรื่องข้อมูล
// ต้องตรงกับที่ระบบทำจริง
const ndviStats = {
  year: 2025, ndvi_mean: 0.4, ndvi_min: -0.2, ndvi_max: 0.8, green_area_pct: 60, green_area_km2: 900,
  total_area_km2: 1500, green_area_m2_per_person: 94.7, population: 10723900, population_year: 2023,
};
const context = (n) => ({
  provinces_in_cache: n, national: { ndvi_mean_avg: 0.5, green_area_pct_avg: 70, green_area_m2_per_person_avg: 900 },
  target: { urban_rank: 3, urban_total_ranked: n },
  ranked_top: Array.from({ length: Math.min(n, 10) }, (_, i) => ({ rank: i + 1, province: `p${i}`, m2_per_person_urban: 20 + i })),
});
const base = {
  ndviStats, ndviMonthly: [], lstStats: { lst_mean: 33 }, urbanResp: null, year: 2025,
  selectedProvince: 'กรุงเทพมหานคร', selectedProvinceEN: 'Bangkok Metropolis', selectedDistrict: null,
};
const html = (sections) => sections.map(s => s.html).join('\n');
const report = (n) => {
  const ctx = {
    ...base, contextResp: context(n),
    districtSummary: { districts_in_cache: 1, districts_total: 50, data: [{ district: 'Dusit', ndvi_mean: 0.3 }] },
    timeseriesResp: { start_year: 2021, end_year: 2025, years_with_data: 1, years_in_range: 5,
      data: [{ year: 2025, ndvi_mean: 0.4 }], summary: {} },
  };
  return [
    html(ndviSections(ctx)), html(comparisonSections(ctx)), html(districtSummarySections(ctx)),
    html(timeseriesSections(ctx)), html(closingSections(ctx)),
    html(access300Sections({ ...ctx, access300Resp: { population_total: 1000, population_within: 800, pct_within: 80, distance_m: 300, worldpop_year: 2020 } })),
    yearlyLineChart({ title: 'x', data: [], valueKey: 'v' }),
    validationMethodNote({ available: true, worldcover_epoch_year: 2021 }),
    validationCallout({ available: true, within_target: false, target_pp: 10, error_pp: 20, ndvi_green_pct: 60, worldcover_green_pct: 40 }),
  ].join('\n');
};

test('รายงานไม่มีคำของฝั่งผู้พัฒนา', () => {
  expect(report(40)).not.toMatch(/\bcached?\b|trigger|compute|\bUI\b|Supabase|seed table|REQUIREMENTS|N?FR-\d|green_area_pct/i);
});

// ตัวเลขในตาราง province_population ไม่ตรงกับทะเบียนราษฎรปีใดเลย (งานตรวจ C24, 2 ธ.ค. 2569)
test('ไม่อ้างว่าประชากรรายจังหวัดมาจากทะเบียนราษฎรหรือ WorldPop และบอกปีของข้อมูล', () => {
  const out = report(77);
  expect(out).not.toMatch(/ทะเบียนราษฎร|จาก WorldPop/);
  expect(out).toContain('ตารางประชากรรายจังหวัดของระบบ (ข้อมูลปี พ.ศ. 2566)');
  expect(out).toContain('ข้อมูลปี 2023 (พ.ศ. 2566)');  // ปีเดียวกันสองแห่งในรายงาน ต้องเทียบกันออก
});

// ผลตรวจทั้งประเทศทำกับภาพปี 2021 ปีเดียว รายงานของปีอื่นต้องไม่ทำให้เข้าใจว่าเป็นผลของปีนั้น
test('ผลตรวจทั้ง 77 จังหวัดบอกปีที่ตรวจ และใช้ตัวเลขที่วัดด้วยสูตรปัจจุบัน', () => {
  const out = validationMethodNote({ available: true, worldcover_epoch_year: 2021 });
  expect(out).toMatch(/77 จังหวัดทำกับภาพปี 2021/);
  expect(out).toContain('5.41 จุด% (MAE)');
  expect(out).not.toMatch(/5\.53|1\.33/);
});

// context.py เรียงจากน้อยไปมาก
test('ตารางอันดับบอกว่าเป็นจังหวัดที่น้อยที่สุด ไม่ใช่อันดับสูงสุด', () => {
  expect(report(77).match(/10 จังหวัดที่น้อยที่สุด/g)).toHaveLength(2);
  expect(report(77)).not.toContain('อันดับสูงสุด 10');
  expect(report(3).match(/ 3 จังหวัดที่น้อยที่สุด/g)).toHaveLength(2);  // ปีที่มีข้อมูลไม่ถึงสิบจังหวัด
});

// ปีที่เก่ากว่า AVAILABLE_YEARS ผู้ใช้เปิดเองไม่ได้ บอกให้ไปเปิดก็ทำตามไม่ได้
test('แนะนำให้เปิดดูเฉพาะปีที่หน้าเว็บมีให้เลือก', () => {
  const first = AVAILABLE_YEARS[0];
  const out = html(timeseriesSections({ ...base, timeseriesResp: {
    start_year: first - 2, end_year: first + 1, years_with_data: 1, years_in_range: 4,
    data: [{ year: first + 1, ndvi_mean: 0.4 }], summary: {},
  } }));
  expect(out).toContain(`ปี ${first} ยังไม่มีข้อมูลในระบบ`);
  expect(out).not.toContain(String(first - 1));
});

// routers/ndvi/compute.py ตัดพิกเซลที่ NDVI < 0
test('เกณฑ์ตัดพิกเซลน้ำตรงกับที่คำนวณจริง', () => {
  expect(report(77)).toContain('พิกเซลน้ำ (NDVI < 0)');
  expect(report(77)).not.toContain('−0.1)');
});

test('เตือนว่าข้อมูลยังไม่ครบประเทศเฉพาะตอนที่ไม่ครบจริง', () => {
  expect(report(40)).toContain('ไม่ใช่ค่าเฉลี่ยจริงทั้งประเทศ 77 จังหวัด');
  expect(report(40)).toContain('อันดับนี้อาจเปลี่ยนเมื่อมีข้อมูลครบ 77 จังหวัด');
  expect(report(77)).toContain('คำนวณจากข้อมูลครบทั้ง 77 จังหวัด');
  expect(report(77)).not.toMatch(/ไม่ใช่ค่าเฉลี่ยจริง|เปลี่ยนเมื่อมีข้อมูลครบ|เปลี่ยนได้เมื่อมีข้อมูลครบ/);
});
