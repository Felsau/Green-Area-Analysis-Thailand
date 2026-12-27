import { LATEST_FULL_YEAR } from '../constants';
import {
  describeTrend, forecastRange, formatImageTime, imageCountNote, trendArea, trendAxis, trendChartRows, trendInText,
} from './trendResult';

const lst = (values) => Object.entries(values).map(([year, lst_mean]) => ({ year: Number(year), lst_mean }));
const FIVE = lst({ 2018: 33, 2019: 33.2, 2020: 33.5, 2021: 34, 2022: 34.4 });
const say = (over) => describeTrend({ trendData: FIVE, trendMetric: 'lst_mean', ...over });
const tested = (test, over = {}) => ({ results: { lst_mean: test }, missing: {}, excluded: [], ...over });

test('ผลทดสอบเป็นประโยคเดียว ตัวเลขอยู่ในวงเล็บ', () => {
  expect(say({ trendTest: tested({ trend: 'increasing', p_value: 0.0274, n: 5 }) }).verdict)
    .toBe('อุณหภูมิผิวพื้นมีแนวโน้มเพิ่มขึ้นชัดเจนทางสถิติ (Mann-Kendall p = 0.027 จาก 5 ปี)');
  expect(say({ trendTest: tested({ trend: 'decreasing', p_value: 0, n: 9 }) }).verdict)
    .toBe('อุณหภูมิผิวพื้นมีแนวโน้มลดลงชัดเจนทางสถิติ (Mann-Kendall p < 0.001 จาก 9 ปี)');
  const unsure = say({ trendTest: tested({ trend: 'no trend', p_value: 0.4624, n: 5 }) });
  expect(unsure.verdict).toBe('อุณหภูมิผิวพื้นยังสรุปไม่ได้ว่าเพิ่มหรือลด (Mann-Kendall p = 0.462 จาก 5 ปี)');
  expect(unsure.advice).toBeNull();
  expect(unsure.change).toBe('ค่าปี 2022 สูงกว่าปี 2018 อยู่ 1.4 °C');
});

test('ชื่ออังกฤษเว้นวรรคจากคำไทย ชื่อไทยเขียนติดกัน', () => {
  const ndvi = describeTrend({ trendData: [2020, 2021, 2022].map(year => ({ year, ndvi_mean: 0.4 })), trendMetric: 'ndvi_mean',
    trendTest: { results: { ndvi_mean: { trend: 'no trend', p_value: 0.5, n: 6 } }, missing: {}, excluded: [] } });
  expect(ndvi.verdict).toBe('NDVI ยังสรุปไม่ได้ว่าเพิ่มหรือลด (Mann-Kendall p = 0.500 จาก 6 ปี)');
  expect(`เพื่อดู${trendInText('ndvi_mean')}ย้อนหลัง`).toBe('เพื่อดู NDVI ย้อนหลัง');
  expect(`เพื่อดู${trendInText('green_area_pct')}ย้อนหลัง`).toBe('เพื่อดูพื้นที่สีเขียวย้อนหลัง');
});

test('3-4 ปีไม่มีทางได้ผลชัดเจน จึงบอกให้เลือกปีเพิ่ม', () => {
  const s = say({ trendData: FIVE.slice(0, 4), trendTest: tested({ trend: 'no trend', p_value: 0.0894, n: 4 }) });
  expect(s.notes).toEqual(['ข้อมูล 4 ปีน้อยเกินกว่าจะได้ผลที่ชัดเจน']);
  expect(s.advice).toBe('ลองเลือกเพิ่มเป็น 5 ปีขึ้นไป');
});

test('สองปี → คำตอบคือต่างกันเท่าไหร่ เงื่อนไขของการทดสอบเป็นบรรทัดรอง', () => {
  const need = (n) => `ต้องมีข้อมูลอย่างน้อย 3 ปีจึงจะทดสอบแนวโน้มและคาดการณ์ได้ ตอนนี้ใช้ได้ ${n} ปี`;
  const two = say({ trendData: FIVE.slice(0, 2), trendTest: { failed: true } });
  expect(two).toMatchObject({ verdict: 'ค่าปี 2019 สูงกว่าปี 2018 อยู่ 0.2 °C', change: null, notes: [need(2)] });
  expect(say({ trendData: FIVE.slice(0, 1) })).toMatchObject({ verdict: need(1), change: null, notes: [] });
});

