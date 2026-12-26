import { buildRecommendReport } from './recommend';
import { renderSegmentsToPdf } from './layout';

// The section labels become the per-page PDF header, drawn by jsPDF's default
// font, which can only encode Latin-1 — Thai turns into garbage ("Top 8%9").
vi.mock('./layout', () => ({ renderSegmentsToPdf: vi.fn() }));

const baseData = {
  selectedProvince: 'กรุงเทพมหานคร',
  selectedProvinceEN: 'Bangkok Metropolis',
  selectedDistrict: '',
  recommendData: {
    weights: { ndvi: 0.4, lst: 0.3, population: 0.3 },
    top_locations: [
      { lat: 13.75, lng: 100.5, score: 0.8 },
      { lat: 13.76, lng: 100.51, score: 0.6 },
    ],
  },
};

describe('buildRecommendReport — PDF page header labels', () => {
  beforeEach(() => renderSegmentsToPdf.mockClear());

  test('the top-locations page header reads "Top Locations"', async () => {
    await buildRecommendReport(baseData);
    const sections = renderSegmentsToPdf.mock.calls[0][0];
    const top = sections.find((s) => s.html.includes('จุดที่ควรปลูกต้นไม้'));
    expect(top.label).toBe('Top Locations');
  });

  test('every section label is printable ASCII (safe for the jsPDF header font)', async () => {
    await buildRecommendReport(baseData);
    const sections = renderSegmentsToPdf.mock.calls[0][0];
    for (const s of sections) expect(s.label).toMatch(/^[\x20-\x7E]+$/);
  });
});

// D6: ฟีเจอร์แนะนำจุดปลูกเป็นสูตรถ่วงน้ำหนัก ไม่ใช่ AI — ชื่อเอกสารและหัวปกต้องไม่มีคำว่า AI
describe('buildRecommendReport — ไม่มีคำว่า AI', () => {
  beforeEach(() => renderSegmentsToPdf.mockClear());

  test('ชื่อเอกสารและหัวปกเป็น Planting recommendation', async () => {
    await buildRecommendReport(baseData);
    const [sections, , meta] = renderSegmentsToPdf.mock.calls[0];
    expect(meta.docTitle).toBe('Planting recommendation — Bangkok Metropolis');
    const cover = sections.find((s) => s.label === 'Cover');
    expect(cover.html).toContain('PLANTING RECOMMENDATION');
    for (const s of sections) expect(s.html).not.toMatch(/\bAI\b/);
  });
});

describe('buildRecommendReport — แหล่งข้อมูลการใช้ที่ดินรายจุด', () => {
  beforeEach(() => renderSegmentsToPdf.mockClear());
  const spots = async (recommendData) => {
    await buildRecommendReport({ ...baseData, recommendData: { weights: baseData.recommendData.weights, ...recommendData } });
    return renderSegmentsToPdf.mock.calls[0][0].find((s) => s.label === 'Top Locations').html;
  };
  const ldd = { lat: 13.75, lng: 100.5, score: 0.8, landuse: { code: 'U', name_th: 'ชุมชน' },
    ldd: { code: 'M101', name_th: 'ทุ่งหญ้าธรรมชาติ', edition_year: 2566 } };
  const satellite = { ...ldd, ldd: { code: null, name_th: null, edition_year: 2566 } };

  test('ทุกจุดมีข้อมูลของกรมพัฒนาที่ดิน จึงไม่มีเครื่องหมาย *', async () => {
    const html = await spots({ top_locations: [ldd], ldd_filter: { edition_year: 2566 } });
    expect(html).toContain('ทุ่งหญ้าธรรมชาติ'); expect(html).toContain('มาจากแผนที่ของกรมพัฒนาที่ดิน ปี 2566'); expect(html).not.toContain('*');
  });

  test('จุดที่ใช้ประเภทจากดาวเทียมมีเครื่องหมาย * และประโยคใต้ตารางบอกที่มา', async () => {
    const html = await spots({ top_locations: [ldd, satellite], ldd_filter: { edition_year: 2566 } });
    expect(html).toContain('ชุมชน *'); expect(html).not.toContain('ทุ่งหญ้าธรรมชาติ *');
    expect(html).toContain('จุดที่มีเครื่องหมาย * ไม่มีข้อมูลของกรม จึงดูจากภาพดาวเทียมแทน');
  });

  test('จังหวัดที่ไม่มีข้อมูลของกรมพัฒนาที่ดิน แสดงเหมือนเดิม', async () => {
    const html = await spots({ top_locations: [{ ...ldd, ldd: undefined }] });
    expect(html).toContain('ชุมชน'); expect(html).not.toContain('*'); expect(html).not.toContain('กรมพัฒนาที่ดิน');
  });
});
