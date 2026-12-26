import { act, renderHook } from '@testing-library/react';
import { useNdviCache } from './useNdviCache';
import { fetchWithRetry } from '../utils/fetchRetry';
import { pushError } from '../utils/toast';

vi.mock('../utils/fetchRetry', () => ({ fetchWithRetry: vi.fn() }));
vi.mock('../utils/toast', () => ({ pushError: vi.fn() }));

beforeEach(() => { vi.clearAllMocks(); vi.useFakeTimers(); vi.spyOn(console, 'warn').mockImplementation(() => {}); });
afterEach(() => { vi.useRealTimers(); console.warn.mockRestore(); });

// apiFetch ลอง 401 ซ้ำให้แล้วทุกรอบ ถ้าวนครบห้ารอบ หนึ่งหน้าจะยิงสิบครั้ง และกินโควตาคำขอต่อนาที
// ของทุกคนที่ใช้เครือข่ายเดียวกัน
test.each([[401, 2], [422, 5]])('ได้ %i → ลอง %i รอบแล้วบอกผู้ใช้ครั้งเดียว', async (status, rounds) => {
  fetchWithRetry.mockResolvedValue({ ok: false, status });
  renderHook(() => useNdviCache());
  await act(async () => { await vi.advanceTimersByTimeAsync(30_000); });
  expect(fetchWithRetry).toHaveBeenCalledTimes(rounds);
  expect(pushError).toHaveBeenCalledTimes(1);
});

test('ออกจากหน้าระหว่างพักก่อนลองใหม่ → ไม่ยิงเพิ่ม', async () => {
  fetchWithRetry.mockResolvedValue({ ok: false, status: 422 });
  const { unmount } = renderHook(() => useNdviCache());
  await act(async () => { await vi.advanceTimersByTimeAsync(100); });
  unmount();
  await vi.advanceTimersByTimeAsync(30_000);
  expect(fetchWithRetry).toHaveBeenCalledTimes(1);
  expect(pushError).not.toHaveBeenCalled();
});

test('รอบหลังสำเร็จ → ได้สีของแผนที่ ไม่มีข้อความเตือน', async () => {
  fetchWithRetry
    .mockResolvedValueOnce({ ok: false, status: 401 })
    .mockResolvedValue({ ok: true, json: async () => ({ data: { Tak: 0.6 } }) });
  const { result } = renderHook(() => useNdviCache());
  await act(async () => { await vi.advanceTimersByTimeAsync(30_000); });
  expect(result.current.ndviCache).toEqual({ Tak: 0.6 });
  expect(pushError).not.toHaveBeenCalled();
});