test('ผลทดสอบโหลดไม่สำเร็จ → บอกเหตุผลที่ได้มา', () => {
  expect(say({ trendTest: { failed: true } })).toMatchObject({
    verdict: 'โหลดผลทดสอบและค่าคาดการณ์ไม่สำเร็จ', advice: 'ค่าในกราฟยังใช้ได้ กดดูแนวโน้มอีกครั้งเพื่อลองใหม่' });
  expect(say({ trendTest: { failed: true, reason: 'รอประมาณ 1 นาที' } }).advice).toBe('ค่าในกราฟยังใช้ได้ รอประมาณ 1 นาที');
});

test('ส่วนต่างตรงกับเลขที่เห็นในตาราง', () => {
  const rows = [{ year: 2021, green_area_pct: 40.16 }, { year: 2022, green_area_pct: 41.54 }];
  expect(describeTrend({ trendData: rows, trendMetric: 'green_area_pct' }).verdict)
    .toBe('ค่าปี 2022 สูงกว่าปี 2021 อยู่ 1.3 จุดเปอร์เซ็นต์');   // 41.5 - 40.2 ไม่ใช่ 1.38 ที่ปัดเป็น 1.4
});

test('เส้นที่คาดไว้ชน 100% → ไม่แสดงช่วงที่หดเหลือค่าเดียว และบอกว่าเพราะอะไร', () => {
  const points = [{ x: 2023, value: 99.4, lo: 97, hi: 100 }, { x: 2024, value: 100, lo: 100, hi: 100 }];
  const s = describeTrend({
    trendData: [2020, 2021, 2022].map((year, i) => ({ year, green_area_pct: 96 + i })), trendMetric: 'green_area_pct',
    trendForecast: { green_area_pct: { r2: 1, points } }, trendTest: { results: { green_area_pct: { trend: 'no trend', p_value: 0.3, n: 3 } } },
  });
  expect(s.forecastNotes).toEqual([
    'เส้นแนวโน้มไปถึงค่าสูงสุดที่เป็นไปได้ (100.0%) ตั้งแต่ปี 2024 จึงบอกช่วงของค่าไม่ได้',
    'ผลทดสอบยังไม่ชัดเจน ค่าที่คาดไว้จึงเป็นเพียงแนวทาง']);
  expect(points.map(p => forecastRange('green_area_pct', p))).toEqual(['97.0% ถึง 100.0%', null]);
});

test('จำนวนภาพวันนี้ไม่เท่าตอนที่คิดค่า → บอกทั้งสองจำนวน', () => {
  expect(imageCountNote({ used: 81, listed: 81 })).toBeNull();
  expect(imageCountNote({ used: 1081, listed: 1090 })).toContain('ใช้ 1,081 ภาพ แต่วันนี้มี 1,090 ภาพ');
  expect(imageCountNote({ used: null, listed: 5, unfinished: true })).toContain('ภาพยังไม่ครบ');
  expect(imageCountNote({ used: undefined, listed: 5 })).toBe('รายการนี้คือภาพที่มีในวันนี้ อาจไม่เท่ากับตอนที่คิดค่า');
});

test('โหมดเดือน: ขาดปีไหนบอกปีนั้น และค่าที่คิดตอนเดือนยังไม่จบไม่ถูกนับ', () => {
  const s = say({ trendMonth: 9, trendTest: tested(null, { missing: { lst_mean: [2017, 2022] } }) });
  expect(s.verdict).toBe('ไม่มีค่าเดือนกันยายนที่ใช้ได้ของปี 2017, 2022 จึงไม่ทดสอบแนวโน้มและไม่คาดการณ์');
  expect(s.unfinished).toEqual([2022]);   // มีค่าในกราฟ แต่ระบบไม่นับ
  expect(s.notes[0]).toContain('ปี 2022 คิดไว้ตอนที่ภาพเดือนกันยายนยังไม่ครบ');
  expect(s.change).toContain('ค่าปี 2021');
});

