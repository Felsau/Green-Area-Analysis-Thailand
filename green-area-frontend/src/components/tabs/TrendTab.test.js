import { render, screen, fireEvent, within } from '@testing-library/react';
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

const LST = {
  selectedProvince: 'ตาก', selectedProvinceEN: 'Tak', selectedDistrict: 'แม่สอด', selectedDistrictEN: 'MaeSot',
  trendYears: [2018, 2019, 2020, 2021, 2022], trendMonth: null, trendMetric: 'lst_mean', trendLoading: false,
  trendData: [33, 33.2, 33.5, 34, 34.4].map((lst_mean, i) => ({ year: 2018 + i, lst_mean })),
  trendTest: { results: { lst_mean: { trend: 'increasing', p_value: 0.0274, n: 5 } }, missing: {}, excluded: [] },
  trendForecast: { lst_mean: { r2: 0.98, points: [{ x: 2023, value: 34.7, lo: 34.1, hi: 35.3 }, { x: 2024, value: 35.1, lo: 34.4, hi: 35.8 }] } },
  trendGaps: [], trendDetail: null,
};
const show = (over = {}, more = {}) => {
  const spies = { ...handlers, onToggleTrendYear: vi.fn(), setTrendMetric: vi.fn(), setTrendMonth: vi.fn(),
    onFetchTrend: vi.fn(), onOpenTrendDetail: vi.fn(), onCloseTrendDetail: vi.fn(), ...more };
  render(<TrendTab data={{ ...LST, ...over }} handlers={spies} />);
  return spies;
};

test('อำเภอที่เลือกใช้งานได้: หัวข้อเป็นชื่ออำเภอ กดโหลดได้ ไม่มีข้อความว่าไม่รองรับ', () => {
  const spies = show();
  expect(screen.getByText('อำเภอแม่สอด จังหวัดตาก')).toBeInTheDocument();
  expect(screen.queryByText(/ยังไม่รองรับ/)).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole('button', { name: 'ดูแนวโน้ม' }));
  expect(spies.onFetchTrend).toHaveBeenCalledWith('Tak', LST.trendYears);
});

test('คำตอบอ่านได้โดยไม่ต้องรู้สถิติ: ทิศทาง ต่างกันเท่าไหร่ และค่าที่คาดไว้', () => {
  show();
  expect(screen.getByText('อุณหภูมิผิวพื้นมีแนวโน้มเพิ่มขึ้นชัดเจนทางสถิติ (Mann-Kendall p = 0.027 จาก 5 ปี)')).toBeInTheDocument();
  expect(screen.getByText('ค่าปี 2022 สูงกว่าปี 2018 อยู่ 1.4 °C')).toBeInTheDocument();
  expect(screen.getByText(/คาดว่าปี 2023 จะอยู่ราว 34.7 °C \(ช่วง 34.1 °C ถึง 35.3 °C\)/)).toBeInTheDocument();
});

test('ค่าเริ่มต้นคือทั้งปี เลือกเดือนแล้วส่งเลขเดือน', () => {
  const spies = show();
  const select = screen.getByRole('combobox', { name: 'ช่วงเวลา' });
  expect(select).toHaveDisplayValue('ทั้งปี');
  fireEvent.change(select, { target: { value: '9' } });
  expect(spies.setTrendMonth).toHaveBeenLastCalledWith(9);
});

test('เฉพาะเดือน: พื้นที่สีเขียวกดไม่ได้พร้อมเหตุผล หัวข้อบอกเดือน', () => {
  const spies = show({ trendMonth: 9 });
  expect(screen.getByRole('button', { name: 'พื้นที่สีเขียว %' })).toBeDisabled();
  expect(screen.getByText('พื้นที่สีเขียว % มีเฉพาะค่าทั้งปี ไม่มีค่ารายเดือน')).toBeInTheDocument();
  expect(screen.getByText('แนวโน้มเฉพาะเดือนกันยายน')).toBeInTheDocument();
  fireEvent.change(screen.getByRole('combobox', { name: 'ช่วงเวลา' }), { target: { value: '' } });
  expect(spies.setTrendMonth).toHaveBeenCalledWith(null);
});

