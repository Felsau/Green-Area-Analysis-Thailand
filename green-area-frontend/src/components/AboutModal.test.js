import { render, screen } from '@testing-library/react';
import AboutModal from './AboutModal';

// D6: สูตรในหน้าเกี่ยวกับระบบต้องตรงกับ compute_priority ใน backend
// (routers/recommend/scoring.py) และไม่เรียกว่า AI
test('สูตรแนะนำจุดปลูกตรงกับ backend และไม่มีคำว่า AI', () => {
  const { container } = render(<AboutModal open onClose={vi.fn()} />);
  const li = screen.getByText(/^แนะนำจุดปลูก: Priority =/);
  expect(li.textContent).toBe(
    'แนะนำจุดปลูก: Priority = 0.70·(0.35·NDVI deficit + 0.25·LST heat'
    + ' + 0.25·population need + 0.15·green-space access need)'
    + ' + 0.15·peri-urban cooling + 0.15·planting feasibility'
    + ' (น้ำหนัก 4 ตัวในวงเล็บเป็นค่าเริ่มต้น ปรับได้ และถูกปรับให้รวมเป็น 1)');
  expect(container.textContent).not.toMatch(/\bAI\b/);
});

test('คำอธิบายง่าย ๆ อยู่บน และไม่มีศัพท์เทคนิค ส่วนสูตรกับที่มาของข้อมูลยังอยู่ครบด้านล่าง', () => {
  const { container } = render(<AboutModal open onClose={vi.fn()} />);
  const terms = container.querySelector('.about-terms');
  const formula = screen.getByText(/^แนะนำจุดปลูก: Priority =/);
  expect(terms.compareDocumentPosition(formula) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  expect(terms.textContent).not.toMatch(/subset|priority|regression|slope|pixel|พิกเซล|dataset|composite/i);
  for (const source of ['COPERNICUS/S2_SR_HARMONIZED', 'LC08 / LC09 C02/T1_L2', 'GOOGLE/DYNAMICWORLD/V1', 'WorldPop/GP/100m/pop',
    'USGS/SRTMGL1_003', 'GOOGLE/CLOUD_SCORE_PLUS/V1/S2_HARMONIZED', 'GBIF', 'Google Earth Engine', 'Esri, Maxar, Earthstar Geographics', 'OpenStreetMap', 'IPCC 2019', 'Konijnendijk 2023']) {
    expect(container.textContent).toContain(source);
  }
});
