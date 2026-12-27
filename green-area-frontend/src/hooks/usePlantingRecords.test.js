import { act, renderHook } from '@testing-library/react';
import { usePlantingRecords } from './usePlantingRecords';
import { API_ERROR, ApiError, createAbortError } from '../utils/apiErrors';
import { fetchWithRetry } from '../utils/fetchRetry';
import { pushError, pushInfo } from '../utils/toast';

vi.mock('../utils/fetchRetry', () => ({ fetchWithRetry: vi.fn() }));
vi.mock('../utils/toast', () => ({ pushError: vi.fn(), pushInfo: vi.fn() }));

const ok = (json) => ({ ok: true, status: 200, json: async () => json });
const refused = (status, detail) => ({ ok: false, status, json: async () => ({ detail }) });
const row = (id, province = 'Nan') => ({ id, province, species: 'พะยูง', quantity: 5, mine: true });
const PAYLOAD = { province: 'Nan', species: 'พะยูง', quantity: 5 };

// ทุกคำขอค้างไว้ให้เทสต์ตอบเอง ตามลำดับที่ยิง · ยกเลิกแล้วโยน AbortError เหมือนตัวจริง
let calls;
beforeEach(() => {
  vi.clearAllMocks();
  vi.spyOn(console, 'error').mockImplementation(() => {});
  calls = [];
  fetchWithRetry.mockImplementation((url, options = {}, config) => new Promise((resolve, reject) => {
    calls.push({ url, options, config, resolve, reject });
    options.signal?.addEventListener('abort', () => reject(createAbortError()));
  }));
});

const mount = () => renderHook(() => usePlantingRecords());
const answer = (i, value) => act(async () => { calls[i].resolve(value); });
const loaded = async (records = [row(1)]) => {
  const view = mount();
  act(() => { view.result.current.load('Nan'); });
  await answer(0, ok({ data: records, total: records.length }));
  return view;
};

test('โหลดรายการของจังหวัดที่ขอ', async () => {
  const { result } = mount();
  expect(result.current.records).toBeNull();
  act(() => { result.current.load('Bangkok Metropolis'); });
  expect(calls[0].url).toMatch(/\/planting-records\?province=Bangkok%20Metropolis$/);
  expect(result.current.loading).toBe(true);
  await answer(0, ok({ data: [row(1)], total: 350 }));
  expect(result.current).toMatchObject({ province: 'Bangkok Metropolis', records: [row(1)], total: 350, loading: false, error: null });
});

test('เปลี่ยนจังหวัดระหว่างรอ → คำตอบเก่าไม่ขึ้นใต้จังหวัดใหม่ และไม่มีข้อความเตือน', async () => {
  const { result } = mount();
  act(() => { result.current.load('Nan'); });
  act(() => { result.current.load('Phuket'); });
  expect(calls[0].options.signal.aborted).toBe(true);
  await answer(0, ok({ data: [row(1)], total: 1 }));
  expect(result.current).toMatchObject({ province: 'Phuket', records: null, loading: true, error: null });
  await answer(1, ok({ data: [], total: 0 }));
  expect(result.current).toMatchObject({ province: 'Phuket', records: [], loading: false });
  expect(pushError).not.toHaveBeenCalled();
});

test('เปลี่ยนจังหวัดแล้วรายการเดิมหายทันที แต่โหลดจังหวัดเดิมซ้ำยังเห็นรายการอยู่', async () => {
  const { result } = await loaded();
  act(() => { result.current.load('Nan'); });
  expect(result.current.records).toEqual([row(1)]);
  act(() => { result.current.load('Phuket'); });
  expect(result.current.records).toBeNull();
});

test('โหลดไม่สำเร็จ → มีเหตุผลค้างไว้ และไม่กลายเป็นรายการว่าง', async () => {
  const { result } = mount();
  act(() => { result.current.load('Nan'); });
  await act(async () => { calls[0].reject(new ApiError(API_ERROR.SERVER, 'HTTP 500', { status: 500 })); });
  expect(result.current).toMatchObject({ records: null, loading: false });
  expect(result.current.error).toMatch(/^โหลดประวัติการปลูกไม่สำเร็จ/);
  act(() => { result.current.load('Nan'); });
  expect(result.current.error).toBeNull();
});

