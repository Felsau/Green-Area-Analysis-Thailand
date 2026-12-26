import { render, screen, waitFor } from '@testing-library/react';
import Landing from './Landing';
import { fetchWithRetry } from '../utils/fetchRetry';
import { PROVINCE_TH } from '../constants';

// D6: การ์ดฟีเจอร์แนะนำจุดปลูกบนหน้าแรกต้องไม่มีคำว่า AI ทั้งชื่อไทยและอังกฤษ
// (ranking ไม่เกี่ยว → ให้ fetch ตอบไม่ ok หน้าแรกซ่อนดัชนีจังหวัดไปเอง)
vi.mock('../utils/fetchRetry', () => ({ fetchWithRetry: vi.fn() }));

// ต้องมีปีกกา ถ้าคืน mock ออกไป vitest จะเรียกมันเป็นตัวเก็บกวาดหลังทุกเทสต์
beforeEach(() => { fetchWithRetry.mockResolvedValue({ ok: false }); });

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
  // คำขอจบแล้ว ข้อความใต้ภาพต้องไม่ค้างที่ "กำลังโหลดข้อมูล"
  expect(await screen.findByText('โหลดข้อมูลไม่สำเร็จ')).toBeInTheDocument();
});

// 26 ธ.ค. 2569: เครื่องหลับอยู่ หน้าแรกบอกว่ายังไม่มีข้อมูล ทั้งที่ข้อมูลมีครบ
test('เชื่อมต่อไม่ได้ → บอกว่าโหลดไม่สำเร็จ ไม่ใช่ไม่มีข้อมูล', async () => {
  vi.spyOn(console, 'error').mockImplementation(() => {});
  fetchWithRetry.mockRejectedValue(new Error('Failed to fetch'));
  render(<Landing onEnter={vi.fn()} theme="light" onToggleTheme={vi.fn()} />);
  expect(await screen.findByText('โหลดข้อมูลไม่สำเร็จ')).toBeInTheDocument();
  expect(screen.queryByText('ยังไม่มีข้อมูลอันดับ')).toBeNull();
  console.error.mockRestore();
});

const rows = (names) => names.map((province, i) => ({
  province, m2_per_person_urban: 30 + i, ndvi_mean_urban: 0.3,
}));
const renderWithRanking = (data) => {
  fetchWithRetry.mockResolvedValue({ ok: true, json: async () => ({ data }) });
  render(<Landing onEnter={vi.fn()} theme="light" onToggleTheme={vi.fn()} />);
  return screen.getByLabelText('ค่า NDVI เฉลี่ยทั่วประเทศ').querySelector('b');
};

// หลังขึ้นปีใหม่ อันดับของปีที่เพิ่งจบมีเฉพาะจังหวัดที่มีคนเปิดแล้ว
test.each([1, 76])('อันดับมีแค่ %i จังหวัด → ไม่อ้างว่าเป็นค่าของทั้งประเทศ', async (n) => {
  const badge = renderWithRanking(rows(Object.keys(PROVINCE_TH).slice(0, n)));
  expect(await screen.findByText('ยังไม่มีข้อมูลอันดับ')).toBeInTheDocument();
  expect(badge.textContent).toBe('-');
  expect(screen.queryByText(/ต่ำสุดของประเทศ/)).toBeNull();
  expect(screen.queryByText(/ดูครบทั้ง/)).toBeNull();
  // ไม่มีส่วนดัชนี ก็ต้องไม่มีลิงก์ที่กดแล้วไม่ไปไหน
  expect(document.querySelectorAll('a[href="#index"]')).toHaveLength(0);
});

test('อันดับครบ 77 จังหวัด → แสดงค่าเฉลี่ยและจังหวัดต่ำสุด', async () => {
  const names = Object.keys(PROVINCE_TH);
  const badge = renderWithRanking(rows(names));
  // จังหวัดต่ำสุดขึ้นสองที่ คือใต้ภาพกับแถวอันดับ 1
  expect(await screen.findByText('30 m²/คน · ต่ำสุดของประเทศ')).toBeInTheDocument();
  expect(screen.getAllByText(PROVINCE_TH[names[0]]).length).toBeGreaterThan(0);
  expect(badge.textContent).toBe('0.30');
  expect(screen.getByText(/ดูครบทั้ง 77 จังหวัด/)).toBeInTheDocument();
  expect(document.querySelectorAll('a[href="#index"]')).toHaveLength(2);
});
