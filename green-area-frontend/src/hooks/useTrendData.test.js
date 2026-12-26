import { renderHook, act } from '@testing-library/react';
import { useTrendData } from './useTrendData';
import { fetchWithRetry } from '../utils/fetchRetry';
import { pushError } from '../utils/toast';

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
