import { act, renderHook } from '@testing-library/react';
import { useAreaTools } from './useAreaTools';

const h = vi.hoisted(() => ({ loadSaved: vi.fn(), replies: {}, drawActive: false }));
vi.mock('./useDrawArea', () => ({
  useDrawArea: () => ({ points: [], drawActive: h.drawActive, loadSaved: h.loadSaved, addPoint: vi.fn() }),
}));
vi.mock('./useSavedAreas', () => ({
  useSavedAreas: () => ({
    refresh: vi.fn(), save: vi.fn(),
    getOne: (id) => new Promise((resolve) => { h.replies[id] = () => resolve({ id }); }),
  }),
}));

let rerender;
const open = () => {
  const view = renderHook(() => useAreaTools({ thailandData: null, setViewState: vi.fn() }));
  rerender = view.rerender;
  act(() => { view.result.current.toggleSavedPanel(); });
  return view.result;
};
beforeEach(() => { h.loadSaved.mockClear(); h.drawActive = false; });

test('กดสองรายการติดกัน → ใช้รายการที่กดล่าสุด แม้คำตอบของอันแรกมาทีหลัง', async () => {
  const result = open();
  act(() => { result.current.handleLoadSaved({ id: 1 }); });
  act(() => { result.current.handleLoadSaved({ id: 2 }); });
  await act(async () => { h.replies[2](); });
  await act(async () => { h.replies[1](); });
  expect(h.loadSaved.mock.calls).toEqual([[{ id: 2 }]]);
  expect(result.current.savedPanelOpen).toBe(false);
});

test('เริ่มวาดพื้นที่ใหม่ระหว่างรอ → พื้นที่ที่บันทึกไว้ไม่มาทับรูปที่กำลังวาด', async () => {
  const result = open();
  act(() => { result.current.handleLoadSaved({ id: 1 }); });
  h.drawActive = true;
  rerender();
  await act(async () => { h.replies[1](); });
  expect(h.loadSaved).not.toHaveBeenCalled();
});

test('ปิดรายการไปก่อนคำตอบมา → แผนที่ไม่บินไปเอง', async () => {
  const result = open();
  act(() => { result.current.handleLoadSaved({ id: 1 }); });
  act(() => { result.current.setSavedPanelOpen(false); });
  await act(async () => { h.replies[1](); });
  expect(h.loadSaved).not.toHaveBeenCalled();
});
