import { render, screen } from '@testing-library/react';
import DrawResultCard from './DrawResultCard';

// D6: ปุ่มและหัวข้อผลแนะนำจุดปลูกในการ์ดพื้นที่ที่วาดต้องไม่มีคำว่า AI
vi.mock('../tabs/recommend/ImpactSection', () => ({ default: () => null }));
vi.mock('../tabs/recommend/SpeciesSection', () => ({ default: () => null }));
vi.mock('../tabs/stats/DataQualityNote', () => ({ default: () => null }));

const result = { year: 2025, ndvi_mean: 0.3 };
const handlers = { onRecommend: vi.fn(), onToggleRecommendVisible: vi.fn(), onStartDraw: vi.fn(), onClose: vi.fn() };

test('ปุ่มแนะนำจุดปลูกไม่มีคำว่า AI', () => {
  const { container } = render(<DrawResultCard result={result} recommendResult={null} {...handlers} />);
  expect(screen.getByRole('button', { name: '🌱 แนะนำจุดปลูก' })).toBeInTheDocument();
  expect(container.textContent).not.toMatch(/\bAI\b/);
});

test('หัวข้อผลแนะนำจุดปลูกไม่มีคำว่า AI', () => {
  const { container } = render(
    <DrawResultCard result={result} recommendResult={{ top_locations: [] }} recommendVisible {...handlers} />);
  expect(screen.getByText('แนะนำจุดปลูก')).toBeInTheDocument();
  expect(container.textContent).not.toMatch(/\bAI\b/);
});