test('บันทึกสำเร็จ → ขึ้นบนสุด นับเพิ่ม และไม่ยิงซ้ำเอง', async () => {
  const { result } = await loaded();
  let saved;
  act(() => { saved = result.current.save(PAYLOAD); });
  expect(result.current.saving).toBe(true);
  expect(calls[1].options.method).toBe('POST');
  expect(JSON.parse(calls[1].options.body)).toEqual(PAYLOAD);
  expect(calls[1].config).toEqual({ retryOnError: false });
  await answer(1, ok(row(2)));
  expect(await saved).toEqual({ ok: true });
  expect(result.current).toMatchObject({ records: [row(2), row(1)], total: 2, saving: false });
  expect(pushInfo).toHaveBeenCalledOnce();
  expect(calls).toHaveLength(2);
});

test('แตะปุ่มบันทึกสองครั้งติดกัน → ส่งครั้งเดียว', async () => {
  const { result } = await loaded();
  act(() => { result.current.save(PAYLOAD); result.current.save(PAYLOAD); });
  expect(calls).toHaveLength(2);
});

test('เปลี่ยนจังหวัดระหว่างบันทึก → รายการไม่ไปโผล่ใต้จังหวัดใหม่', async () => {
  const { result } = await loaded();
  act(() => { result.current.save(PAYLOAD); });
  act(() => { result.current.load('Phuket'); });
  await answer(2, ok({ data: [], total: 0 }));
  await answer(1, ok(row(2)));
  expect(result.current).toMatchObject({ province: 'Phuket', records: [], total: 0 });
  expect(pushInfo).toHaveBeenCalledOnce();
});

test('บันทึกเสร็จระหว่างที่รายการยังโหลดอยู่ → โหลดใหม่ ไม่ให้คำตอบเก่าทับรายการหาย', async () => {
  const { result } = mount();
  act(() => { result.current.load('Nan'); });
  act(() => { result.current.save(PAYLOAD); });
  await answer(1, ok(row(2)));
  expect(calls[0].options.signal.aborted).toBe(true);
  await answer(2, ok({ data: [row(2), row(1)], total: 2 }));
  expect(result.current.records).toEqual([row(2), row(1)]);
});

test('โหลดใหม่ระหว่างบันทึกแล้วได้รายการนี้มาก่อน → ไม่ขึ้นซ้ำสองแถว', async () => {
  const { result } = await loaded();
  act(() => { result.current.save(PAYLOAD); });
  act(() => { result.current.load('Nan'); });   // สลับแท็บไปกลับ
  await answer(2, ok({ data: [row(2), row(1)], total: 2 }));
  await answer(1, ok(row(2)));
  expect(result.current).toMatchObject({ records: [row(2), row(1)], total: 2 });
});

test('เซิร์ฟเวอร์รุ่นเก่ายังไม่มีหน้านี้ → ข้อความไทย ไม่ใช่ Not Found', async () => {
  const { result } = mount();
  act(() => { result.current.load('Nan'); });
  await answer(0, refused(404, 'Not Found'));
  expect(result.current.error).toBe('โหลดประวัติการปลูกไม่สำเร็จ — ลองอีกครั้ง');
});

test('ฟอร์มที่กรอกค้างอยู่กับ hook ไม่หายตอนโหลดหรือเปลี่ยนจังหวัด', async () => {
  const { result } = await loaded();
  const draft = { province: 'Nan', spot: { lat: 18.1, lng: 100.5 }, values: { species: 'สัก' }, error: null };
  act(() => { result.current.setDraft(draft); });
  act(() => { result.current.load('Phuket'); });
  expect(result.current.draft).toBe(draft);
});

