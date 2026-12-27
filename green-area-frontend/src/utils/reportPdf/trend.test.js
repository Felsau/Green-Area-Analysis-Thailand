import { buildTrendReport } from './trend';
import { renderSegmentsToPdf } from './layout';

vi.mock('./layout', () => ({ renderSegmentsToPdf: vi.fn() }));

test('รายงานแนวโน้มมีพื้นที่ ช่วงเวลา หน่วย ผลทดสอบ และค่าที่คาดไว้', async () => {
  await buildTrendReport({
    selectedProvince: 'ตาก', selectedProvinceEN: 'Tak', selectedDistrict: 'แม่สอด', selectedDistrictEN: 'MaeSot',
    trendMetric: 'lst_mean', trendMonth: 9,
    trendData: [33, 33.2, 33.5, 34, 34.4].map((lst_mean, i) => ({ year: 2018 + i, lst_mean })),
    trendTest: { results: { lst_mean: { trend: 'increasing', p_value: 0.0274, n: 5 } }, missing: {}, excluded: [] },
    trendForecast: { lst_mean: { r2: 1, points: [{ x: 2023, value: 34.7, lo: 34.1, hi: 35.3 }] } },
  });
  const [sections, filename, meta] = renderSegmentsToPdf.mock.calls[0];
  const html = sections.map(s => s.html).join('');
  for (const text of ['อำเภอแม่สอด จังหวัดตาก', 'อุณหภูมิผิวพื้น (°C) เฉพาะเดือนกันยายน', 'เพิ่มขึ้นชัดเจนทางสถิติ', '34.4 °C', '34.1 °C ถึง 35.3 °C'])
    expect(html).toContain(text);
  expect(filename).toMatch(/^trend_report_Tak_MaeSot_month9_/);
  expect(meta.docTitle).toBe('Trend Report — MaeSot, Tak');
  for (const s of sections) expect(s.label).toMatch(/^[\x20-\x7E]+$/);
});

test('ชนค่าสูงสุดหรือผลไม่ชัดเจน → รายงานบอกไว้ ไม่ใช่ช่วง 100.0% ถึง 100.0%', async () => {
  renderSegmentsToPdf.mockClear();
  await buildTrendReport({
    selectedProvince: 'ตาก', selectedProvinceEN: 'Tak', trendMetric: 'green_area_pct', trendMonth: null,
    trendData: [97, 98, 99].map((green_area_pct, i) => ({ year: 2020 + i, ndvi_mean: 0.7, green_area_pct })),
    trendTest: { results: { green_area_pct: { trend: 'no trend', p_value: 0.3, n: 3 } }, missing: {}, excluded: [] },
    trendForecast: { green_area_pct: { r2: 1, points: [{ x: 2023, value: 100, lo: 100, hi: 100 }] } },
  });
  const html = renderSegmentsToPdf.mock.calls[0][0].map(s => s.html).join('');
  expect(html).toContain('เส้นแนวโน้มไปถึงค่าสูงสุดที่เป็นไปได้ (100.0%)');
  expect(html).toContain('ผลทดสอบยังไม่ชัดเจน');
  expect(html).not.toContain('100.0% ถึง 100.0%');
});
