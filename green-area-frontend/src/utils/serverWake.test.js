import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { fetchWithRetry } from './fetchRetry';
import { API_ERROR } from './apiErrors';
import { apiFetch, signedInUser } from './apiClient';
import { backendHint, inFlightCount, markServerAlive, resetBackendStatus } from './backendStatus';
import {
  API_BASE, API_COLD_START_HINT_MS, API_TIMEOUT_MS,
  WAKE_LIMIT_MS, WAKE_PAUSES_MS, WAKE_PROBE_TIMEOUT_MS,
} from '../constants';

// apiFetch = คำขอของหน้าเว็บ · fetch = ตัวถามว่าเครื่องตื่นหรือยัง และหน้าเว็บของเราเองยังเปิดได้ไหม
vi.mock('./apiClient', () => ({ apiFetch: vi.fn(), signedInUser: vi.fn() }));

const URL = `${API_BASE}/ndvi/Tak`;
const HEALTH = `${API_BASE}/health`;
const ok = { ok: true, status: 200, json: async () => ({}) };
const refused = () => Promise.reject(new TypeError('Failed to fetch'));
const hang = (_url, { signal }) => new Promise((_resolve, reject) => {
  signal.addEventListener('abort', () => reject(new DOMException('', 'AbortError')));
});
const total = WAKE_PAUSES_MS.reduce((a, b) => a + b, 0);
const tick = (ms) => vi.advanceTimersByTimeAsync(ms);
const asked = () => fetch.mock.calls.filter(([url]) => url === HEALTH).length;
let awake, internet, health;

beforeEach(() => {
  vi.useFakeTimers();
  resetBackendStatus();
  awake = false;
  internet = true;
  health = () => (awake ? Promise.resolve(ok) : refused());
  apiFetch.mockReset().mockImplementation(() => (awake ? Promise.resolve(ok) : refused()));
  signedInUser.mockReset().mockReturnValue(null);
  vi.stubGlobal('fetch', vi.fn((url, options) => {
    if (url === HEALTH) return health(url, options);
    return internet ? Promise.resolve(ok) : refused();
  }));
});

afterEach(async () => {
  await vi.runAllTimersAsync();   // ตัวถามเป็นของทั้งโมดูล ปล่อยค้างไว้จะข้ามไปเทสต์ถัดไป
  vi.useRealTimers();
  vi.unstubAllGlobals();
  resetBackendStatus();
});

