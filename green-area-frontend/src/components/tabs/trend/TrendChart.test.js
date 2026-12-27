import { cloneElement } from 'react';
import { render, screen } from '@testing-library/react';
import TrendChart, { TrendTooltip } from './TrendChart';

// jsdom วัดขนาดไม่ได้ จึงกำหนดขนาดกราฟเอง ส่วนที่เหลือเป็น recharts ของจริง
vi.mock('recharts', async original => ({
  ...(await original()),
  ResponsiveContainer: ({ children }) => cloneElement(children, { width: 320, height: 180 }),
}));

const rows = [
  { year: 2018, value: 33 }, { year: 2021, value: 34 }, { year: 2022, value: 34.4, forecast: 34.4 },
  { year: 2023, forecast: 34.7, band: [20, 50], predicted: true },
];
const x = (year) => Number(screen.getByText(String(year)).closest('text').getAttribute('x'));

test('ระยะบนแกนปีเป็นไปตามจำนวนปีจริง และแกนอุณหภูมิไม่เริ่มที่ศูนย์', () => {
  const { container } = render(<TrendChart rows={rows} metric="lst_mean" />);
  expect((x(2021) - x(2018)) / (x(2022) - x(2021))).toBeCloseTo(3, 1);
  expect(screen.queryByText('0')).not.toBeInTheDocument();
  expect(container.querySelectorAll('path.recharts-line-curve:not([stroke="none"])')).toHaveLength(2);
  expect(container.querySelector('path.recharts-area-area')).toBeInTheDocument();
});

test('จุดของค่าที่คาดไว้เป็นวงเต็ม ไม่แหว่งตามเส้นประ และจุดใกล้ขอบบนไม่ถูกตัด', () => {
  const { container } = render(<TrendChart rows={rows} metric="lst_mean" />);
  const dots = [...container.querySelectorAll('circle.recharts-line-dot')];
  expect(dots.length).toBeGreaterThan(3);
  dots.forEach(d => expect(d).toHaveAttribute('stroke-dasharray', 'none'));
  const layers = [...container.querySelectorAll('.recharts-line-dots')].map(l => l.getAttribute('clip-path'));
  expect(layers.length).toBeGreaterThan(0);
  // clip ของจุดเผื่อขอบไว้ให้เห็นเต็มวง (dots-) ไม่ใช่กรอบกราฟพอดี
  layers.forEach(c => expect(c).toMatch(/clipPath-dots-/));
});

test('แตะปีที่คาดการณ์เห็นค่าและช่วงพร้อมหน่วย ส่วนปีจริงไม่ขึ้นคำว่าคาดการณ์', () => {
  const { container, rerender } = render(<TrendTooltip active payload={[{ payload: rows[3] }]} metric="lst_mean" />);
  expect(container).toHaveTextContent('คาดการณ์ 34.7 °C');
  expect(container).toHaveTextContent('20.0 °C ถึง 50.0 °C');
  rerender(<TrendTooltip active payload={[{ payload: rows[2] }]} metric="lst_mean" />);
  expect(container).toHaveTextContent('อุณหภูมิผิวพื้น 34.4 °C');
  expect(container).not.toHaveTextContent('คาดการณ์');
});

test('ปีที่ภาพยังไม่ครบเป็นจุดเดี่ยว ไม่มีเส้นทึบลากไปหา และบอกไว้เมื่อแตะ', () => {
  const partial = { year: 2023, partial: 36 };
  const { container, rerender } = render(<TrendChart rows={[...rows.slice(0, 3), partial]} metric="lst_mean" />);
  const solid = container.querySelector('path.recharts-line-curve').getAttribute('d');
  expect(solid.match(/-?[\d.]+,-?[\d.]+$/)[0].split(',').map(Number)[0]).toBeCloseTo(x(2022), 0);   // จบที่ปี 2022
  expect(container.querySelectorAll('circle.recharts-line-dot[stroke="#6b736d"]').length).toBeGreaterThan(0);
  rerender(<TrendTooltip active payload={[{ payload: partial }]} metric="lst_mean" />);
  expect(container).toHaveTextContent('36.0 °C (ภาพยังไม่ครบ)');
});
