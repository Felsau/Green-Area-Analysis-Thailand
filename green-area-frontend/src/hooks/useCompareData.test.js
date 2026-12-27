import { renderHook, act } from '@testing-library/react';
import { useCompareData } from './useCompareData';
import { fetchWithRetry } from '../utils/fetchRetry';

vi.mock('../utils/fetchRetry', () => ({ fetchWithRetry: vi.fn() }));
vi.mock('../utils/toast', () => ({ pushError: vi.fn() }));

const ok = (year, rows) => ({ ok: true, status: 200, json: async () => ({ year, data: rows }) });
const has = (province, ndvi_mean) => ({ province, available: true, ndvi_mean, green_area_pct: 50 });
const none = (province) => ({ province, available: false });
const compare = async (result, provinces, year) => {
  await act(async () => { await result.current.fetchCompareData(provinces, year); });
};

beforeEach(() => {
  vi.clearAllMocks();
  vi.spyOn(console, 'error').mockImplementation(() => {});
});
afterEach(() => console.error.mockRestore());

// เดิมจังหวัดที่ไม่มีข้อมูลหายไปเงียบ ๆ ถ้าไม่มีเลยสักจังหวัด กดเปรียบเทียบแล้วไม่ขึ้นอะไร
test('บอกจังหวัดที่ไม่มีข้อมูลของปีที่ถาม', async () => {
  fetchWithRetry.mockResolvedValueOnce(ok(2024, [has('Tak', 0.6), none('Nan')]));
  const { result } = renderHook(() => useCompareData());
  await compare(result, ['Tak', 'Nan'], 2024);
  expect(result.current.compareData.map(d => d.province)).toEqual(['Tak']);
  expect(result.current.compareMissing).toEqual(['Nan']);
});

// เปลี่ยนปีในช่องโดยยังไม่กดเปรียบเทียบ หัวข้อเคยกลายเป็นปีใหม่ทั้งที่ตัวเลขเป็นของปีเดิม
test('ผลเปรียบเทียบจำปีของตัวเอง ไม่ตามช่องเลือกปี', async () => {
  fetchWithRetry.mockResolvedValueOnce(ok(2025, [has('Tak', 0.6), has('Nan', 0.7)]));
  const { result } = renderHook(() => useCompareData());
  await compare(result, ['Tak', 'Nan'], 2025);
  act(() => result.current.setCompareYear(2022));
  expect(result.current.compareYear).toBe(2022);
  expect(result.current.compareResultYear).toBe(2025);
});

test('ล้างหรือเอาจังหวัดออกระหว่างโหลด คำตอบที่มาทีหลังไม่โผล่ขึ้นมา', async () => {
  for (const change of [r => r.resetCompare(), r => r.removeFromCompare('Nan')]) {
    let answer;
    fetchWithRetry.mockReturnValueOnce(new Promise(resolve => { answer = resolve; }));
    const { result } = renderHook(() => useCompareData());
    let pending;
    act(() => { pending = result.current.fetchCompareData(['Tak', 'Nan'], 2025); });
    expect(result.current.compareLoading).toBe(true);
    act(() => change(result.current));
    expect(result.current.compareLoading).toBe(false);
    await act(async () => { answer(ok(2025, [has('Tak', 0.6), has('Nan', 0.7)])); await pending; });
    expect(result.current.compareData).toEqual([]);
    expect(result.current.compareMissing).toEqual([]);
  }
});

test('โหลดไม่สำเร็จ บอกเหตุผลค้างไว้ และไม่เหลือผลของรอบก่อน', async () => {
  fetchWithRetry.mockResolvedValueOnce(ok(2025, [has('Tak', 0.6), has('Nan', 0.7)]));
  const { result } = renderHook(() => useCompareData());
  await compare(result, ['Tak', 'Nan'], 2025);
  fetchWithRetry.mockResolvedValueOnce({ ok: false, status: 401, json: async () => ({}) });
  await compare(result, ['Tak', 'Nan'], 2024);
  expect(result.current.compareData).toEqual([]);
  expect(result.current.compareError).toContain('ยืนยันบัญชีของคุณไม่ได้');
  fetchWithRetry.mockResolvedValueOnce(ok(2024, [has('Tak', 0.6), has('Nan', 0.7)]));
  await compare(result, ['Tak', 'Nan'], 2024);
  expect(result.current.compareError).toBeNull();
});

const asked = () => fetchWithRetry.mock.calls.map(([url]) => url.replace(/^.*?(?=\/(ndvi|compare))/, ''));
const ndvi = { ok: true, status: 200, json: async () => ({ ndvi_mean: 0.5 }) };