describe('Render ปฏิเสธคำขอตอนเครื่องหลับ', () => {
  it('คำขอพร้อมกันห้าตัวใช้ตัวถามเดียว เว้นช่วงถามจนตื่น แล้วทุกตัวได้คำตอบ', async () => {
    const all = Promise.all([1, 2, 3, 4, 5].map(() => fetchWithRetry(URL)));
    await tick(WAKE_PAUSES_MS[0]);
    expect(asked()).toBe(1);
    await tick(WAKE_PAUSES_MS[1] - 1_000);
    expect(asked()).toBe(1);
    await tick(1_000);
    expect(asked()).toBe(2);
    expect(backendHint()).toBe('waking');
    expect(apiFetch).toHaveBeenCalledTimes(5);   // ระหว่างรอต้องไม่มีใครยิงซ้ำเอง

    awake = true;
    await tick(WAKE_PAUSES_MS[2]);
    expect((await all).every(r => r.ok)).toBe(true);
    expect(asked()).toBe(3);
    expect(apiFetch).toHaveBeenCalledTimes(10);
    expect(backendHint()).toBeNull();
  });

  it('คำขออื่นได้คำตอบก่อน → เลิกรอ ไม่ต้องถามต่อ', async () => {
    const p = fetchWithRetry(URL);
    await tick(WAKE_PAUSES_MS[0] + 2_000);
    awake = true;
    markServerAlive();
    await tick(1_000);
    expect((await p).ok).toBe(true);
    expect(asked()).toBe(1);
  });

  it('retries: 0 ก็ยังได้ยิงใหม่หลังเครื่องตื่น', async () => {
    const p = fetchWithRetry(URL, {}, { retries: 0 });
    await tick(1_000);
    awake = true;
    await tick(WAKE_PAUSES_MS[0]);
    expect((await p).ok).toBe(true);
  });

  it('เวลาที่รอไม่กินงบของคำขอ', async () => {
    const p = fetchWithRetry(URL).catch(e => e);
    await tick(total - 1_000);
    awake = true;
    apiFetch.mockImplementation(hang);   // ตื่นแล้ว แต่คำขอจริงต้องคำนวณนาน
    await tick(API_TIMEOUT_MS);
    expect(apiFetch.mock.calls[1][1].signal.aborted).toBe(false);
    await tick(2_000);
    expect((await p).kind).toBe(API_ERROR.TIMEOUT);
  });

  // ป้ายบอกผู้ใช้ว่าอาจนาน 3–5 นาที ถ้าเลิกก่อนนั้น คนที่เปิดหน้าทิ้งไว้ตามที่บอกจะกลับมาเจอข้อความล้มเหลว
  it('โดนปฏิเสธทันทีทุกครั้ง → ยังรออยู่ตอนนาทีที่ 4 แล้วเลิกภายใน 5 นาที ป้ายหาย', async () => {
    const p = fetchWithRetry(URL).catch(e => e);
    await tick(240_000);
    expect(inFlightCount()).toBe(1);
    await tick(WAKE_LIMIT_MS - 240_000);
    expect((await p).kind).toBe(API_ERROR.TIMEOUT);
    expect(apiFetch).toHaveBeenCalledTimes(1);
    expect(backendHint()).toBeNull();
  });

  it('คำขอที่มาร่วมรอทีหลังได้รอเต็มเวลา ไม่ล้มตามรอบที่ใกล้จบ', async () => {
    const first = fetchWithRetry(URL);
    await tick(240_000);
    const late = fetchWithRetry(URL);
    await tick(100_000);
    expect(inFlightCount()).toBe(2);
    awake = true;
    await tick(90_000);
    expect((await Promise.all([first, late])).every(r => r.ok)).toBe(true);
  });

  it.each([['ระหว่างพัก', WAKE_PAUSES_MS[0] + 5_000], ['ระหว่างรอคำตอบของตัวถาม', WAKE_PAUSES_MS[0] + 500]])(
    'ล็อกจอมือถือ 6 นาที%s → ปลดล็อกแล้วยังถามต่อ', async (when, ms) => {
      if (when !== 'ระหว่างพัก') health = hang;
      const p = fetchWithRetry(URL);
      await tick(ms);
      vi.setSystemTime(Date.now() + 360_000);   // นาฬิกาเดิน แต่ตัวจับเวลาของหน้าเว็บหยุด
      await tick(61_000);
      expect(inFlightCount()).toBe(1);
      health = () => Promise.resolve(ok);
      awake = true;
      await tick(90_000);
      expect((await p).ok).toBe(true);
    });

  it('ปลดล็อกจอพร้อมกับที่คำขออื่นมาร่วมรอ → ไม่บวกเวลาที่ล็อกจอซ้ำ', async () => {
    fetchWithRetry(URL).catch(() => {});
    await tick(WAKE_PAUSES_MS[0] + 5_000);
    vi.setSystemTime(Date.now() + 3_600_000);
    fetchWithRetry(URL).catch(() => {});
    await tick(WAKE_LIMIT_MS + WAKE_PROBE_TIMEOUT_MS);
    expect(inFlightCount()).toBe(0);
  });

  it('ตัวถามค้างไม่ตอบทุกครั้ง → ก็ยังเลิกตามเพดานรวม (บวกการถามครั้งสุดท้าย)', async () => {
    health = hang;
    let failed = false;
    fetchWithRetry(URL).catch(() => { failed = true; });
    await tick(WAKE_LIMIT_MS + WAKE_PROBE_TIMEOUT_MS);
    expect(failed).toBe(true);
  });

  // เบราว์เซอร์ลดความถี่ของตัวจับเวลาในแท็บที่ถูกซ่อน และมือถือหยุดเลยตอนล็อกจอ
  it('แท็บถูกซ่อน ตัวจับเวลาเดินนาทีละครั้ง → ยังถามตามนาฬิกาจริง', async () => {
    const real = globalThis.setTimeout;
    vi.stubGlobal('setTimeout', (fn, ms, ...rest) => real(fn, ms === 1_000 ? 60_000 : ms, ...rest));
    const p = fetchWithRetry(URL);
    await tick(60_000);
    expect(asked()).toBe(1);
    awake = true;
    await tick(60_000);
    expect((await p).ok).toBe(true);
  });

  it('เครื่องดับกลางการคำนวณ → ป้ายเปลี่ยนจากกำลังเตรียมข้อมูลเป็นกำลังเริ่มระบบ', async () => {
    markServerAlive();
    let drop;
    apiFetch.mockImplementationOnce(() => new Promise((_resolve, reject) => { drop = reject; }));
    const p = fetchWithRetry(URL);
    await tick(100_000);
    expect(backendHint()).toBe('working');
    drop(new TypeError('Failed to fetch'));
    await tick(WAKE_PAUSES_MS[0]);
    expect(backendHint()).toBe('waking');
    awake = true;
    await tick(WAKE_PAUSES_MS[1]);
    expect((await p).ok).toBe(true);
  });

  it('ผู้ใช้ออกจากหน้าระหว่างรอ → จบทันที แต่ยังปลุกต่อให้หน้าถัดไป', async () => {
    const controller = new AbortController();
    const p = fetchWithRetry(URL, { signal: controller.signal }).catch(e => e);
    await tick(API_COLD_START_HINT_MS);
    controller.abort();
    expect((await p).name).toBe('AbortError');
    expect(inFlightCount()).toBe(0);
    expect(apiFetch).toHaveBeenCalledTimes(1);
    await tick(WAKE_PAUSES_MS[1]);
    expect(asked()).toBe(2);
  });

  it.each([['สลับบัญชี', 'B'], ['ออกจากระบบ', null]])('%sระหว่างรอ → ไม่ส่งคำขอของคนเดิม และไม่ขึ้นข้อความ', async (_what, now) => {
    signedInUser.mockReturnValue('A');
    const p = fetchWithRetry(URL).catch(e => e);
    await tick(1_000);
    signedInUser.mockReturnValue(now);
    awake = true;
    await tick(WAKE_PAUSES_MS[0]);
    expect((await p).name).toBe('AbortError');
    expect(apiFetch).toHaveBeenCalledTimes(1);
  });

  it('ออกจากระบบตอนคำขอยังค้างอยู่ แล้วคนใหม่เข้ามา → ก็ไม่ส่งในชื่อคนใหม่', async () => {
    let drop;
    apiFetch.mockImplementationOnce(() => new Promise((_resolve, reject) => { drop = reject; }));
    signedInUser.mockReturnValue('A');
    const p = fetchWithRetry(URL).catch(e => e);
    signedInUser.mockReturnValue(null);
    drop(new TypeError('Failed to fetch'));
    await tick(1_000);
    signedInUser.mockReturnValue('B');
    awake = true;
    await tick(WAKE_PAUSES_MS[0]);
    expect((await p).name).toBe('AbortError');
    expect(apiFetch).toHaveBeenCalledTimes(1);
  });

  it('เข้าสู่ระบบระหว่างรอ → คำขอสาธารณะที่ส่งไว้ก่อนยังได้คำตอบ', async () => {
    const p = fetchWithRetry(URL);
    await tick(1_000);
    signedInUser.mockReturnValue('A');
    awake = true;
    await tick(WAKE_PAUSES_MS[0]);
    expect((await p).ok).toBe(true);
  });
});

