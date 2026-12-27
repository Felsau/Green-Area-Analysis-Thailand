import { renderHook, act } from '@testing-library/react';
import { useTrendData } from './useTrendData';
import { fetchWithRetry } from '../utils/fetchRetry';
import { pushError } from '../utils/toast';
import { API_BASE, CURRENT_YEAR } from '../constants';

vi.mock('../utils/fetchRetry', () => ({ fetchWithRetry: vi.fn() }));
vi.mock('../utils/toast', () => ({ pushError: vi.fn() }));

const status = (code, body = {}) => ({ ok: code < 400, status: code, json: async () => body });
const load = async (respond, years = [2020, 2021]) => {
  fetchWithRetry.mockImplementation(async (url) => respond(Number(url.match(/year=(\d+)/)?.[1])));
  const { result } = renderHook(() => useTrendData());
  await act(async () => { await result.current.fetchTrend('Tak', years); });
  return result;
};

beforeEach(() => {
  vi.clearAllMocks();
  vi.spyOn(console, 'error').mockImplementation(() => {});
});
afterEach(() => console.error.mockRestore());

// ผู้ทดสอบกด "ดูแนวโน้ม" สามครั้งแล้วไม่ขึ้นอะไรเลย (25 ธ.ค. 2569) เพราะไม่ได้เช็คสถานะคำตอบ
test('ทุกปีโหลดไม่สำเร็จ → บอกปีและเหตุผลค้างไว้', async () => {
  const result = await load(() => status(401));
  expect(result.current.trendData).toEqual([]);
  expect(result.current.trendError).toContain('2020, 2021');
  expect(result.current.trendError).toContain('ยืนยันบัญชีของคุณไม่ได้');
  expect(result.current.trendLoading).toBe(false);
  expect(pushError).toHaveBeenCalledTimes(1);
});

test('แยกปีที่โหลดไม่สำเร็จออกจากปีที่ไม่มีข้อมูล', async () => {
  const result = await load(
    (year) => (year === 2020 ? status(404) : year === 2021 ? status(503) : status(200, { ndvi_mean: 0.4, green_area_pct: 50 })),
    [2020, 2021, 2022]);
  expect(result.current.trendData.map(d => d.year)).toEqual([2022]);
  expect(result.current.trendError).toMatch(/โหลดข้อมูลแนวโน้มปี 2021 ไม่สำเร็จ/);
  expect(result.current.trendError).not.toContain('2020');
  expect(result.current.trendEmpty).toBe('ปี 2020 ไม่มีข้อมูล ลองเลือกปีอื่น');
});

test('เปลี่ยนจังหวัดระหว่างโหลด → ผลของจังหวัดเดิมไม่โผล่ตามมา', async () => {
  fetchWithRetry.mockImplementation((_url, { signal }) => new Promise((resolve, reject) => {
    signal.addEventListener('abort', () => reject(Object.assign(new Error('x'), { name: 'AbortError' })));
    setTimeout(() => resolve(status(200, { ndvi_mean: 0.4, green_area_pct: 50 })), 10);
  }));
  const { result } = renderHook(() => useTrendData());
  await act(async () => {
    const loading = result.current.fetchTrend('Tak', [2020, 2021]);
    result.current.resetTrend();  // Dashboard เรียกทุกครั้งที่เลือกจังหวัดใหม่
    await loading;
    await new Promise(r => setTimeout(r, 40));
  });
  expect(result.current.trendData).toEqual([]);
  expect(result.current.trendError).toBeNull();
  expect(result.current.trendLoading).toBe(false);
  expect(fetchWithRetry).toHaveBeenCalledTimes(1);
});

test('ครบทุกปี → ไม่มีข้อความ และข้อความเดิมหายเมื่อกดใหม่', async () => {
  const result = await load(() => status(401));
  fetchWithRetry.mockImplementation(async () => status(200, { ndvi_mean: 0.4, green_area_pct: 50 }));
  await act(async () => { await result.current.fetchTrend('Tak', [2020, 2021]); });
  expect(result.current.trendError).toBeNull();
  expect(result.current.trendData).toHaveLength(2);
});

