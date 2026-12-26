// fetch wrapper สำหรับทุก hook ที่ยิงไป backend — จัดการ timeout, retry และการยกเลิก
//
// ── ปัญหาที่ไฟล์นี้แก้ (13 ก.ย. 2569) ──────────────────────────────────────
// เดิมไม่มี timeout เลย `fetch` จึงรอไม่จำกัด พอ backend บน Render free plan หลับ
// (หลับเมื่อไม่มีคำขอ ~15 นาที) คำขอแรกค้างยาว — วัดจริงได้ first byte 47.2 วินาที
// และครั้งหนึ่งเกิน 180 วินาทีโดยไม่ตอบเลย ระหว่างนั้นหน้าจอไม่บอกอะไรผู้ใช้
//
// ซ้ำร้าย ถ้า Render ตอบ 5xx ระหว่างกำลังตื่น ตัว retry เดิมจะยิงใหม่อีก 2 ครั้ง
// แต่ละครั้งไปรอเครื่องตื่นได้อีกรอบ → รวมเป็นหลายนาที นี่คืออาการที่ผู้ใช้เจอ
//
// ── บทเรียนรอบสอง (13 ก.ย. 2569) ──────────────────────────────────────────
// timeout รอบแรกตั้งไว้ 90 วินาที ซึ่งเผื่อไว้แค่ cold start — แต่ระบบนี้ "คำนวณสด
// จาก GEE เมื่อไม่มีในแคช" เป็นเรื่องปกติ วัดจริงพบ /recommend ของเชียงใหม่ใช้
// **242 วินาที** แปลว่า timeout ไปตัดงานที่กำลังทำงานถูกต้องอยู่ ทำให้หน้า AI แนะนำ
// ของจังหวัดใหญ่พังทั้งฟีเจอร์ · ค่าใหม่จึงเผื่อการคำนวณจริง ไม่ใช่เผื่อแค่การปลุกเครื่อง
//
// ── กติกา ─────────────────────────────────────────────────────────────────
// 1. ทุกครั้งที่ยิงมีเพดานเวลา — ไม่มีคำขอไหนค้างตลอดกาล
//    · คำขอทั่วไป      API_TIMEOUT_MS          (3 นาที)
//    · งานคำนวณ GEE    API_COMPUTE_TIMEOUT_MS  (8 นาที — call site ส่งเข้ามาเอง)
// 2. งบเวลารวม = timeout + API_RETRY_HEADROOM_MS ผูกกับ timeout ที่ใช้จริงเสมอ
//    กัน retry ซ้อนกันจนเวลารวมบานปลาย
// 3. แยกชนิดความล้มเหลวชัดเจน (timeout / network / server / client) เพื่อให้
//    ชั้นบนเลือกข้อความและตัดสินใจได้ถูก — ดู utils/apiErrors.js
// 4. การยกเลิกโดยผู้เรียกไม่ใช่ความล้มเหลว: โยน AbortError ทันที ห้าม retry
//    ห้ามนับเป็น error และห้ามขึ้น toast
//
// ── retry เฉพาะกรณีที่ยิงซ้ำแล้วมีโอกาสต่างเดิม ──────────────────────────
//   network error, 5xx  → retry (อาการสะดุดชั่วคราว)
//   network error ตอนที่เครื่องน่าจะหลับ → รอจนเครื่องตื่นก่อน แล้วยิงใหม่ (utils/serverWake.js)
//   timeout             → **ไม่ retry** งานมันนานจริง ยิงซ้ำได้ผลเดิมแต่ผู้ใช้รอสองเท่า
//   4xx                 → คืน response เลย (retry ก็ได้ผลเดิม)
//   AbortError          → โยนออกทันที
import { apiFetch, signedInUser } from './apiClient';
import {
  API_TIMEOUT_MS,
  API_RETRY_HEADROOM_MS,
  API_MIN_ATTEMPT_MS,
} from '../constants';
import { API_ERROR, ApiError, createAbortError, isAbortError } from './apiErrors';
import { beginRequest, endRequest, markServerAlive, serverKnownAlive } from './backendStatus';
import { waitForServer } from './serverWake';

