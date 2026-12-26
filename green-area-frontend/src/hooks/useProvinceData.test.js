import { renderHook, act, waitFor } from '@testing-library/react';
import { useProvinceData } from './useProvinceData';
import { LATEST_FULL_YEAR } from '../constants';
import { API_ERROR, ApiError } from '../utils/apiErrors';
import { fetchWithRetry } from '../utils/fetchRetry';
import { pushError } from '../utils/toast';

// fetchWithRetry is the only network dependency — mock it so we control timing
// and assert the abort/last-click-wins behaviour without a real backend.
// (vi.mock is hoisted above the imports above, so they receive the mocks.)
vi.mock('../utils/fetchRetry', () => ({ fetchWithRetry: vi.fn() }));
vi.mock('../utils/toast', () => ({ pushError: vi.fn() }));

const okJson = (body) => ({ ok: true, json: async () => body });

beforeEach(() => {
  fetchWithRetry.mockReset();
  pushError.mockReset();
});

test('fetchNDVI populates stats and updates the ndvi cache', async () => {
  fetchWithRetry.mockResolvedValue(okJson({ ndvi_mean: 0.5, monthly: [], lst_mean: 30 }));
  const setNdviCache = vi.fn();
  const { result } = renderHook(() => useProvinceData({ setNdviCache }));

  await act(async () => { await result.current.fetchNDVI('Chiang Mai'); });

  expect(result.current.ndviStats).toEqual(expect.objectContaining({ ndvi_mean: 0.5 }));
  expect(result.current.lstStats).toEqual(expect.objectContaining({ lst_mean: 30 }));
  expect(result.current.ndviLoading).toBe(false);
  // cache is updated via a functional setter — apply it to verify the value
  const updater = setNdviCache.mock.calls.at(-1)[0];
  expect(updater({})).toEqual({ 'Chiang Mai': 0.5 });
});

test('a newer fetch supersedes an older one (last-click-wins)', async () => {
  // Province A never resolves on its own — it only rejects when its signal is
  // aborted. Province B resolves immediately. Starting B must abort A so a slow
  // A response can never overwrite the panel after B was picked.
  fetchWithRetry.mockImplementation((url, opts) => {
    if (url.includes('ProvinceA')) {
      return new Promise((_resolve, reject) => {
        opts?.signal?.addEventListener('abort', () =>
          reject(Object.assign(new Error('Aborted'), { name: 'AbortError' })));
      });
    }
    return Promise.resolve(okJson({ ndvi_mean: 0.8, monthly: [], lst_mean: 25 }));
  });
  const setNdviCache = vi.fn();
  const { result } = renderHook(() => useProvinceData({ setNdviCache }));

  await act(async () => {
    result.current.fetchNDVI('ProvinceA');        // in-flight, will be superseded
    await result.current.fetchNDVI('ProvinceB');  // aborts A, then resolves
  });

  await waitFor(() =>
    expect(result.current.ndviStats).toEqual(expect.objectContaining({ ndvi_mean: 0.8 })));
  // the superseded (aborted) request must not surface an error toast
  expect(pushError).not.toHaveBeenCalled();
});

// The panel used to ignore the year selector entirely: no ?year= went out, so
// the backend always answered for the current year. These pin the wiring.
test('fetchNDVI asks every endpoint for the year it was given', async () => {
  fetchWithRetry.mockResolvedValue(okJson({ ndvi_mean: 0.42, monthly: [], lst_mean: 28 }));
  const { result } = renderHook(() => useProvinceData({ setNdviCache: vi.fn() }));

  await act(async () => { await result.current.fetchNDVI('Bangkok Metropolis', 2021); });

  const urls = fetchWithRetry.mock.calls.map(([url]) => url);
  expect(urls).toHaveLength(5);
  urls.forEach(url => expect(url).toContain('year=2021'));
  // the monthly variants must keep their path segment, not lose it to the query
  expect(urls.some(u => u.includes('/ndvi/Bangkok%20Metropolis/monthly?year=2021'))).toBe(true);
  expect(urls.some(u => u.includes('/lst/Bangkok%20Metropolis/monthly?year=2021'))).toBe(true);
  // the urban subset feeds the panel's headline m²/person, so it has to follow
  // the same year as everything else — a stale year here is invisible on screen
  expect(urls.some(u => u.includes('/analysis/urban-subset/Bangkok%20Metropolis?year=2021'))).toBe(true);
});

