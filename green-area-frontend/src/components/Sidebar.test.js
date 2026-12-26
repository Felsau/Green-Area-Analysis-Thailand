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
