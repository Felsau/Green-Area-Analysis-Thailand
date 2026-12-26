import { afterEach, beforeEach, describe, expect, test, vi } from 'vitest';
import { API_BASE } from '../constants';
import { apiFetch, setApiAuthToken, setApiTokenRefresher, signedInUser } from './apiClient';

beforeEach(() => {
  vi.stubGlobal('fetch', vi.fn(() => Promise.resolve({ ok: true })));
});

afterEach(() => {
  setApiAuthToken(null);
  vi.unstubAllGlobals();
});

describe('apiFetch — แนบ access token เฉพาะ request ไปแบ็กเอนด์ของเราเอง (API_BASE)', () => {
  test('ไม่มี token → ไม่แนบ Authorization', async () => {
    await apiFetch(`${API_BASE}/analysis/ranking`);
    const [, options] = fetch.mock.calls[0];
    expect(options?.headers?.Authorization).toBeUndefined();
  });

  test('มี token + URL เป็น API_BASE → แนบ Authorization', async () => {
    setApiAuthToken('secret-token');
    await apiFetch(`${API_BASE}/account/me`);
    const [, options] = fetch.mock.calls[0];
    expect(options.headers.Authorization).toBe('Bearer secret-token');
  });

  test('มี token แต่ URL เป็นโดเมนอื่น → ไม่แนบ Authorization (กัน token หลุดไปที่อื่น)', async () => {
    setApiAuthToken('secret-token');
    await apiFetch('https://tile.example.com/x/y/z.png');
    const [, options] = fetch.mock.calls[0];
    expect(options?.headers?.Authorization).toBeUndefined();
  });

  test('เก็บ headers ที่ส่งมาเดิมไว้ครบ ไม่ทับของเดิม', async () => {
    setApiAuthToken('secret-token');
    await apiFetch(`${API_BASE}/account/me`, { headers: { 'Content-Type': 'application/json' } });
    const [, options] = fetch.mock.calls[0];
    expect(options.headers['Content-Type']).toBe('application/json');
    expect(options.headers.Authorization).toBe('Bearer secret-token');
  });

  test('sign out (token = null) → หยุดแนบ Authorization ต่อจากนี้', async () => {
    setApiAuthToken('secret-token');
    setApiAuthToken(null);
    await apiFetch(`${API_BASE}/account/me`);
    const [, options] = fetch.mock.calls[0];
    expect(options?.headers?.Authorization).toBeUndefined();
  });
});

// D7: เดิมเช็คแค่ url.startsWith(API_BASE) → URL ที่ขึ้นต้นด้วยข้อความเดียวกันแต่เป็นคนละ
// origin (เช่น https://<โดเมน backend>.evil.com) ได้ token ไปด้วย · ต้องเทียบ origin
describe('apiFetch — เทียบ origin ของ URL กับ API_BASE', () => {
  test('โดเมนหน้าตาคล้าย (API_BASE + ".evil.com") → ไม่แนบ Authorization', async () => {
    setApiAuthToken('secret-token');
    await apiFetch(`${API_BASE}.evil.com/account/me`);
    const [, options] = fetch.mock.calls[0];
    expect(options?.headers?.Authorization).toBeUndefined();
  });

  test('API_BASE + "@evil.com" (origin จริงคือ evil.com) → ไม่แนบ Authorization', async () => {
    setApiAuthToken('secret-token');
    await apiFetch(`${API_BASE}@evil.com/account/me`);
    const [, options] = fetch.mock.calls[0];
    expect(options?.headers?.Authorization).toBeUndefined();
  });

  test('URL ที่แปลงไม่ได้ → ไม่แนบ Authorization', async () => {
    setApiAuthToken('secret-token');
    await apiFetch('not a url');
    const [, options] = fetch.mock.calls[0];
    expect(options?.headers?.Authorization).toBeUndefined();
  });

  test('origin เดียวกับ API_BASE → แนบ Authorization', async () => {
    setApiAuthToken('secret-token');
    await apiFetch(`${new URL(API_BASE).origin}/recommend/Tak?year=2025`);
    const [, options] = fetch.mock.calls[0];
    expect(options.headers.Authorization).toBe('Bearer secret-token');
  });
});

// 25 ธ.ค. 2569 ทุกคำขอของผู้ทดสอบได้ 401 ทั้งที่เข้าสู่ระบบอยู่ หน้าเว็บไม่ลองซ้ำและไม่บอกอะไร
test('signedInUser บอกว่าใครเข้าสู่ระบบอยู่ และเป็น null เมื่อออกแล้ว', () => {
  const token = (sub) => `h.${btoa(JSON.stringify({ sub }))}.s`;
  expect(signedInUser()).toBeNull();
  setApiAuthToken(token('A'));
  expect(signedInUser()).toBe('A');
  setApiAuthToken(token('B'));
  expect(signedInUser()).toBe('B');
  setApiAuthToken(null);
  expect(signedInUser()).toBeNull();
});