// หน่วงเวลาที่ยกเลิกได้ — ถ้าผู้ใช้เปลี่ยนจังหวัดระหว่างรอ backoff ต้องเลิกทันที
// ไม่ใช่นอนจนครบแล้วค่อยรู้ตัว
function sleep(ms, signal) {
  return new Promise((resolve, reject) => {
    if (signal?.aborted) {
      reject(createAbortError());
      return;
    }
    const onAbort = () => {
      clearTimeout(timer);
      reject(createAbortError());
    };
    const timer = setTimeout(() => {
      signal?.removeEventListener('abort', onAbort);
      resolve();
    }, ms);
    signal?.addEventListener('abort', onAbort, { once: true });
  });
}

// ยิงหนึ่งครั้งพร้อมเพดานเวลา
//
// จุดสำคัญ: ผู้เรียกส่ง signal ของตัวเองมา (last-click-wins ใน useProvinceData /
// useDistrictData) เราจึงต้องรวมสองเหตุของการ abort เข้าด้วยกัน — ของผู้เรียก และ
// ของ timeout — แต่ยัง **แยกออกจากกันให้ได้** ว่าอันไหนทำให้หยุด เพราะผลต่างกันมาก:
// ผู้เรียกยกเลิก = เงียบ ๆ ไม่ใช่ error · timeout = ต้องบอกผู้ใช้และ retry ได้
//
// ไม่ใช้ AbortSignal.any() เพราะ (ก) มันไม่บอกว่าใครสั่ง abort (ข) รองรับเฉพาะ
// เบราว์เซอร์ใหม่ — ทำเองด้วยตัวแปร cause ตรงไปตรงมากว่าและเช็คได้ในเทสต์
async function attemptFetch(url, options, { timeoutMs, callerSignal }) {
  if (callerSignal?.aborted) throw createAbortError();

  const controller = new AbortController();
  let cause = null;

  const onCallerAbort = () => {
    cause = 'aborted';
    controller.abort();
  };
  callerSignal?.addEventListener('abort', onCallerAbort);

  const timer = setTimeout(() => {
    cause = 'timeout';
    controller.abort();
  }, timeoutMs);

  try {
    const res = await apiFetch(url, { ...options, signal: controller.signal });
    // ได้ response กลับมา = เครื่องตื่นแน่นอน ไม่ว่าสถานะจะเป็น 200, 404 หรือ 500
    // ใช้แยกว่าคำขอที่ช้าตัวถัดไปคือ "กำลังปลุก" หรือ "กำลังคำนวณ"
    markServerAlive();
    return res;
  } catch (err) {
    if (cause === 'timeout') {
      throw new ApiError(
        API_ERROR.TIMEOUT,
        `หมดเวลารอ ${Math.round(timeoutMs / 1000)} วินาที`,
        { url, cause: err },
      );
    }
    // ผู้เรียกยกเลิก — หรือ fetch โยน AbortError มาเองโดยเราไม่ได้สั่ง
    if (cause === 'aborted' || isAbortError(err)) throw createAbortError();
    throw new ApiError(API_ERROR.NETWORK, err?.message || 'เครือข่ายขัดข้อง', { url, cause: err });
  } finally {
    clearTimeout(timer);
    callerSignal?.removeEventListener('abort', onCallerAbort);
  }
}