// ---- เดือน อำเภอ อุณหภูมิ ผลทดสอบ และภาพของแต่ละจุด ----
const NOW = CURRENT_YEAR;   // ปีที่ยังไม่จบเสมอ ไม่ว่าจะรันเทสต์วันไหน
const TS = (over = {}) => ({
  years: [2021, 2022, 2023], month: null, missing: {}, excluded_years: [], forecast: {},
  summary: { ndvi_trend: { trend: 'increasing', p_value: 0.02, n: 5 }, green_trend: { trend: 'no trend', p_value: 0.5, n: 5 },
             lst_trend: { trend: 'decreasing', p_value: 0.01, n: 5 } },
  ...over,
});
const urls = () => fetchWithRetry.mock.calls.map(c => String(c[0]).replace(API_BASE, ''));
const server = (answers = {}) => fetchWithRetry.mockImplementation(async (raw) => {
  const url = String(raw);
  const pick = Object.keys(answers).find(k => url.includes(k));
  if (pick) return answers[pick](url);
  if (url.includes('/timeseries/')) return status(200, TS());
  if (url.includes('/monthly')) return status(200, { monthly: [{ month_num: 1, ndvi: 0.5, lst: 30, image_count: 4 }, { month_num: 2, ndvi: null, lst: null, image_count: 0 }] });
  if (url.includes('/lst/')) return status(200, { lst_mean: 33.4 });
  return status(200, { ndvi_mean: 0.4, green_area_pct: 50 });
});
const start = async ({ metric, month, district = null, years = [2021, 2022, 2023] } = {}) => {
  const { result } = renderHook(() => useTrendData());
  if (metric) act(() => result.current.setTrendMetric(metric));
  if (month) act(() => result.current.setTrendMonth(month));
  await act(async () => { await result.current.fetchTrend('Tak', years, district); });
  return result;
};

test('อุณหภูมิของอำเภอ: ขอทีละปีจากอำเภอนั้น แล้วขอผลทดสอบของปีชุดเดียวกัน', async () => {
  server();
  const result = await start({ metric: 'lst_mean', district: 'Mae Sot' });
  expect(urls()).toEqual([
    '/lst/Tak/districts/Mae%20Sot?year=2021', '/lst/Tak/districts/Mae%20Sot?year=2022', '/lst/Tak/districts/Mae%20Sot?year=2023',
    '/analysis/timeseries/Tak?years=2021,2022,2023&district_name=Mae%20Sot',
  ]);
  expect(result.current.trendData[0]).toEqual({ year: 2021, lst_mean: 33.4, imagesUsed: null });
  expect(result.current.trendTest.results.lst_mean.trend).toBe('decreasing');
});

test('เฉพาะเดือน: อ่านเดือนที่เลือกจากคำตอบรายเดือน และส่งเดือนไปกับผลทดสอบ', async () => {
  server();
  const result = await start({ month: 1 });
  expect(urls()[0]).toBe('/ndvi/Tak/monthly?year=2021');
  expect(urls().at(-1)).toBe('/analysis/timeseries/Tak?years=2021,2022,2023&month=1');
  expect(result.current.trendData[0]).toEqual({ year: 2021, ndvi_mean: 0.5, imagesUsed: 4 });
});

test('เดือนที่ไม่มีค่าไม่กลายเป็นจุด และบอกชื่อเดือนกับปี', async () => {
  server();
  const result = await start({ month: 2, years: [2021] });
  expect(result.current.trendData).toEqual([]);
  expect(result.current.trendEmpty).toBe('ไม่มีค่าเดือนกุมภาพันธ์ของปี 2021 ในระบบ ลองเลือกปีหรือเดือนอื่น');
});

test('เดือนที่ยังไม่จบไม่ถูกขอ แต่ยังนับเป็นปีที่ขาด', async () => {
  server();
  const result = await start({ month: 12, years: [NOW] });   // ธันวาคมของปีนี้จบเมื่อขึ้นปีใหม่
  expect(urls()).toEqual([]);
  expect(result.current.trendGaps).toEqual([{ year: NOW, reason: 'unfinished' }]);
  expect(result.current.trendEmpty).toBe(`เดือนธันวาคมของปี ${NOW} ยังไม่จบ จึงยังไม่มีค่า`);
});

test('ปีที่โหลดไม่สำเร็จไม่ถูกส่งไปทดสอบ ผลจึงมาจากจุดที่เห็นเท่านั้น', async () => {
  server({ 'ndvi/Tak?year=2022': () => status(503) });
  await start();
  expect(urls().at(-1)).toBe('/analysis/timeseries/Tak?years=2021,2023');
});

test('จำนวนภาพและคุณภาพที่จดไว้ตอนคิดค่าติดมากับแต่ละปี', async () => {
  const quality = { image_count: 81, uncertainty: 0.02, label: 'ต่ำกว่าเกณฑ์ GCOS' };
  server({ '/ndvi/Tak?year=2021': () => status(200, { ndvi_mean: 0.4, green_area_pct: 50, data_quality: quality }) });
  const result = await start();
  expect(result.current.trendData[0]).toEqual({ year: 2021, ndvi_mean: 0.4, green_area_pct: 50, imagesUsed: 81, quality });
  expect(result.current.trendData[1]).toMatchObject({ imagesUsed: null, quality: null });
});

test('ผลทดสอบโหลดไม่ได้ → ค่าในกราฟยังอยู่ พร้อมเหตุผลว่าต้องรอหรือทำอะไร', async () => {
  server({ '/timeseries/': () => status(429) });
  const result = await start();
  expect(result.current.trendData).toHaveLength(3);
  expect(result.current.trendTest.failed).toBe(true);
  expect(result.current.trendTest.reason).toContain('รอประมาณ 1 นาที');
  expect(result.current.trendError).toBeNull();
  expect(result.current.trendLoading).toBe(false);
});