// The urban call is deliberately outside the Promise.all: provinces without a
// cached urban row make the backend compute it through GEE, which is far slower
// than the four cached lookups. Awaiting it would hold the whole panel on the
// spinner for a number that is not the first thing anyone reads.
test('a failing urban-subset lookup still leaves the rest of the panel filled', async () => {
  fetchWithRetry.mockImplementation((url) => (
    url.includes('/analysis/urban-subset/')
      ? Promise.reject(new Error('GEE timeout'))
      : Promise.resolve(okJson({ ndvi_mean: 0.42, monthly: [], lst_mean: 28 }))
  ));
  const { result } = renderHook(() => useProvinceData({ setNdviCache: vi.fn() }));

  await act(async () => { await result.current.fetchNDVI('Bangkok Metropolis', 2021); });

  await waitFor(() =>
    expect(result.current.ndviStats).toEqual(expect.objectContaining({ ndvi_mean: 0.42 })));
  expect(result.current.urbanStats).toBeNull();
  expect(result.current.ndviLoading).toBe(false);
});

// urbanStatus แยกจาก urbanStats เพราะ `urbanStats === null` เป็นจริงทั้งตอนกำลังโหลด
// และตอนโหลดไม่สำเร็จ — UI ที่อ่านแค่ตัวข้อมูลจึงโชว์ "กำลังดึง…" ค้างตลอดกาลหลังคำขอล้ม
describe('urbanStatus', () => {
  test('เริ่มที่ idle ก่อนมีคำขอ', () => {
    const { result } = renderHook(() => useProvinceData({ setNdviCache: vi.fn() }));
    expect(result.current.urbanStatus).toBe('idle');
  });

  test('สำเร็จ → ready พร้อมข้อมูล', async () => {
    fetchWithRetry.mockImplementation((url) => Promise.resolve(okJson(
      url.includes('/analysis/urban-subset/')
        ? { m2_per_person_urban: 38.2, population_urban: 1_200_000 }
        : { ndvi_mean: 0.42, monthly: [], lst_mean: 28 }
    )));
    const { result } = renderHook(() => useProvinceData({ setNdviCache: vi.fn() }));

    await act(async () => { await result.current.fetchNDVI('Samut Prakan', 2021); });

    await waitFor(() => expect(result.current.urbanStatus).toBe('ready'));
    expect(result.current.urbanStats.m2_per_person_urban).toBe(38.2);
  });

  test('คำขอ reject → error ไม่ค้างที่ loading', async () => {
    fetchWithRetry.mockImplementation((url) => (
      url.includes('/analysis/urban-subset/')
        ? Promise.reject(new Error('GEE timeout'))
        : Promise.resolve(okJson({ ndvi_mean: 0.42, monthly: [], lst_mean: 28 }))
    ));
    const { result } = renderHook(() => useProvinceData({ setNdviCache: vi.fn() }));

    await act(async () => { await result.current.fetchNDVI('Samut Prakan', 2021); });

    await waitFor(() => expect(result.current.urbanStatus).toBe('error'));
    expect(result.current.urbanStats).toBeNull();
  });

  // urban.py คืน 404 เมื่อปีนั้นไม่มีภาพ S2 และ 422/503 เมื่อ GEE/WorldPop ไม่พร้อม
  test('ตอบกลับไม่ ok (404/422) → error ไม่ค้างที่ loading', async () => {
    fetchWithRetry.mockImplementation((url) => Promise.resolve(
      url.includes('/analysis/urban-subset/')
        ? { ok: false, status: 422, json: async () => ({ detail: 'ไม่มีภาพ' }) }
        : okJson({ ndvi_mean: 0.42, monthly: [], lst_mean: 28 })
    ));
    const { result } = renderHook(() => useProvinceData({ setNdviCache: vi.fn() }));

    await act(async () => { await result.current.fetchNDVI('Samut Prakan', 2021); });

    await waitFor(() => expect(result.current.urbanStatus).toBe('error'));
  });

  test('resetProvince คืนสถานะเป็น idle', async () => {
    fetchWithRetry.mockResolvedValue(okJson({ ndvi_mean: 0.42, monthly: [], lst_mean: 28 }));
    const { result } = renderHook(() => useProvinceData({ setNdviCache: vi.fn() }));

    await act(async () => { await result.current.fetchNDVI('Samut Prakan', 2021); });
    await act(async () => { result.current.resetProvince(); });

    expect(result.current.urbanStatus).toBe('idle');
    expect(result.current.urbanStats).toBeNull();
  });

  // คำขอ urban อยู่นอก Promise.all จึงค้างข้ามการเลือกจังหวัดรอบถัดไปได้
  test('ผลของจังหวัดที่ถูกแทนที่แล้วไม่มาทับสถานะของจังหวัดใหม่', async () => {
    let releaseA;
    fetchWithRetry.mockImplementation((url, opts) => {
      if (url.includes('ProvinceA') && url.includes('/analysis/urban-subset/')) {
        // ค้างไว้ แล้วปล่อยให้ "สำเร็จ" ทีหลัง โดยไม่สนใจ abort signal เลย —
        // เคสที่แย่ที่สุด: response มาถึงหลังผู้ใช้เปลี่ยนจังหวัดไปแล้ว
        return new Promise(resolve => {
          releaseA = () => resolve(okJson({ m2_per_person_urban: 999 }));
        });
      }
      if (url.includes('ProvinceA')) {
        return new Promise((_r, reject) => {
          opts?.signal?.addEventListener('abort', () =>
            reject(Object.assign(new Error('Aborted'), { name: 'AbortError' })));
        });
      }
      return Promise.resolve(okJson({ ndvi_mean: 0.8, monthly: [], lst_mean: 25 }));
    });
    const { result } = renderHook(() => useProvinceData({ setNdviCache: vi.fn() }));

    await act(async () => {
      result.current.fetchNDVI('ProvinceA');
      await result.current.fetchNDVI('ProvinceB');
    });
    await act(async () => { releaseA(); });

    // ProvinceB ตอบกลับ urban เป็น ndvi payload (mock เดียวกัน) → ready ของ B
    // สิ่งที่ต้องไม่เกิดคือค่า 999 ของ A มาโผล่
    expect(result.current.urbanStats?.m2_per_person_urban).not.toBe(999);
  });
});