test('เลือกสองปี → ประโยคแรกบอกว่าต่างกันเท่าไหร่ (งานในรอบทดสอบเลือก 2021 กับ 2022)', () => {
  show({ trendMetric: 'green_area_pct', trendTest: { results: {}, missing: {}, excluded: [] }, trendForecast: null,
    trendData: [{ year: 2021, green_area_pct: 40.2 }, { year: 2022, green_area_pct: 41.5 }] });
  const answer = screen.getByRole('status');
  expect(answer.firstElementChild).toHaveTextContent('ค่าปี 2022 สูงกว่าปี 2021 อยู่ 1.3 จุดเปอร์เซ็นต์');
  expect(answer.firstElementChild.tagName).toBe('STRONG');
  expect(answer).toHaveTextContent('ต้องมีข้อมูลอย่างน้อย 3 ปี');
});

test('ปีที่คาดไว้อยู่ในตารางพร้อมสถานะ และไม่มีปุ่มดูภาพ', () => {
  show();
  const row = screen.getByRole('row', { name: /2024/ });
  expect(row).toHaveTextContent('35.1 °C');
  expect(row).toHaveTextContent('ค่าที่คาดไว้');
  expect(within(row).queryByRole('button')).not.toBeInTheDocument();
});

test('ผลทดสอบโหลดไม่สำเร็จ → ค่ายังอยู่ และบอกให้ลองใหม่', () => {
  show({ trendTest: { failed: true }, trendForecast: null });
  expect(screen.getByText('โหลดผลทดสอบและค่าคาดการณ์ไม่สำเร็จ')).toBeInTheDocument();
  expect(screen.getByText('34.4 °C')).toBeInTheDocument();
});

test('ตัวชี้วัดที่ยังไม่ได้โหลด → ประโยคเดียวบอกให้กดดูแนวโน้ม', () => {
  show({ trendData: [], trendTest: null, trendForecast: null });
  expect(screen.getByText(/เลือกปีอย่างน้อยสองปี/)).toHaveTextContent('กด ดูแนวโน้ม เพื่อดูอุณหภูมิผิวพื้นย้อนหลัง');
  expect(screen.queryByRole('table')).not.toBeInTheDocument();
});

