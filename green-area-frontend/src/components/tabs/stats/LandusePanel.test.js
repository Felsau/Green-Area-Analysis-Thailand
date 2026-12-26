import { expect, test, vi } from 'vitest';
import { fireEvent, render, screen } from '@testing-library/react';
import LandusePanel from './LandusePanel';

const renderPanel = (props) => render(
  <LandusePanel
    scopeLabel="กรุงเทพมหานคร" provinceEN="Bangkok Metropolis" landuseData={null} landuseLoading={false}
    landuseSource="dynamic_world" landuseYear={2025} setLanduseYear={() => {}} setLanduseSource={() => {}}
    onAnalyze={() => {}} {...props}
  />,
);

// ปุ่มใช้ชื่อที่คนทั่วไปรู้จัก ส่วนชื่อชุดข้อมูลอยู่ใน tooltip
test('the source switch is named after what people know, not after the dataset', () => {
  const setLanduseSource = vi.fn();
  renderPanel({ setLanduseSource });
  fireEvent.click(screen.getByRole('button', { name: /การใช้ที่ดิน/ }));
  expect(screen.getByRole('button', { name: 'ภาพดาวเทียม' })).toHaveAttribute('aria-pressed', 'true');
  expect(screen.getByRole('button', { name: 'ภาพดาวเทียม' })).toHaveAttribute('title', expect.stringContaining('Dynamic World'));
  fireEvent.click(screen.getByRole('button', { name: 'กรมพัฒนาที่ดิน' }));
  expect(setLanduseSource).toHaveBeenCalledWith('ldd');
});

test('a province without the official map has no switch', () => {
  renderPanel({ provinceEN: 'Chiang Mai' });
  fireEvent.click(screen.getByRole('button', { name: /การใช้ที่ดิน/ }));
  expect(screen.queryByRole('button', { name: 'กรมพัฒนาที่ดิน' })).toBeNull();
});
