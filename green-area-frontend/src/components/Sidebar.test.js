import { render, screen } from '@testing-library/react';
import Sidebar from './Sidebar';

// D6: ฟีเจอร์แนะนำจุดปลูกเป็นสูตรถ่วงน้ำหนัก ไม่ใช่ AI — ชื่อแท็บต้องไม่มีคำว่า AI
// (แท็บลูกไม่เกี่ยวกับการทดสอบนี้ → mock ให้ว่าง)
vi.mock('./tabs/OverviewPanel', () => ({ default: () => null }));
vi.mock('./tabs/StatsTab', () => ({ default: () => null }));
vi.mock('./tabs/TrendTab', () => ({ default: () => null }));
vi.mock('./tabs/CompareTab', () => ({ default: () => null }));
vi.mock('./tabs/RecommendTab', () => ({ default: () => null }));
vi.mock('./tabs/CoolingTab', () => ({ default: () => null }));
vi.mock('./ProvinceSearch', () => ({ default: () => null }));

test('แท็บแนะนำจุดปลูกไม่มีคำว่า AI', () => {
  render(
    <Sidebar
      data={{ selectedProvince: 'กรุงเทพมหานคร', sidebarTab: 'stats', provinceList: [], selectedYear: 2025 }}
      handlers={{ onReset: vi.fn(), setSidebarTab: vi.fn(), onSelectProvince: vi.fn(), setSelectedYear: vi.fn() }}
    />,
  );
  const tab = screen.getByRole('tab', { name: 'แนะนำจุดปลูก' });
  expect(tab).toHaveAttribute('id', 'tab-recommend');
  expect(screen.getByRole('tablist').textContent).not.toMatch(/\bAI\b/);
});

// "ยังไม่มีข้อมูล" กับ "โหลดไม่สำเร็จ" ทำให้ผู้ใช้ทำคนละอย่าง จึงต้องแยกกัน
test.each([
  [{ ndviLoading: true }, 'กำลังโหลดข้อมูล', 'loading'],
  [{ loadError: 'x' }, 'โหลดข้อมูลไม่สำเร็จ', 'error'],
  [{ districtLoadError: 'x', ndviStats: {} }, 'โหลดข้อมูลไม่ครบ', 'error'],
  [{ loadError: 'x', lstStats: {} }, 'โหลดข้อมูลไม่ครบ', 'error'],
  [{ ndviStats: {} }, 'โหลดข้อมูลแล้ว', 'ready'],
  [{}, 'ยังไม่มีข้อมูล', 'empty'],
])('ป้ายสถานะ %o', (state, label, dot) => {
  render(
    <Sidebar
      data={{ selectedProvince: 'กรุงเทพมหานคร', sidebarTab: 'stats', provinceList: [], selectedYear: 2025, ...state }}
      handlers={{ onReset: vi.fn(), setSidebarTab: vi.fn(), onSelectProvince: vi.fn(), setSelectedYear: vi.fn() }}
    />,
  );
  expect(screen.getByText(label)).toHaveAttribute('data-state', dot);
});

// บนมือถือทั้งแผงเลื่อนเป็นชิ้นเดียว แตะจังหวัดในตารางอันดับแล้วต้องเห็นชื่อจังหวัด ไม่ใช่กลางหน้า
test('เปลี่ยนพื้นที่แล้วแผงกลับไปบนสุด เปลี่ยนแท็บแล้วไปต้นเนื้อหา อย่างอื่นเปลี่ยนไม่ขยับ', () => {
  const handlers = { onReset: vi.fn(), setSidebarTab: vi.fn(), onSelectProvince: vi.fn(), setSelectedYear: vi.fn() };
  const base = { selectedProvince: null, selectedDistrict: null, sidebarTab: 'stats', provinceList: [], selectedYear: 2025 };
  const { container, rerender } = render(<Sidebar data={base} handlers={handlers} />);
  const after = (patch, from = 500) => {
    container.scrollTop = from;
    Object.assign(base, patch);
    rerender(<Sidebar data={{ ...base }} handlers={handlers} />);
    return container.scrollTop;
  };
  expect(after({ selectedProvince: 'น่าน' })).toBe(0);
  expect(after({ selectedDistrict: 'ปัว' })).toBe(0);
  // jsdom ไม่คำนวณตำแหน่งให้ จึงกำหนดเอง: เนื้อหาเริ่มที่ 190 แถบแท็บสูง 40
  Object.defineProperty(container.querySelector('.panel'), 'offsetTop', { value: 190 });
  Object.defineProperty(container.querySelector('.tabs'), 'offsetHeight', { value: 40 });
  expect(after({ sidebarTab: 'trend' })).toBe(150);
  expect(after({ sidebarTab: 'stats' }, 60)).toBe(60);   // ยังไม่เลื่อนเลยหัวแผง ไม่ต้องขยับ
  expect(after({ selectedYear: 2024, ndviLoading: true })).toBe(500);
});