describe('ภาพที่ใช้ของแต่ละปี', () => {
  const info = { source: 'Landsat 8/9', image_count: 12, first_image: '2021-01-03T03:32:00+00:00', last_image: '2021-12-21T03:32:00+00:00', cloud_limit_pct: 40 };

  test('ปีที่ไม่มีค่าบอกเหตุผลและไม่มีปุ่ม ปุ่มของปีอื่นเปิดปีนั้น', () => {
    const spies = show({ trendGaps: [{ year: 2017, reason: 'empty' }] });
    expect(screen.getByRole('row', { name: /2017/ })).toHaveTextContent('ไม่มีข้อมูล');
    expect(screen.getAllByRole('button', { name: /^ดูภาพที่ใช้/ })).toHaveLength(5);
    fireEvent.click(screen.getByRole('button', { name: 'ดูภาพที่ใช้ ปี 2021' }));
    expect(spies.onOpenTrendDetail).toHaveBeenCalledWith(2021);
  });

  test('กล่องรายละเอียดบอกค่า แหล่งภาพ จำนวน เวลาไทย และเกณฑ์เมฆ', () => {
    const spies = show({ trendDetail: { year: 2021, loading: false, error: null, info } });
    const panel = screen.getByRole('region', { name: 'ภาพที่ใช้ ปี 2021' });
    for (const text of ['34.0 °C', 'Landsat 8/9', '12 ภาพ', '3 ม.ค. พ.ศ. 2564 เวลา 10:32 น.', '21 ธ.ค. พ.ศ. 2564 เวลา 10:32 น.', 'น้อยกว่า 40%'])
      expect(panel).toHaveTextContent(text);
    fireEvent.click(screen.getByRole('button', { name: 'ดูภาพที่ใช้ ปี 2021' }));   // กดซ้ำ = ปิด
    expect(spies.onCloseTrendDetail).toHaveBeenCalledTimes(1);
  });

  const full = {
    source: 'Sentinel-2', sensor: 'MSI', total_count: 1292, image_count: 2, cloud_limit_pct: 20, missing_months: [7, 8],
    first_image: '2021-01-03T03:32:00+00:00', last_image: '2021-12-21T03:32:00+00:00',
    images: [{ time: '2021-01-03T03:32:00+00:00', id: '20210103T033200_T47QMA', cloud_pct: 0 },
      { time: '2021-12-21T03:32:00+00:00', id: '20211221T033200_T47QMA', cloud_pct: 12.34 }],
  };
  const ndvi = (row = {}, over = {}) => show({
    trendMetric: 'ndvi_mean', trendTest: null, trendForecast: null,
    trendData: [{ year: 2021, ndvi_mean: 0.41, green_area_pct: 40, imagesUsed: 2, quality: { uncertainty: 0.0235, label: 'ต่ำกว่าเกณฑ์ GCOS' }, ...row }],
    trendDetail: { year: 2021, loading: false, error: null, info: { ...full, ...over } },
  });

  test('แผงรายละเอียดครบตามเล่ม: ภาพทั้งหมด ผ่านการคัดกรอง เซนเซอร์ เดือนที่ขาด สถานะ และคุณภาพ', () => {
    ndvi();
    const panel = screen.getByRole('region', { name: 'ภาพที่ใช้ ปี 2021' });
    for (const text of ['ภาพทั้งหมด1,292 ภาพ', 'ผ่านการคัดกรอง2 ภาพ', 'Sentinel-2 เซนเซอร์ MSI', 'เดือนที่ไม่มีภาพกรกฎาคม, สิงหาคม',
      'สถานะค่าจริงจากภาพดาวเทียม', '±0.047 ต่ำกว่าเกณฑ์ GCOS', 'เวลาประเทศไทย (UTC+7)'])
      expect(panel).toHaveTextContent(text);
    expect(panel).not.toHaveTextContent('ตอนคิดค่านี้');   // จำนวนตรงกับที่จดไว้
  });

  test('เปิดดูรายการภาพทีละภาพ: เวลาไทย เมฆ ชื่อภาพ และเก็บเวลาต้นฉบับ', () => {
    ndvi();
    expect(screen.queryByRole('list', { name: 'รายการภาพที่ใช้' })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'ดูรายการภาพทั้ง 2 ภาพ' }));
    const items = within(screen.getByRole('list', { name: 'รายการภาพที่ใช้' })).getAllByRole('listitem');
    expect(items.map(li => li.textContent)).toEqual([
      '3 ม.ค. พ.ศ. 2564 เวลา 10:32 น. เมฆ 0.0%20210103T033200_T47QMA',
      '21 ธ.ค. พ.ศ. 2564 เวลา 10:32 น. เมฆ 12.3%20211221T033200_T47QMA']);
    expect(items[0].querySelector('time')).toHaveAttribute('datetime', full.images[0].time);
    fireEvent.click(screen.getByRole('button', { name: 'ซ่อนรายการภาพ' }));
    expect(screen.queryByRole('list', { name: 'รายการภาพที่ใช้' })).not.toBeInTheDocument();
  });

  test('ภาพวันนี้ไม่เท่าตอนที่คิดค่า และมีภาพครบทุกเดือน → บอกตรง ๆ', () => {
    ndvi({ imagesUsed: 5 }, { missing_months: [] });
    const panel = screen.getByRole('region', { name: 'ภาพที่ใช้ ปี 2021' });
    expect(panel).toHaveTextContent('ตอนคิดค่านี้ใช้ 5 ภาพ แต่วันนี้มี 2 ภาพ');
    expect(panel).toHaveTextContent('เดือนที่ไม่มีภาพมีภาพครบทุกเดือน');
  });

  test('ปิดแล้วโฟกัสกลับไปที่ปุ่มของปีนั้น', () => {
    const spies = ndvi();
    fireEvent.click(screen.getByRole('button', { name: 'ปิด' }));
    expect(spies.onCloseTrendDetail).toHaveBeenCalledTimes(1);
    expect(screen.getByRole('button', { name: 'ดูภาพที่ใช้ ปี 2021' })).toHaveFocus();
  });

  test('เปิดแล้วเลื่อนให้เห็นกล่อง', () => {
    const scroll = vi.fn();
    Element.prototype.scrollIntoView = scroll;
    try { ndvi(); } finally { delete Element.prototype.scrollIntoView; }
    expect(scroll).toHaveBeenCalledWith({ block: 'nearest' });
  });

  test('โหลดไม่สำเร็จ → ลองอีกครั้งถามปีเดิม', () => {
    const spies = show({ trendDetail: { year: 2021, loading: false, error: 'โหลดรายละเอียดภาพปี 2021 ไม่สำเร็จ', info: null } });
    fireEvent.click(screen.getByRole('button', { name: 'ลองอีกครั้ง' }));
    expect(spies.onOpenTrendDetail).toHaveBeenCalledWith(2021);
  });
});
