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