test('วิเคราะห์จังหวัดที่ขาดทีละจังหวัดด้วยปีของผล แล้วเปรียบเทียบใหม่ ผลเดิมไม่หายระหว่างรอ', async () => {
  fetchWithRetry.mockResolvedValueOnce(ok(2022, [has('Tak', 0.6), none('Nan'), none('Chiang Mai')]));
  const { result } = renderHook(() => useCompareData());
  await compare(result, ['Tak', 'Nan', 'Chiang Mai'], 2022);
  act(() => result.current.setCompareYear(2024));   // ย้ายช่องปีแล้ว แต่ปุ่มนี้เติมผลที่เห็นอยู่
  let answer;
  fetchWithRetry
    .mockResolvedValueOnce(ndvi)
    .mockReturnValueOnce(new Promise(resolve => { answer = resolve; }))
    .mockResolvedValueOnce(ok(2022, [has('Tak', 0.6), has('Nan', 0.7), has('Chiang Mai', 0.8)]));
  let pending;
  await act(async () => { pending = result.current.fillMissing(); });
  expect(result.current.compareFill).toEqual({ province: 'Chiang Mai', step: 2, total: 2 });
  expect(result.current.compareData.map(d => d.province)).toEqual(['Tak']);
  await act(async () => { answer(ndvi); await pending; });
  expect(asked().slice(1)).toEqual(['/ndvi/Nan?year=2022', '/ndvi/Chiang%20Mai?year=2022',
    '/compare?provinces=Tak,Nan,Chiang Mai&year=2022']);
  expect(result.current.compareData).toHaveLength(3);
  expect(result.current.compareMissing).toEqual([]);
  expect(result.current.compareFill).toBeNull();
  expect(result.current.compareFillError).toBeNull();
});

test('วิเคราะห์ไม่สำเร็จหนึ่งจังหวัด จังหวัดอื่นทำต่อ และบอกเหตุผลค้างไว้', async () => {
  fetchWithRetry.mockResolvedValueOnce(ok(2022, [none('Tak'), none('Nan')]));
  const { result } = renderHook(() => useCompareData());
  await compare(result, ['Tak', 'Nan'], 2022);
  fetchWithRetry
    .mockResolvedValueOnce({ ok: false, status: 401, json: async () => ({}) })
    .mockResolvedValueOnce(ndvi)
    .mockResolvedValueOnce(ok(2022, [none('Tak'), has('Nan', 0.7)]));
  await act(async () => { await result.current.fillMissing(); });
  expect(result.current.compareMissing).toEqual(['Tak']);
  expect(result.current.compareData.map(d => d.province)).toEqual(['Nan']);
  expect(result.current.compareFillError).toContain('ยืนยันบัญชีของคุณไม่ได้');
});

// ต้นเดือนมกราคม ปีใหม่ยังไม่มีภาพเลย กดกี่ครั้งก็ไม่ได้ข้อมูล ต้องบอกว่าเพราะอะไร
test('ปีที่ยังไม่มีภาพดาวเทียม บอกให้เลือกปีอื่น', async () => {
  fetchWithRetry.mockResolvedValueOnce(ok(2027, [none('Tak'), none('Nan')]));
  const { result } = renderHook(() => useCompareData());
  await compare(result, ['Tak', 'Nan'], 2027);
  const noImages = { ok: false, status: 404, json: async () => ({ detail: 'ไม่มีภาพ' }) };
  fetchWithRetry.mockResolvedValueOnce(noImages).mockResolvedValueOnce(noImages)
    .mockResolvedValueOnce(ok(2027, [none('Tak'), none('Nan')]));
  await act(async () => { await result.current.fillMissing(); });
  expect(result.current.compareFillError).toBe('ยังไม่มีภาพดาวเทียมที่ใช้ได้ของปี 2027 ลองเลือกปีอื่น');
});

test('ล้างระหว่างวิเคราะห์จังหวัดที่ขาด หยุดทำต่อ และคำตอบที่มาทีหลังไม่โผล่', async () => {
  fetchWithRetry.mockResolvedValueOnce(ok(2022, [has('Tak', 0.6), none('Nan')]));
  const { result } = renderHook(() => useCompareData());
  await compare(result, ['Tak', 'Nan'], 2022);
  let answer;
  fetchWithRetry.mockReturnValueOnce(new Promise(resolve => { answer = resolve; }));
  let pending;
  await act(async () => { pending = result.current.fillMissing(); });
  act(() => result.current.resetCompare());
  await act(async () => { answer(ndvi); await pending; });
  expect(result.current.compareFill).toBeNull();
  expect(result.current.compareData).toEqual([]);
  expect(asked()).toHaveLength(2);   // ไม่เปรียบเทียบใหม่หลังล้างแล้ว
});