test('fetchNDVI defaults to the latest full year when none is passed', async () => {
  fetchWithRetry.mockResolvedValue(okJson({ ndvi_mean: 0.5, monthly: [], lst_mean: 30 }));
  const { result } = renderHook(() => useProvinceData({ setNdviCache: vi.fn() }));

  await act(async () => { await result.current.fetchNDVI('Chiang Mai'); });

  fetchWithRetry.mock.calls.forEach(([url]) =>
    expect(url).toContain(`year=${LATEST_FULL_YEAR}`));
});

test('an older year never writes into the choropleth cache', async () => {
  // ndviCache holds one newest-year value per province and colours the national
  // map. Letting a 2021 lookup write into it would leave one province drawn on a
  // different year from every other — a silently wrong map.
  fetchWithRetry.mockResolvedValue(okJson({ ndvi_mean: 0.31, monthly: [], lst_mean: 29 }));
  const setNdviCache = vi.fn();
  const { result } = renderHook(() => useProvinceData({ setNdviCache }));

  await act(async () => { await result.current.fetchNDVI('Bangkok Metropolis', 2021); });

  expect(result.current.ndviStats).toEqual(expect.objectContaining({ ndvi_mean: 0.31 }));
  expect(setNdviCache).not.toHaveBeenCalled();
});

test('an HTTP error surfaces a toast and leaves stats null', async () => {
  fetchWithRetry.mockResolvedValue({ ok: false, status: 500, json: async () => ({}) });
  const { result } = renderHook(() => useProvinceData({ setNdviCache: vi.fn() }));

  await act(async () => { await result.current.fetchNDVI('Krabi'); });

  expect(result.current.ndviStats).toBeNull();
  expect(result.current.ndviLoading).toBe(false);
});