describe('กรณีที่ต้องไม่ให้รอนาน', () => {
  const settled = async (options) => {
    const p = fetchWithRetry(URL, {}, options).catch(e => e);
    await tick(3_500);
    return p;
  };

  it('เครื่องเพิ่งตอบไป → แค่เน็ตสะดุด ลองใหม่เร็ว ๆ เหมือนเดิม', async () => {
    markServerAlive();
    expect((await settled()).kind).toBe(API_ERROR.NETWORK);
    expect(apiFetch).toHaveBeenCalledTimes(3);
    expect(fetch).not.toHaveBeenCalled();
  });

  it('เน็ตของผู้ใช้หลุด (หน้าเว็บของเราเองก็เปิดไม่ได้) → บอกในไม่กี่วินาที', async () => {
    internet = false;
    const p = fetchWithRetry(URL).catch(e => e);
    await tick(2 * WAKE_PAUSES_MS[0]);
    expect((await p).kind).toBe(API_ERROR.NETWORK);
    expect(backendHint()).toBeNull();
  });

  // มือถือที่เพิ่งปลดล็อก หรือเดินออกจากระยะ Wi-Fi
  it('เน็ตหายแค่แวบเดียว → ถามซ้ำก่อน ไม่รีบบอกว่าเน็ตเสีย', async () => {
    internet = false;
    const p = fetchWithRetry(URL);
    await tick(WAKE_PAUSES_MS[0]);
    internet = true;
    awake = true;
    await tick(WAKE_PAUSES_MS[0]);
    expect((await p).ok).toBe(true);
  });

  it('คำขอที่ยิงซ้ำไม่ได้ (บันทึก ลบ)', async () => {
    expect((await settled({ retryOnError: false })).kind).toBe(API_ERROR.NETWORK);
    expect(apiFetch).toHaveBeenCalledTimes(1);
    expect(fetch).not.toHaveBeenCalled();
  });
});