test('ปีที่ยังไม่จบแสดงได้ แต่ไม่ใช้ทดสอบและไม่ใช้เทียบ', () => {
  const now = LATEST_FULL_YEAR + 1;
  const s = say({ trendData: [...FIVE, { year: now, lst_mean: 40 }],
    trendTest: tested({ trend: 'increasing', p_value: 0.0274, n: 5 }, { excluded: [now] }) });
  expect(s.notes).toEqual([`ปี ${now} ยังไม่จบ จึงไม่ใช้ทดสอบและคาดการณ์`]);
  expect(s.change).toContain('ค่าปี 2022');
});

test('กราฟ: เส้นประต่อจากปีสุดท้ายที่ใช้ได้ และปีที่ยังไม่จบมีแถวเดียว', () => {
  const now = LATEST_FULL_YEAR + 1;
  const trendData = [...lst({ [now - 3]: 33, [now - 2]: 34, [now - 1]: 35 }), { year: now, lst_mean: 30 }];
  const trendForecast = { lst_mean: { r2: 1, points: [{ x: now, value: 36, lo: 20, hi: 52 }, { x: now + 1, value: 37, lo: 18, hi: 56 }] } };
  const summary = describeTrend({ trendData, trendMetric: 'lst_mean', trendForecast,
    trendTest: tested({ trend: 'no trend', p_value: 0.3, n: 3 }, { excluded: [now] }) });
  const rows = trendChartRows({ trendData, trendMetric: 'lst_mean', summary });
  expect(rows.map(r => r.year)).toEqual([now - 3, now - 2, now - 1, now, now + 1]);
  expect(rows[2].forecast).toBe(35);
  expect(rows[2].predicted).toBeUndefined();
  // ค่าที่ภาพยังไม่ครบไม่ใช่ value จึงไม่มีเส้นทึบลากไปหา
  expect(rows[3]).toEqual({ year: now, partial: 30, forecast: 36, band: [20, 52], predicted: true });
  // แถบ 95% กว้างกว่าค่าจริงมาก แกนต้องไม่ยืดตามจนเส้นแบน แต่ต้องบอกว่าแถบล้น
  expect(trendAxis(rows, 'lst_mean')).toEqual({ domain: [26, 42], ticks: [26, 30, 34, 38, 42], bandCut: true });
  expect(trendAxis([{ year: 2026, forecast: 0.2, band: [-0.3, 0.7] }], 'ndvi_mean')).toEqual({ domain: [0, 1], bandCut: true });
  // ช่วงแคบก็ต้องห่างเท่ากันทุกช่อง และค่าทุกค่าอยู่ในกรอบ
  expect(trendAxis([{ value: 34.8 }, { value: 36.3 }], 'lst_mean')).toMatchObject({ domain: [33, 41], ticks: [33, 35, 37, 39, 41] });
  expect(trendAxis([{ year: 2026, forecast: 0.2, band: [0.1, 0.7] }], 'ndvi_mean').bandCut).toBe(false);
});

test('ชื่อพื้นที่ และเวลาถ่ายภาพเป็นเวลาไทย พ.ศ.', () => {
  expect(trendArea({ selectedProvince: 'ตาก' })).toBe('ตาก');
  expect(trendArea({ selectedProvince: 'ตาก', selectedDistrict: 'แม่สอด' })).toBe('อำเภอแม่สอด จังหวัดตาก');
  expect(trendArea({ selectedProvince: 'กรุงเทพมหานคร', selectedDistrict: 'เขตบางรัก' })).toBe('เขตบางรัก กรุงเทพมหานคร');
  // 20:05 UTC วันสิ้นปี = ตีสามของปีใหม่ในไทย
  expect(formatImageTime('2023-12-31T20:05:00+00:00')).toBe('1 ม.ค. พ.ศ. 2567 เวลา 03:05 น.');
  expect(formatImageTime(null)).toBe('—');
});
