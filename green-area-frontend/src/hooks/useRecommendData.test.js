import { renderHook, act } from '@testing-library/react';
import { useRecommendData } from './useRecommendData';
import { fetchWithRetry } from '../utils/fetchRetry';
import { pushError } from '../utils/toast';

// D6: ข้อความแจ้งเตือนเมื่อวิเคราะห์ไม่สำเร็จ (5xx/network) ต้องไม่มีคำว่า AI
vi.mock('../utils/fetchRetry', () => ({ fetchWithRetry: vi.fn() }));
vi.mock('../utils/toast', () => ({ pushError: vi.fn() }));

beforeEach(() => {
  fetchWithRetry.mockReset();
  pushError.mockReset();
  vi.spyOn(console, 'error').mockImplementation(() => {});
});
afterEach(() => console.error.mockRestore());

test('fetchRecommendation ล้มด้วย network error → toast ไม่มีคำว่า AI', async () => {
  fetchWithRetry.mockRejectedValue(new TypeError('Failed to fetch'));
  const { result } = renderHook(() => useRecommendData());

  await act(async () => {
    await result.current.fetchRecommendation('Bangkok Metropolis');
  });

  expect(pushError).toHaveBeenCalledTimes(1);
  expect(pushError.mock.calls[0][0]).toBe('โหลดจุดปลูกที่แนะนำไม่สำเร็จ — ลองอีกครั้ง');
});
