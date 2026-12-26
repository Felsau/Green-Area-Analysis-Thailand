import { API_BASE, WAKE_LIMIT_MS, WAKE_PAUSES_MS, WAKE_PROBE_TIMEOUT_MS } from '../constants';
import { API_ERROR, createAbortError } from './apiErrors';
import { markServerAlive, markServerAsleep, serverKnownAlive } from './backendStatus';

// รอเครื่องที่หลับอยู่ให้ตื่น
//
// Render free plan หลับเมื่อไม่มีคำขอ 15 นาที ปกติคำขอแรกถูกพักไว้ 30-50 วินาทีแล้วได้คำตอบ แต่บางครั้ง
// Render ปฏิเสธเองทันที (429 + x-render-routing: hibernate-rate-limited พบ 22 และ 26 ธ.ค. 2569)
// คำตอบนั้นไม่มี CORS header เบราว์เซอร์จึงบอกแค่ "Failed to fetch" เหมือนเน็ตหลุด · ยิงซ้ำถี่ ๆ ไม่ช่วย
// ต้องเว้นช่วง ทั้งหน้าจึงใช้ตัวถามตัวเดียว คำขออื่นรอผลจากตัวนี้ก่อนแล้วค่อยยิงของตัวเอง
let waking = null;
let giveUpAt = 0;   // นับใหม่ทุกครั้งที่มีคำขอมาร่วมรอ คนที่มาทีหลังจะได้ไม่ล้มในไม่กี่วินาที

// เวลาที่หน้าเว็บถูกพัก (แท็บถูกซ่อน มือถือล็อกจอ) ไม่นับรวมในเพดาน เพราะช่วงนั้นไม่ได้ถามอะไร · แต่เลื่อนได้
// ไม่เกินการเริ่มนับใหม่ เพราะคำขอที่เพิ่งมาร่วมรออาจเลื่อนให้ไปแล้ว
const extendBy = (ms) => {
  giveUpAt = Math.min(giveUpAt + Math.max(0, ms), Date.now() + WAKE_LIMIT_MS);
};

// ได้คำตอบอะไรก็ได้ = ไปถึง · ไม่แนบ token เบราว์เซอร์จะได้ไม่ต้องส่ง OPTIONS นำหน้า
async function reaches(url, timeoutMs, options) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    await fetch(url, { ...options, signal: controller.signal, cache: 'no-store' });
    return true;
  } catch {
    return false;
  } finally {
    clearTimeout(timer);
  }
}

// พักจนครบเวลา คืน true ถ้าระหว่างนั้นคำขออื่นได้คำตอบจากเครื่องแล้ว · ดูนาฬิกาจริง ไม่นับรอบ เพราะแท็บที่
// ถูกซ่อนหรือมือถือที่ล็อกจอ ตัวจับเวลาเดินช้าลงมากหรือหยุดไปเลย
async function rest(ms) {
  const until = Date.now() + ms;
  while (Date.now() < until) {
    await new Promise(r => setTimeout(r, 1_000));
    if (serverKnownAlive()) return true;
  }
  extendBy(Date.now() - until);
  return false;
}

async function wake() {
  let unreachable = 0;   // หน้าเว็บของเราเองก็ไปไม่ถึงติดกันกี่ครั้งแล้ว
  for (let n = 0; ; n++) {
    const pause = WAKE_PAUSES_MS[unreachable ? 0 : Math.min(n, WAKE_PAUSES_MS.length - 1)];
    if (Date.now() + pause > giveUpAt) return API_ERROR.TIMEOUT;
    if (await rest(pause)) return null;
    const askedAt = Date.now();
    if (await reaches(`${API_BASE}/health`, WAKE_PROBE_TIMEOUT_MS)) {
      markServerAlive();
      return null;
    }
    extendBy(Date.now() - askedAt - WAKE_PROBE_TIMEOUT_MS);
    // ไปไม่ถึงเหมือนกัน = เน็ตของผู้ใช้มีปัญหา ไม่ใช่เครื่องหลับ ไม่ต้องให้รอ · ถามซ้ำก่อนสรุป เพราะมือถือที่
    // เพิ่งปลดล็อกหรือสลับสัญญาณ เน็ตกลับมาช้ากว่าตัวจับเวลา
    unreachable = await reaches('/', 10_000, { method: 'HEAD' }) ? 0 : unreachable + 1;
    if (unreachable === 2) return API_ERROR.NETWORK;
    if (!unreachable) markServerAsleep();
  }
}

// คืน null = เครื่องตื่นแล้ว ไม่งั้นคืนชนิดความล้มเหลวที่จะบอกผู้ใช้ · ผู้เรียกยกเลิก → AbortError เฉพาะรายนั้น
// ตัวถามยังทำงานต่อ เพราะหน้าถัดไปที่ผู้ใช้เปิดก็ต้องใช้เครื่องเหมือนกัน
export function waitForServer(signal) {
  giveUpAt = Date.now() + WAKE_LIMIT_MS;
  waking ??= wake().finally(() => { waking = null; });
  if (!signal) return waking;
  return new Promise((resolve, reject) => {
    const onAbort = () => reject(createAbortError());
    if (signal.aborted) { onAbort(); return; }
    signal.addEventListener('abort', onAbort, { once: true });
    waking.then(resolve).finally(() => signal.removeEventListener('abort', onAbort));
  });
}