test('คำตอบรุ่นก่อนที่ไม่สนปีและเดือนที่เลือก → ไม่เอาผลทดสอบมาแสดง', async () => {
  server({ '/timeseries/': () => status(200, { summary: TS().summary, forecast: { ndvi_mean: { points: [] } } }) });
  const result = await start();
  expect(result.current.trendTest).toEqual({ failed: true, reason: null });
  expect(result.current.trendForecast).toBeNull();
});

test('NDVI กับพื้นที่สีเขียวไม่ต้องโหลดใหม่ ส่วนอุณหภูมิต้องกดโหลด และกลับมา NDVI ค่ายังอยู่', async () => {
  server();
  const result = await start();
  const calls = fetchWithRetry.mock.calls.length;
  act(() => result.current.setTrendMetric('green_area_pct'));
  expect(result.current.trendData).toHaveLength(3);
  act(() => result.current.setTrendMetric('lst_mean'));
  expect(result.current.trendData).toEqual([]);
  expect(result.current.trendTest).toBeNull();
  act(() => result.current.setTrendMetric('ndvi_mean'));
  expect(result.current.trendData).toHaveLength(3);
  expect(fetchWithRetry).toHaveBeenCalledTimes(calls);
});

test('เปลี่ยนเป็นอุณหภูมิระหว่างโหลด NDVI → หยุดโหลดและทิ้งชุดที่ได้ไม่ครบ', async () => {
  const waiting = [];
  fetchWithRetry.mockImplementation((_u, { signal }) => new Promise((resolve, reject) => {
    signal.addEventListener('abort', () => reject(Object.assign(new Error('x'), { name: 'AbortError' })));
    waiting.push(() => resolve(status(200, { ndvi_mean: 0.4, green_area_pct: 50 })));
  }));
  const { result } = renderHook(() => useTrendData());
  let loading;
  await act(async () => { loading = result.current.fetchTrend('Tak', [2021, 2022]); });
  await act(async () => { waiting[0](); });
  expect(result.current.trendData).toHaveLength(1);
  await act(async () => { result.current.setTrendMetric('lst_mean'); await loading; });
  expect(result.current.trendLoading).toBe(false);
  act(() => result.current.setTrendMetric('ndvi_mean'));
  expect(result.current.trendData).toEqual([]);
});

test('เปลี่ยนเดือน → ล้างค่าเดิม และพื้นที่สีเขียวกลับไปเป็น NDVI', async () => {
  server();
  const result = await start({ metric: 'green_area_pct' });
  await act(async () => { await result.current.openTrendDetail(2021); });
  act(() => result.current.setTrendMonth(9));
  expect(result.current).toMatchObject({ trendMetric: 'ndvi_mean', trendMonth: 9, trendData: [], trendTest: null, trendDetail: null });
});

describe('ภาพที่อยู่เบื้องหลังจุด', () => {
  const info = { source: 'Landsat 8/9', image_count: 12, first_image: null, last_image: null, cloud_limit_pct: 40 };

  test('ถามด้วยพื้นที่และเดือนของผลที่แสดง เปิดซ้ำไม่ถามใหม่ และปิดเมื่อเปลี่ยนตัวชี้วัด', async () => {
    server({ '/images': () => status(200, info) });
    const result = await start({ metric: 'lst_mean', month: 1, district: 'Mae Sot' });
    await act(async () => { await result.current.openTrendDetail(2022); });
    const asked = urls().filter(u => u.includes('/images'));
    expect(asked).toEqual(['/analysis/timeseries/Tak/images?metric=lst&year=2022&month=1&district_name=Mae%20Sot']);
    expect(result.current.trendDetail).toEqual({ year: 2022, loading: false, error: null, info });
    act(() => result.current.closeTrendDetail());
    await act(async () => { await result.current.openTrendDetail(2022); });
    expect(result.current.trendDetail.info).toEqual(info);
    expect(urls().filter(u => u.includes('/images'))).toHaveLength(1);
    act(() => result.current.setTrendMetric('ndvi_mean'));
    expect(result.current.trendDetail).toBeNull();
  });

  test('ถามไม่สำเร็จ → บอกเหตุผล และกดใหม่แล้วถามอีกครั้ง', async () => {
    let down = true;
    server({ '/images': () => (down ? status(503) : status(200, info)) });
    const result = await start();
    await act(async () => { await result.current.openTrendDetail(2022); });
    expect(result.current.trendDetail.error).toContain('รายละเอียดภาพปี 2022');
    down = false;
    await act(async () => { await result.current.openTrendDetail(2022); });
    expect(result.current.trendDetail).toMatchObject({ error: null, info });
  });
});
