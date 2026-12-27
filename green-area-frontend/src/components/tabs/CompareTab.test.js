import { render, screen, fireEvent } from '@testing-library/react';
import CompareTab from './CompareTab';
import { exportCompareCsv } from '../../utils/exportUtils';

vi.mock('../../utils/exportUtils', () => ({ exportCompareCsv: vi.fn() }));

const onFetchCompare = vi.fn();
const onFillCompare = vi.fn();
const handlers = new Proxy({ onFetchCompare, onFillCompare }, { get: (t, k) => t[k] ?? (() => {}) });
const renderCompare = (compareLoading, more = {}) => render(<CompareTab data={{
  compareList: ['Bangkok Metropolis', 'Chiang Mai'],
  compareYear: 2025,
  compareResultYear: 2025,
  compareMetric: 'ndvi_mean',
  compareData: [
    { province: 'Bangkok Metropolis', ndvi_mean: 0.3 },
    { province: 'Chiang Mai', ndvi_mean: 0.5 },
  ],
  compareMissing: [],
  compareError: null,
  compareFill: null,
  compareFillError: null,
  compareLoading,
  ...more,
}} handlers={handlers} />);

beforeEach(() => vi.clearAllMocks());

// B2: compareData ของรอบก่อนยังค้างระหว่างโหลดรอบใหม่ — ส่งออกตอนนี้ได้ผลเก่า
test('while the comparison is loading, export is disabled and CSV exports nothing', () => {
  renderCompare(true);
  const csv = screen.getByRole('button', { name: 'CSV' });
  expect(csv).toBeDisabled();
  fireEvent.click(csv);
  expect(exportCompareCsv).not.toHaveBeenCalled();
});

test('after the comparison has loaded, CSV export works', () => {
  renderCompare(false);
  const csv = screen.getByRole('button', { name: 'CSV' });
  expect(csv).toBeEnabled();
  fireEvent.click(csv);
  expect(exportCompareCsv).toHaveBeenCalledTimes(1);
});

// เปลี่ยนช่องปีหลังได้ผลแล้ว ตัวเลขยังเป็นของปีเดิม หัวข้อกับไฟล์ต้องบอกปีเดิม
test('the heading and the CSV carry the year of the result, not of the year box', () => {
  renderCompare(false, { compareYear: 2022 });
  expect(screen.getByText('ผลเปรียบเทียบ ปี 2025')).toBeInTheDocument();
  fireEvent.click(screen.getByRole('button', { name: 'CSV' }));
  expect(exportCompareCsv.mock.calls[0][0].compareYear).toBe(2025);
});

test('names every province without data for that year and offers to analyse them', () => {
  const many = ['Tak', 'Nan', 'Phrae', 'Loei', 'Trat', 'Satun', 'Yala', 'Krabi'];
  renderCompare(false, { compareResultYear: 2022, compareData: [], compareMissing: many });
  expect(screen.getByText('ยังไม่มีข้อมูลปี 2022')).toBeInTheDocument();
  expect(screen.getByText('ตาก, น่าน, แพร่, เลย, ตราด, สตูล, ยะลา, กระบี่')).toBeInTheDocument();
  expect(screen.getByText(/ประมาณ 1 นาทีต่อจังหวัด หรือเลือกปีอื่น/)).toBeInTheDocument();
  fireEvent.click(screen.getByRole('button', { name: 'วิเคราะห์จังหวัดที่ขาด' }));
  expect(onFillCompare).toHaveBeenCalledTimes(1);
});

test('while missing provinces are analysed, says which one and cannot be pressed twice', () => {
  renderCompare(false, { compareMissing: ['Tak', 'Nan'], compareFill: { province: 'Nan', step: 2, total: 2 } });
  expect(screen.getByText(/กำลังวิเคราะห์น่าน \(2 จาก 2\)/)).toBeInTheDocument();
  expect(screen.getByRole('button', { name: 'วิเคราะห์จังหวัดที่ขาด' })).toBeDisabled();
});

test('a province that could not be analysed leaves the reason and the button', () => {
  renderCompare(false, { compareMissing: ['Nan'], compareFillError: 'รอนานแล้วยังไม่ได้ข้อมูล' });
  expect(screen.getByText('รอนานแล้วยังไม่ได้ข้อมูล')).toBeInTheDocument();
  expect(screen.getByRole('button', { name: 'วิเคราะห์จังหวัดที่ขาด' })).toBeEnabled();
});

test('a failed comparison keeps its reason on screen with a retry button', () => {
  renderCompare(false, { compareData: [], compareError: 'เชื่อมต่อระบบไม่ได้' });
  expect(screen.getByText('เชื่อมต่อระบบไม่ได้')).toBeInTheDocument();
  fireEvent.click(screen.getByRole('button', { name: 'ลองอีกครั้ง' }));
  expect(onFetchCompare).toHaveBeenCalledWith(['Bangkok Metropolis', 'Chiang Mai'], 2025);
});