// 25 ธ.ค. 2569: ทุกคำขอได้ 401 แล้วแผงขึ้น "—" กับ "ยังไม่มีข้อมูล" เหมือนจังหวัดนี้ไม่มีค่า
test('ล้างจังหวัดระหว่างโหลด → เลิกขึ้นว่ากำลังโหลด', async () => {
  fetchWithRetry.mockImplementation((_url, { signal }) => new Promise((_resolve, reject) => {
    signal.addEventListener('abort', () => reject(Object.assign(new Error('x'), { name: 'AbortError' })));
  }));
  const { result } = renderHook(() => useProvinceData({ setNdviCache: vi.fn() }));
  await act(async () => {
    const loading = result.current.fetchNDVI('Tak');
    result.current.resetProvince();
    await loading;
  });
  expect(result.current.ndviLoading).toBe(false);
  expect(result.current.lstLoading).toBe(false);
});

describe('loadError', () => {
  const status = (code, body = {}) => ({ ok: code < 400, status: code, json: async () => body });
  const good = { ndvi_mean: 0.5, monthly: [], lst_mean: 30 };
  const load = async (respond, province = 'Bangkok Metropolis') => {
    fetchWithRetry.mockImplementation(async (url) => respond(url));
    const { result } = renderHook(() => useProvinceData({ setNdviCache: vi.fn() }));
    await act(async () => { await result.current.fetchNDVI(province); });
    return result;
  };

  beforeEach(() => vi.spyOn(console, 'error').mockImplementation(() => {}));
  afterEach(() => console.error.mockRestore());

  test('ทุกคำขอได้ 401 → บอกเหตุผลค้างไว้ และขึ้น toast ใบเดียว', async () => {
    const result = await load(() => status(401, { detail: 'invalid' }));
    expect(result.current.loadError).toContain('ยืนยันบัญชีของคุณไม่ได้');
    expect(result.current.ndviStats).toBeNull();
    expect(result.current.ndviLoading).toBe(false);
    expect(pushError).toHaveBeenCalledTimes(1);
  });

  test('ล้มแค่บางคำขอ → ค่าที่ได้มายังแสดง และบอกว่าโหลดไม่ครบ', async () => {
    const result = await load(url => (url.includes('/lst/') ? status(429) : status(200, good)));
    expect(result.current.ndviStats).toEqual(good);
    expect(result.current.lstStats).toBeNull();
    expect(result.current.loadError).toContain('1 นาที');
  });

  // fetchWithRetry โยน error เมื่อ 5xx เดิม Promise.all จึงทิ้งค่าที่มาถึงแล้วทั้งหมด
  test('ล่มแค่บางตัว (5xx) → ค่าที่มาถึงแล้วยังแสดง', async () => {
    const result = await load((url) => {
      if (url.includes('/lst/')) throw new ApiError(API_ERROR.SERVER, 'HTTP 503', { status: 503 });
      return status(200, good);
    });
    expect(result.current.ndviStats).toEqual(good);
    expect(result.current.lstStats).toBeNull();
    expect(result.current.loadError).toContain('ข้อมูลบางส่วนของกรุงเทพมหานคร');
  });

  test('ชื่อจังหวัดในข้อความเป็นภาษาไทย', async () => {
    const result = await load(() => { throw new Error('boom'); });
    expect(result.current.loadError).toContain('ข้อมูลกรุงเทพมหานคร');
  });

  test('404 = ปีนั้นไม่มีภาพดาวเทียม ไม่ใช่การโหลดไม่สำเร็จ', async () => {
    const result = await load(() => status(404, { detail: 'ไม่พบภาพ' }));
    expect(result.current.loadError).toBeNull();
    expect(pushError).not.toHaveBeenCalled();
  });

  test('โหลดใหม่สำเร็จ หรือล้างจังหวัด → ข้อความหาย', async () => {
    const result = await load(() => status(401));
    expect(result.current.loadError).not.toBeNull();
    fetchWithRetry.mockImplementation(async () => status(200, good));
    await act(async () => { await result.current.fetchNDVI('Bangkok Metropolis'); });
    expect(result.current.loadError).toBeNull();

    fetchWithRetry.mockImplementation(async () => status(401));
    await act(async () => { await result.current.fetchNDVI('Bangkok Metropolis'); });
    act(() => result.current.resetProvince());
    expect(result.current.loadError).toBeNull();
  });
});