test('ระบบไม่รับข้อมูล → คืนเหตุผลให้ฟอร์ม รายการไม่เปลี่ยน', async () => {
  const { result } = await loaded();
  let saved;
  act(() => { saved = result.current.save(PAYLOAD); });
  await answer(1, refused(422, 'ตำแหน่งอยู่นอกจังหวัดน่าน'));
  expect(await saved).toEqual({ ok: false, message: 'ตำแหน่งอยู่นอกจังหวัดน่าน' });
  expect(pushError).toHaveBeenCalledWith('ตำแหน่งอยู่นอกจังหวัดน่าน');
  expect(result.current).toMatchObject({ records: [row(1)], saving: false });
  expect(calls).toHaveLength(2);
});

// คำขอที่ขาดกลางทางอาจถูกบันทึกแล้ว ถ้าบอกว่าไม่สำเร็จ ผู้ใช้จะกดซ้ำแล้วได้สองรายการ
test.each([API_ERROR.TIMEOUT, API_ERROR.NETWORK, API_ERROR.SERVER])(
  'บันทึกแล้วการเชื่อมต่อขัดข้อง (%s) → ไม่บอกว่าไม่สำเร็จ และโหลดประวัติมาให้ดู', async (kind) => {
    const { result } = await loaded();
    let saved;
    act(() => { saved = result.current.save(PAYLOAD); });
    await act(async () => { calls[1].reject(new ApiError(kind, 'x')); });
    const { ok: done, message } = await saved;
    expect(done).toBe(false);
    expect(message).toMatch(/^ยังไม่แน่ใจว่าบันทึกแล้วหรือไม่/);
    expect(calls).toHaveLength(3);
    await answer(2, ok({ data: [row(2), row(1)], total: 2 }));
    expect(result.current.records).toEqual([row(2), row(1)]);
  });

test('ออกจากระบบระหว่างบันทึก → เงียบ', async () => {
  const { result } = await loaded();
  act(() => { result.current.save(PAYLOAD); });
  await act(async () => { calls[1].reject(createAbortError()); });
  expect(pushError).not.toHaveBeenCalled();
  expect(result.current.saving).toBe(false);
});

test.each([[ok({}), 'ลบบันทึกการปลูกแล้ว'], [refused(404, 'ไม่พบ'), 'รายการนี้ถูกลบไปก่อนแล้ว']])(
  'ลบแล้วรายการหายจากประวัติ (%#)', async (reply, text) => {
    const { result } = await loaded([row(2), row(1)]);
    act(() => { result.current.remove(2); });
    expect(calls[1].url).toMatch(/\/planting-records\/2$/);
    expect(calls[1].options.method).toBe('DELETE');
    expect(calls[1].config).toEqual({ retryOnError: false });
    await answer(1, reply);
    expect(result.current).toMatchObject({ records: [row(1)], total: 1 });
    expect(pushInfo).toHaveBeenCalledWith(text);
  });

test('ลบขณะที่แสดงไม่ครบ → ดึงรายการถัดไปขึ้นมาแทน', async () => {
  const { result } = mount();
  act(() => { result.current.load('Nan'); });
  await answer(0, ok({ data: [row(2)], total: 3 }));
  let removed;
  act(() => { removed = result.current.remove(2); });
  await answer(1, ok({}));
  expect(await removed).toBe(true);
  expect(calls).toHaveLength(3);
  await answer(2, ok({ data: [row(1)], total: 2 }));
  expect(result.current).toMatchObject({ records: [row(1)], total: 2 });
});

test('ลบไม่ได้เพราะไม่มีสิทธิ์ → รายการยังอยู่ พร้อมเหตุผล', async () => {
  const { result } = await loaded();
  let removed;
  act(() => { removed = result.current.remove(1); });
  await answer(1, refused(403, 'ลบได้เฉพาะรายการที่คุณบันทึกเอง'));
  expect(await removed).toBe(false);
  expect(result.current.records).toEqual([row(1)]);
  expect(pushError).toHaveBeenCalledWith('ลบได้เฉพาะรายการที่คุณบันทึกเอง');
});
