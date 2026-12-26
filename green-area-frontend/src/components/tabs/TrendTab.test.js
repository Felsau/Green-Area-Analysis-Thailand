import { render, screen, fireEvent } from '@testing-library/react';
import TrendTab from './TrendTab';
import { exportTrendCsv } from '../../utils/exportUtils';

vi.mock('../../utils/exportUtils', () => ({ exportTrendCsv: vi.fn() }));

const handlers = { onFetchTrend: () => {}, setTrendYears: () => {}, setTrendMetric: () => {} };
const renderTrend = (trendLoading) => render(<TrendTab data={{
  selectedProvinceEN: 'Bangkok Metropolis',
  trendYears: [2020, 2021, 2022],
  trendData: [{ year: 2020, ndvi_mean: 0.3, green_area_pct: 20 }],
  trendLoading,
  trendProgress: 'กำลังโหลดปี 2021 (2/3)...',
  trendMetric: 'ndvi_mean',
}} handlers={handlers} />);

beforeEach(() => vi.clearAllMocks());

// B2: trendData เติมทีละปีระหว่างโหลด — ส่งออกตอนนี้ได้แนวโน้มไม่ครบปี
test('while the trend is loading, export is disabled and CSV exports nothing', () => {
  renderTrend(true);
  const csv = screen.getByRole('button', { name: 'CSV' });
  expect(csv).toBeDisabled();
  fireEvent.click(csv);
  expect(exportTrendCsv).not.toHaveBeenCalled();
});

test('after the trend has loaded, CSV export works', () => {
  renderTrend(false);
  const csv = screen.getByRole('button', { name: 'CSV' });
  expect(csv).toBeEnabled();
  fireEvent.click(csv);
  expect(exportTrendCsv).toHaveBeenCalledTimes(1);
});

test('ปีที่โหลดไม่สำเร็จค้างข้อความไว้ใต้ปุ่ม แต่ไม่ขึ้นระหว่างโหลดรอบใหม่', () => {
  const data = { selectedProvinceEN: 'Tak', trendYears: [2020], trendData: [], trendMetric: 'ndvi_mean', trendError: 'โหลดข้อมูลแนวโน้มปี 2020 ไม่สำเร็จ' };
  const onFetchTrend = vi.fn();
  const { rerender } = render(<TrendTab data={{ ...data, trendLoading: false }} handlers={{ ...handlers, onFetchTrend }} />);
  expect(screen.getByText(data.trendError)).toBeInTheDocument();
  // เลือกปีไว้แล้วแต่โหลดไม่ได้ บอกให้ "เลือกปี" อีกจะเข้าใจว่าตัวเองทำผิด
  expect(screen.queryByText(/เลือกปีอย่างน้อยสองปี/)).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole('button', { name: 'ลองอีกครั้ง' }));
  expect(onFetchTrend).toHaveBeenCalledWith('Tak', [2020]);
  // ไม่ได้เลือกปีไว้ก็ไม่มีอะไรให้โหลด กดได้แต่เงียบจะเหมือนปุ่มเสีย
  rerender(<TrendTab data={{ ...data, trendYears: [], trendLoading: false }} handlers={handlers} />);
  expect(screen.getByRole('button', { name: 'ลองอีกครั้ง' })).toBeDisabled();
  rerender(<TrendTab data={{ ...data, trendLoading: true }} handlers={handlers} />);
  expect(screen.queryByText(data.trendError)).not.toBeInTheDocument();
});
