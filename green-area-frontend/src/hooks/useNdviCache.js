import { useState, useEffect } from 'react';
import { API_BASE } from '../constants';
import { clientError } from '../utils/apiErrors';
import { pushError } from '../utils/toast';
import { fetchWithRetry } from '../utils/fetchRetry';

// Retry the fetch a few times before surfacing an error. A freshly
// minted access token (right after login/refresh) can be briefly rejected by
// the backend with 401 — its nbf/iat sits a second or two ahead of the server
// clock (normal small skew), then verifies fine moments later. /account/me
// self-heals because useAuth re-fires on auth-state changes; this one-shot
// fetch had no such retry, so a transient 401 left the map permanently
// colourless until a manual refresh. A short backoff covers that window.
const CACHE_RETRIES = 4;
// 401 ลองน้อยกว่า เพราะ apiFetch ลองซ้ำให้แล้วทุกรอบ รัวต่อมีแต่กินโควตาคำขอต่อนาที ซึ่งคนที่ใช้
// เครือข่ายเดียวกันใช้ร่วมกัน
const CACHE_RETRIES_401 = 1;
const CACHE_RETRY_MS = 1500;

const sleep = (ms) => new Promise(r => setTimeout(r, ms));

// enabled: defer the fetch until the caller is ready (e.g. signed in) —
// the endpoint requires auth, so firing this before login just 401s.
//
// /cache/ndvi-latest returns exactly what the choropleth needs — one NDVI value
// per province, already reduced to the newest year server-side. It replaced a
// /cache fetch that pulled every province × every year (plus a monthly array
// nothing read) and did the same reduction in the browser: the payload grew
// with each computed year while the useful output stayed 77 numbers.
export function useNdviCache(enabled = true) {
  const [ndviCache, setNdviCache] = useState({});

  useEffect(() => {
    if (!enabled) return undefined;
    let cancelled = false;  // enabled flip / unmount → stop retrying

    const load = async () => {
      for (let attempt = 0; attempt <= CACHE_RETRIES; attempt++) {
        try {
          // retries: 0 — hook นี้มีลูป retry ของตัวเอง (CACHE_RETRIES) ที่รอ token
          // ให้พร้อมก่อน ถ้าปล่อยให้ fetchWithRetry retry ด้วยจะกลายเป็น retry ซ้อน
          // retry = 9 ครั้ง · เอาแค่ timeout ก็พอ ส่วนการลองใหม่ปล่อยให้ลูปข้างนอกทำ
          const r = await fetchWithRetry(`${API_BASE}/cache/ndvi-latest`, {}, { retries: 0 });
          if (!r.ok) throw clientError(r);
          const json = await r.json();
          if (cancelled) return;
          setNdviCache(json.data || {});
          return;  // success
        } catch (err) {
          if (cancelled) return;
          if (attempt < (err.status === 401 ? CACHE_RETRIES_401 : CACHE_RETRIES)) {
            await sleep(CACHE_RETRY_MS);  // token likely still settling — try again
            if (cancelled) return;
            continue;
          }
          console.warn('NDVI cache load failed after retries:', err);
          pushError('โหลดสีของแผนที่ไม่สำเร็จ — ลองรีเฟรชหน้าเว็บ');
          return;
        }
      }
    };

    load();
    return () => { cancelled = true; };
  }, [enabled]);

  return { ndviCache, setNdviCache };
}
