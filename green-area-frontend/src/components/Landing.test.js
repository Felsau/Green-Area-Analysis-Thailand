import { render, screen, waitFor } from '@testing-library/react';
import Landing from './Landing';
import { fetchWithRetry } from '../utils/fetchRetry';

// D6: การ์ดฟีเจอร์แนะนำจุดปลูกบนหน้าแรกต้องไม่มีคำว่า AI ทั้งชื่อไทยและอังกฤษ
// (ranking ไม่เกี่ยว → ให้ fetch ตอบไม่ ok หน้าแรกซ่อนดัชนีจังหวัดไปเอง)
vi.mock('../utils/fetchRetry', () => ({ fetchWithRetry: vi.fn() }));

beforeEach(() => fetchWithRetry.mockResolvedValue({ ok: false }));

test('การ์ดฟีเจอร์แนะนำจุดปลูกไม่มีคำว่า AI', () => {
  const { container } = render(<Landing onEnter={vi.fn()} theme="light" onToggleTheme={vi.fn()} />);
  expect(screen.getByText('แนะนำจุดปลูก')).toBeInTheDocument();
  expect(screen.getByText('Planting recommendation')).toBeInTheDocument();
  expect(container.textContent).not.toMatch(/\bAI\b/);
});

// D10: เมื่อไม่มีข้อมูลอันดับ ป้ายค่า NDVI เฉลี่ยต้องแสดง "-" ไม่ใช่ค่าที่แต่งขึ้น (เดิม 0.41)
test('ป้าย NDVI เฉลี่ยแสดง "-" เมื่อไม่มีข้อมูลอันดับ', async () => {
  render(<Landing onEnter={vi.fn()} theme="light" onToggleTheme={vi.fn()} />);
  await waitFor(() => expect(fetchWithRetry).toHaveBeenCalled());
  const badge = screen.getByLabelText('ค่า NDVI เฉลี่ยทั่วประเทศ');
  expect(badge.querySelector('b').textContent).toBe('-');
  expect(badge.textContent).not.toContain('0.41');
});
