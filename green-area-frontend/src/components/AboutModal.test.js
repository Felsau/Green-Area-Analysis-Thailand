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