describe('apiFetch — เซิร์ฟเวอร์ตอบ 401', () => {
  const jwt = (ageSeconds, name) =>
    `${name}.${btoa(JSON.stringify({ iat: Math.floor(Date.now() / 1000) - ageSeconds }))}.sig`;
  const HOUR = 3600;
  const tokensSent = () => fetch.mock.calls.map(([, o]) => o.headers.Authorization.replace('Bearer ', ''));
  const acceptOnly = (token) => vi.stubGlobal('fetch', vi.fn(async (_url, o) =>
    ({ status: o.headers.Authorization === `Bearer ${token}` ? 200 : 401 })));
  const settled = async (promise) => { await vi.runAllTimersAsync(); return promise; };

  beforeEach(() => vi.useFakeTimers());
  afterEach(() => { setApiTokenRefresher(null); vi.useRealTimers(); });

  test('token ออกมานานแล้ว → ต่ออายุแล้วยิงซ้ำด้วยตัวใหม่', async () => {
    const [old, fresh] = [jwt(HOUR, 'old'), jwt(0, 'fresh')];
    acceptOnly(fresh);
    const refresher = vi.fn(async () => fresh);
    setApiAuthToken(old);
    setApiTokenRefresher(refresher);

    const res = await settled(apiFetch(`${API_BASE}/ndvi/Tak`));
    expect(res.status).toBe(200);
    expect(refresher).toHaveBeenCalledTimes(1);
    expect(tokensSent()).toEqual([old, fresh]);
  });

  test('หลายคำขอโดน 401 พร้อมกัน → ต่ออายุครั้งเดียว', async () => {
    const fresh = jwt(0, 'fresh');
    acceptOnly(fresh);
    const refresher = vi.fn(async () => fresh);
    setApiAuthToken(jwt(HOUR, 'old'));
    setApiTokenRefresher(refresher);

    const all = await settled(Promise.all([1, 2, 3, 4, 5].map(i => apiFetch(`${API_BASE}/x/${i}`))));
    expect(all.map(r => r.status)).toEqual([200, 200, 200, 200, 200]);
    expect(refresher).toHaveBeenCalledTimes(1);
  });

  // ถ้านาฬิกาเซิร์ฟเวอร์ช้า token ที่ออกทีหลังจะยิ่งใช้ได้ช้าลง ขอใหม่เรื่อย ๆ จะไม่มีวันผ่าน
  test('token เพิ่งออก → ไม่ขอใหม่ รอสั้น ๆ แล้วยิงซ้ำด้วยตัวเดิม', async () => {
    const token = jwt(20, 'just-issued');
    let calls = 0;
    vi.stubGlobal('fetch', vi.fn(async () => ({ status: ++calls === 1 ? 401 : 200 })));
    const refresher = vi.fn();
    setApiAuthToken(token);
    setApiTokenRefresher(refresher);

    const res = await settled(apiFetch(`${API_BASE}/ndvi/Tak`));
    expect(res.status).toBe(200);
    expect(refresher).not.toHaveBeenCalled();
    expect(tokensSent()).toEqual([token, token]);
  });

  test('ต่ออายุแล้วยังโดน 401 → คืน 401 ไม่วนซ้ำ', async () => {
    acceptOnly('nothing');
    setApiAuthToken(jwt(HOUR, 'old'));
    setApiTokenRefresher(async () => jwt(0, 'fresh'));

    const res = await settled(apiFetch(`${API_BASE}/ndvi/Tak`));
    expect(res.status).toBe(401);
    expect(fetch).toHaveBeenCalledTimes(2);
  });

  test.each([
    ['ต่ออายุไม่ได้ (เซสชันถูกยกเลิก)', async () => null],
    ['การต่ออายุพัง', async () => { throw new Error('offline'); }],
  ])('%s → คืน 401 เดิม', async (_name, refresher) => {
    acceptOnly('nothing');
    setApiAuthToken(jwt(HOUR, 'old'));
    setApiTokenRefresher(refresher);

    const res = await settled(apiFetch(`${API_BASE}/ndvi/Tak`));
    expect(res.status).toBe(401);
    expect(fetch).toHaveBeenCalledTimes(1);
  });

  test('token ถูกเปลี่ยนไปแล้วระหว่างรอคำตอบ → ใช้ตัวปัจจุบัน ไม่ต่ออายุซ้ำ', async () => {
    const [old, current] = [jwt(HOUR, 'old'), jwt(0, 'current')];
    vi.stubGlobal('fetch', vi.fn(async (_url, o) => {
      setApiAuthToken(current);
      return { status: o.headers.Authorization === `Bearer ${current}` ? 200 : 401 };
    }));
    const refresher = vi.fn();
    setApiAuthToken(old);
    setApiTokenRefresher(refresher);

    const res = await settled(apiFetch(`${API_BASE}/ndvi/Tak`));
    expect(res.status).toBe(200);
    expect(refresher).not.toHaveBeenCalled();
  });

  // เครื่องผู้ใช้เดินเร็ว 10 นาที token ที่เพิ่งได้ก็ดูเก่า ถ้าดูแต่อายุจะขอใหม่วนไม่จบ
  test('เพิ่งต่ออายุไป → ไม่ต่ออายุซ้ำแม้ token จะดูเก่า', async () => {
    acceptOnly('nothing');
    const refresher = vi.fn(async () => {
      const token = jwt(600, 'renewed');
      setApiAuthToken(token);
      return token;
    });
    setApiAuthToken(jwt(600, 'first'));
    setApiTokenRefresher(refresher);

    for (let i = 0; i < 5; i++) await settled(apiFetch(`${API_BASE}/account/me`));
    expect(refresher).toHaveBeenCalledTimes(1);
  });

  test('ต่ออายุเสร็จช้ากว่าที่รอไหว → ครั้งถัดไปก็ไม่ขอซ้ำ', async () => {
    acceptOnly('nothing');
    const refresher = vi.fn(() => new Promise(resolve => setTimeout(() => {
      const token = jwt(600, 'late');
      setApiAuthToken(token);
      resolve(token);
    }, 25_000)));
    setApiAuthToken(jwt(600, 'first'));
    setApiTokenRefresher(refresher);

    for (let i = 0; i < 3; i++) await settled(apiFetch(`${API_BASE}/account/me`));
    expect(refresher).toHaveBeenCalledTimes(1);
  });

  // เปิดสองแท็บแล้วต่ออายุพร้อมกัน แท็บที่ช้ากว่าได้ null แต่ token ใหม่มาถึงทาง onAuthStateChange แล้ว
  test('ต่ออายุได้ null แต่มี token ใหม่มาแล้ว → ใช้ตัวใหม่', async () => {
    const [old, fresh] = [jwt(HOUR, 'old'), jwt(0, 'fresh')];
    acceptOnly(fresh);
    setApiAuthToken(old);
    setApiTokenRefresher(async () => { setApiAuthToken(fresh); return null; });

    const res = await settled(apiFetch(`${API_BASE}/ndvi/Tak`));
    expect(res.status).toBe(200);
    expect(tokensSent()).toEqual([old, fresh]);
  });

  test('ผู้เรียกยกเลิกระหว่างรอต่ออายุ → หยุดทันที', async () => {
    acceptOnly('nothing');
    setApiAuthToken(jwt(HOUR, 'old'));
    setApiTokenRefresher(() => new Promise(() => {}));
    const controller = new AbortController();
    const request = apiFetch(`${API_BASE}/ndvi/Tak`, { signal: controller.signal });
    const stopped = expect(request).rejects.toMatchObject({ name: 'AbortError' });
    await vi.advanceTimersByTimeAsync(100);
    controller.abort();
    await stopped;
    await vi.runAllTimersAsync();  // ปล่อยให้การต่ออายุที่ค้างหมดเวลา ไม่ให้ค้างไปถึงเทสต์ถัดไป
  });

  test('การต่ออายุค้าง → เลิกรอเองแล้วคืน 401', async () => {
    acceptOnly('nothing');
    setApiAuthToken(jwt(HOUR, 'old'));
    setApiTokenRefresher(() => new Promise(() => {}));

    const res = await settled(apiFetch(`${API_BASE}/ndvi/Tak`));
    expect(res.status).toBe(401);
    expect(fetch).toHaveBeenCalledTimes(1);
  });

  const jwtOf = (sub) => `x.${btoa(JSON.stringify({ iat: Math.floor(Date.now() / 1000) - HOUR, sub }))}.sig`;
  test.each([
    ['สลับบัญชี', () => jwtOf('user-b')],
    ['ออกจากระบบ', () => null],
  ])('%sระหว่างรอคำตอบ → ไม่ส่งคำขอของคนเดิมซ้ำ', async (_name, next) => {
    vi.stubGlobal('fetch', vi.fn(async () => { setApiAuthToken(next()); return { status: 401 }; }));
    setApiAuthToken(jwtOf('user-a'));
    setApiTokenRefresher(vi.fn());

    const res = await settled(apiFetch(`${API_BASE}/saved-areas`, { method: 'POST' }));
    expect(res.status).toBe(401);
    expect(fetch).toHaveBeenCalledTimes(1);
  });

  test('401 จากโดเมนอื่น → ไม่ยุ่ง', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => ({ status: 401 })));
    const refresher = vi.fn();
    setApiAuthToken(jwt(HOUR, 'old'));
    setApiTokenRefresher(refresher);

    await settled(apiFetch('https://tile.example.com/x.png'));
    expect(fetch).toHaveBeenCalledTimes(1);
    expect(refresher).not.toHaveBeenCalled();
  });
});