export async function fetchWithRetry(url, options = {}, {
  retries = 2,
  baseDelayMs = 1000,
  // งานที่คำนวณหนักจาก GEE ส่ง API_COMPUTE_TIMEOUT_MS เข้ามาแทน
  timeoutMs = API_TIMEOUT_MS,
  // งบรวมผูกกับ timeout ที่ใช้จริงเสมอ — ถ้าตั้งค่าคงที่ไว้ call site ที่ขอเวลานาน
  // จะโดนงบตัดก่อนได้ใช้เวลาที่ขอ (เคยพลาดแบบนี้มาแล้ว)
  totalBudgetMs = timeoutMs + API_RETRY_HEADROOM_MS,
  // ตั้ง false สำหรับคำขอที่ยิงซ้ำไม่ได้ (POST/DELETE ที่เปลี่ยนข้อมูลจริง) —
  // คำขอที่ timeout อาจถึงเซิร์ฟเวอร์ไปแล้ว การยิงซ้ำจะได้ของซ้ำ
  retryOnError = true,
} = {}) {
  const callerSignal = options.signal;
  let startedAt = Date.now();
  const remaining = () => totalBudgetMs - (Date.now() - startedAt);
  const maxAttempts = retryOnError ? retries : 0;
  let waited = false;
  const user = signedInUser();

  // นับคำขอนี้เข้าสถานะรวม เพื่อให้ป้าย "กำลังปลุกเซิร์ฟเวอร์" ขึ้นได้เมื่อช้าผิดปกติ
  // คู่กับ endRequest() ใน finally — ต้องเรียกครั้งเดียวต่อหนึ่ง fetchWithRetry
  // ไม่ใช่ต่อหนึ่ง attempt ไม่งั้นป้ายจะกะพริบตอน retry
  beginRequest();
  try {
    let lastErr = null;

    for (let attempt = 0; attempt <= maxAttempts; attempt++) {
      if (callerSignal?.aborted) throw createAbortError();
      // คำขออาจค้างหรือรออยู่เป็นนาที ถ้าออกจากระบบหรือสลับบัญชีไปแล้ว ห้ามส่งซ้ำในชื่อคนใหม่
      if (user && signedInUser() !== user) throw createAbortError();

      const budget = remaining();
      if (budget <= 0) break;

      try {
        const res = await attemptFetch(url, options, {
          // ครั้งสุดท้ายต้องไม่กินเกินงบที่เหลือ ไม่งั้นงบรวมไม่มีความหมาย
          timeoutMs: Math.min(timeoutMs, budget),
          callerSignal,
        });
        if (res.ok) return res;
        if (res.status >= 400 && res.status < 500) return res;  // 4xx — ให้ caller อ่านเอง
        lastErr = new ApiError(API_ERROR.SERVER, `HTTP ${res.status}`, { status: res.status, url });
      } catch (err) {
        if (isAbortError(err)) throw err;  // ผู้เรียกยกเลิก — ออกทันที ไม่ retry ไม่ error
        lastErr = err;                      // timeout | network
        // timeout ไม่ใช่อาการ "สะดุดชั่วคราว" ที่ยิงซ้ำแล้วจะต่างออกไป — มันแปลว่างานนี้
        // ใช้เวลานานกว่าที่เผื่อไว้ ยิงซ้ำมีแต่ทำให้ผู้ใช้รอนานเป็นเท่าตัวและไปเพิ่มงาน
        // ให้เซิร์ฟเวอร์ที่กำลังหนักอยู่แล้ว · retry ไว้ใช้กับ network error และ 5xx เท่านั้น
        if (err?.kind === API_ERROR.TIMEOUT) break;

        if (retryOnError && !waited && err?.kind === API_ERROR.NETWORK && !serverKnownAlive()) {
          waited = true;
          const from = Date.now();
          const failure = await waitForServer(callerSignal);
          if (failure) {
            lastErr = new ApiError(failure, err.message, { url, cause: err });
            break;
          }
          // ครั้งที่ล้มเพราะเครื่องหลับไม่นับเป็นการลอง และเวลาที่รอไม่กินงบของคำขอ
          startedAt += Date.now() - from;
          attempt -= 1;
          continue;
        }
      }

      if (attempt === maxAttempts) break;

      // งบเวลาครอบทั้งการหน่วงด้วย ถ้าหน่วงแล้วเหลือเวลาไม่พอจะยิงจริงให้จบ
      // ก็ไม่ต้องหน่วงให้ผู้ใช้รอเปล่า ๆ — เลิกแล้วรายงานผลทันที
      const delay = baseDelayMs * (attempt + 1);  // 1s → 2s
      if (remaining() - delay < API_MIN_ATTEMPT_MS) break;
      await sleep(delay, callerSignal);
    }

    throw lastErr ?? new ApiError(API_ERROR.NETWORK, 'คำขอไม่สำเร็จ', { url });
  } finally {
    endRequest();
  }
}
