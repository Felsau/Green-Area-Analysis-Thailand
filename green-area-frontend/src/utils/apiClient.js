// Attaches the signed-in user's Supabase access token to requests against our
// own backend (API_BASE) so protected endpoints work — most of the app is
// gated behind login already (see App.js/AuthGate), the backend now enforces
// that at the API layer too. useAuth calls setApiAuthToken() on session change.
import { API_BASE } from '../constants';
import { createAbortError } from './apiErrors';

let currentToken = null;
let refresher = null;   // () => Promise<token ใหม่ | null> · useAuth ลงทะเบียนให้
let renewing = null;    // การต่ออายุที่กำลังทำอยู่ คำขอที่โดน 401 พร้อมกันรอตัวเดียวกัน
let renewedAt = -Infinity;  // เวลาที่ต่ออายุสำเร็จครั้งล่าสุด

// token ที่เพิ่งออกอาจถูกปฏิเสธชั่วครู่ถ้านาฬิกาเซิร์ฟเวอร์ช้ากว่า (ดู useNdviCache) เว้นสักนิดก่อนยิงซ้ำ
const SETTLE_MS = 1_500;
// token อายุน้อยกว่านี้ไม่ขอใหม่ เพราะ 401 ไม่ได้มาจากการหมดอายุ และถ้านาฬิกาเซิร์ฟเวอร์ช้าอยู่
// ตัวที่ออกทีหลังจะยิ่งใช้ได้ช้าลง ขอใหม่ทุกครั้งที่กดลองใหม่เท่ากับไม่มีวันใช้ได้
const FRESH_MS = 5 * 60_000;
// supabase-js ไม่ตั้งเพดานเวลาให้การต่ออายุ ถ้าค้าง ทุกคำขอที่รอตัวเดียวกันจะค้างตาม
const RENEW_TIMEOUT_MS = 20_000;

const wait = (ms) => new Promise(r => setTimeout(r, ms));

export function setApiAuthToken(token) {
  currentToken = token || null;
}

export function setApiTokenRefresher(fn) {
  refresher = fn || null;
  renewedAt = -Infinity;
}

function renewToken() {
  if (!renewing) {
    // จดเวลาที่ตัวต่ออายุเอง ไม่ใช่ที่ผลของ race เพราะคำตอบที่มาหลังเพดานเวลาก็ได้ token ใหม่เหมือนกัน
    const attempt = Promise.resolve().then(() => refresher()).then(
      token => { if (token) renewedAt = Date.now(); return token; },
      () => null);
    renewing = Promise.race([attempt, wait(RENEW_TIMEOUT_MS).then(() => null)])
      .finally(() => { renewing = null; });
  }
  return renewing;
}

// อ่าน payload ตรง ๆ ใช้เลือกวิธีลองใหม่เท่านั้น ไม่ได้ใช้ตัดสินสิทธิ์
function claimsOf(token) {
  try {
    return JSON.parse(atob(token.split('.')[1].replace(/-/g, '+').replace(/_/g, '/')));
  } catch {
    return {};
  }
}

// ใครเข้าสู่ระบบอยู่ตอนนี้ (null = ไม่มี) ไว้เทียบก่อนกับหลังการรอนาน ๆ
export const signedInUser = () => claimsOf(currentToken || '').sub ?? null;

// ต้องดูเวลาที่ต่ออายุครั้งล่าสุดด้วย เพราะอายุคิดจากนาฬิกาเครื่องผู้ใช้ ถ้าเครื่องเดินเร็ว token
// ที่เพิ่งได้ก็ดูเก่า แล้วการต่ออายุจะไปกระตุ้นคำขอใหม่ (useAuth.loadProfile) ที่ขอต่ออายุอีก วนไม่จบ
const needsRenewal = (token) =>
  Date.now() - (claimsOf(token).iat ?? -Infinity) * 1000 >= FRESH_MS
  && Date.now() - renewedAt >= FRESH_MS;

// รอโดยยังยกเลิกได้ ช่วงนี้อยู่นอก fetch ถ้าไม่ดัก signal เอง เพดานเวลากับการยกเลิกของ
// fetchWithRetry จะไม่มีผล
function orAbort(promise, signal) {
  if (!signal) return promise;
  return new Promise((resolve, reject) => {
    const onAbort = () => reject(createAbortError());
    if (signal.aborted) { onAbort(); return; }
    signal.addEventListener('abort', onAbort, { once: true });
    promise.then(resolve, reject).finally(() => signal.removeEventListener('abort', onAbort));
  });
}

// url ต้องมี origin เดียวกับ API_BASE เท่านั้นถึงจะแนบ token — ทุก call site วันนี้ใช้
// ${API_BASE}/... อยู่แล้วก็จริง แต่ apiFetch เป็น wrapper ที่ทุกคนเรียกได้ ถ้าวันหลัง
// เผลอส่ง URL ที่มาจาก response ตรงๆ (เช่น GEE tile_url จาก maps/tiles.py) เข้ามา
// การเช็คนี้กัน access token หลุดไปโดเมนที่สาม · เทียบ origin ไม่ใช่ startsWith เพราะ
// ${API_BASE}.evil.com ก็ขึ้นต้นด้วย API_BASE · URL ที่แปลงไม่ได้ = ไม่แนบ
function isApiOrigin(url) {
  try {
    return new URL(url).origin === new URL(API_BASE).origin;
  } catch {
    return false;
  }
}

const withToken = (options, token) => ({
  ...options,
  headers: { ...(options.headers || {}), Authorization: `Bearer ${token}` },
});

// Drop-in replacement for fetch() against the backend API. No-op (plain
// fetch) when no session token is set — safe to use even for endpoints that
// stay public (e.g. /analysis/ranking).
//
// 401 → ยิงซ้ำหนึ่งครั้ง โดยต่ออายุ token ก่อนถ้าเป็นตัวที่ออกมานานแล้ว · 401 เกิดก่อนเซิร์ฟเวอร์
// เริ่มทำงานใด ๆ จึงยิงซ้ำได้แม้เป็น POST/DELETE · ยังไม่ผ่านก็คืน 401 ให้ผู้เรียกบอกผู้ใช้
export async function apiFetch(url, options = {}) {
  const sent = currentToken;
  if (!sent || !isApiOrigin(url)) return fetch(url, options);

  const res = await fetch(url, withToken(options, sent));
  if (res.status !== 401) return res;

  let renewed = null;
  if (currentToken === sent && needsRenewal(sent)) {
    renewed = await orAbort(renewToken(), options.signal);
    // ได้ null แต่ currentToken เปลี่ยนแล้ว = อีกแท็บต่ออายุไปก่อน ใช้ตัวนั้นต่อได้
    if (!renewed && currentToken === sent) return res;
  }
  await orAbort(wait(SETTLE_MS), options.signal);

  // ระหว่างรอ token อาจถูกเปลี่ยนไปแล้ว (supabase-js ต่ออายุเอง) ใช้ตัวล่าสุด · ถ้าออกจากระบบหรือ
  // สลับบัญชีไปแล้ว ห้ามส่งคำขอของคนเดิมซ้ำในชื่อคนใหม่
  const token = currentToken === sent ? renewed || sent : currentToken;
  if (!token || claimsOf(token).sub !== claimsOf(sent).sub) return res;
  return fetch(url, withToken(options, token));
}
