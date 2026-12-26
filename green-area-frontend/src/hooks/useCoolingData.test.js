import { act, renderHook } from '@testing-library/react';
import { useCoolingData } from './useCoolingData';
import { createAbortError } from '../utils/apiErrors';
import { fetchWithRetry } from '../utils/fetchRetry';
import { pushError } from '../utils/toast';

vi.mock('../utils/fetchRetry', () => ({ fetchWithRetry: vi.fn() }));
vi.mock('../utils/toast', () => ({ pushError: vi.fn() }));

const answer = (points) => ({ ok: true, json: async () => ({ year: 2025, points }) });
let reply;
beforeEach(() => {
  vi.clearAllMocks();
  fetchWithRetry.mockImplementation((_url, { signal }) => new Promise((resolve, reject) => {
    reply = resolve;
    signal.addEventListener('abort', () => reject(createAbortError()));
  }));
});

test('ได้ผลวิเคราะห์และปีของข้อมูล', async () => {
  const { result } = renderHook(() => useCoolingData());
  act(() => { result.current.fetchCooling('Tak', null); });
  expect(result.current.coolingLoading).toBe(true);
  await act(async () => { reply(answer(['tak'])); });
  expect(result.current).toMatchObject({ coolingData: { points: ['tak'] }, coolingYear: 2025, coolingLoading: false });
});

// เปลี่ยนจังหวัดระหว่างรอ (นานเป็นนาทีได้ถ้าระบบเพิ่งเริ่ม) ผลของตากเคยไปขึ้นใต้จังหวัดใหม่
test('เปลี่ยนจังหวัดระหว่างรอ → ผลของจังหวัดเดิมไม่ขึ้น กดวิเคราะห์ต่อได้ทันที ไม่มีข้อความเตือน', async () => {
  const { result } = renderHook(() => useCoolingData());
  act(() => { result.current.fetchCooling('Tak', null); });
  await act(async () => { result.current.resetCooling(); reply(answer(['tak'])); });
  expect(result.current).toMatchObject({ coolingData: null, coolingLoading: false });

  act(() => { result.current.fetchCooling('Phuket', null); });
  await act(async () => { reply(answer(['phuket'])); });
  expect(result.current.coolingData.points).toEqual(['phuket']);
  expect(pushError).not.toHaveBeenCalled();
});
