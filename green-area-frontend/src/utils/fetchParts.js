import { clientError, isAbortError } from './apiErrors';
import { fetchWithRetry } from './fetchRetry';

// ยิงหลายคำขอพร้อมกัน คืน [ค่าของแต่ละคำขอ, ความล้มเหลวแรก] · ตัวที่ไม่ได้ค่าเป็น null
//
// fetchWithRetry โยน error เมื่อ 5xx หมดเวลา หรือเน็ตหลุด ถ้าครอบด้วย Promise.all ตรง ๆ ตัวเดียวล้ม
// ค่าของตัวอื่นที่มาถึงแล้วจะหายไปด้วย ผู้ใช้เห็นแต่ "—" ทั้งที่ได้ข้อมูลมาเกือบครบ
//
// 404 ไม่นับเป็นความล้มเหลว เพราะเป็นคำตอบว่าปีนั้นไม่มีภาพดาวเทียม · ผู้เรียกยกเลิกเองยังโยน
// AbortError ออกไปตามเดิม
export async function fetchParts(urls, options) {
  const parts = await Promise.all(urls.map(async (url) => {
    try {
      const res = await fetchWithRetry(url, options);
      const body = await res.json();
      if (res.ok) return { body };
      return { failure: res.status === 404 ? null : clientError(res, body) };
    } catch (err) {
      if (isAbortError(err)) throw err;
      return { failure: err };
    }
  }));
  return [parts.map(p => p.body ?? null), parts.find(p => p.failure)?.failure ?? null];
}
