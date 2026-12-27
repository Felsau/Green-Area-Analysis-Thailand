// ชนิดความล้มเหลวของการเรียก backend — แยกให้ชัดเพราะแต่ละชนิด "ต้องทำต่อ" ไม่เหมือนกัน
//
//   timeout  เซิร์ฟเวอร์ไม่ตอบภายในเวลาที่กำหนด (ส่วนใหญ่คือ Render กำลังตื่นจากโหมดพัก)
//            → retry ได้ และควรบอกผู้ใช้ว่ารอได้ ไม่ใช่พัง
//   network  fetch reject — ออฟไลน์ / DNS / CORS / เครื่องดับ
//            → retry ได้ แต่ถ้าซ้ำแปลว่าปลายทางไปไม่ถึงจริง
//   server   5xx — ฝั่งเซิร์ฟเวอร์สะดุด
//            → retry ได้
//   client   4xx — คำขอเราเองผิด (ปีไม่มีข้อมูล, ไม่ได้ล็อกอิน, ไม่มีอำเภอนี้)
//            → retry ไม่ช่วย ห้าม retry
//
// การยกเลิกโดยผู้เรียก (เปลี่ยนจังหวัด / component unmount) **ไม่ใช่** ความล้มเหลว
// จึงไม่มีชนิดของมันที่นี่ — มันโยน DOMException ชื่อ AbortError ออกไปตามเดิม
// และทุก call site เช็ค `err?.name === 'AbortError'` เพื่อเงียบอยู่แล้ว
import { pushError } from './toast';

export const API_ERROR = {
  TIMEOUT: 'timeout',
  NETWORK: 'network',
  SERVER: 'server',
  CLIENT: 'client',
};

export class ApiError extends Error {
  constructor(kind, message, { status = null, url = null, cause = null, detail = null } = {}) {
    super(message);
    this.name = 'ApiError';
    this.kind = kind;
    this.status = status;
    this.url = url;
    this.detail = detail;
    if (cause) this.cause = cause;
  }
}

export const isApiError = (err) => err instanceof ApiError;

// response 4xx → ApiError พร้อมเหตุผลที่ backend บอกมา เช่น "ปี 2016 ไม่มีภาพดาวเทียม"
// เอาเฉพาะ detail ที่เป็นข้อความ เพราะ 422 ของ FastAPI ส่ง detail เป็น array ที่ผู้ใช้อ่านไม่ได้
export const clientError = (res, body) => new ApiError(API_ERROR.CLIENT, `HTTP ${res.status}`, {
  status: res.status,
  // ข้อความที่เราเขียนเป็นไทยทั้งหมด ที่เป็นอังกฤษล้วน เช่น "Not Found" มาจาก FastAPI ห้ามขึ้นจอ
  detail: typeof body?.detail === 'string' && /[ก-๙]/.test(body.detail) ? body.detail : null,
});

// เช็คด้วย name ไม่ใช่ instanceof — AbortError มาได้ทั้งจาก DOMException ของเบราว์เซอร์
// และจาก Error ธรรมดาที่เราสร้างเองตอน DOMException ไม่มี (ดู abortError ใน fetchRetry)
export const isAbortError = (err) => err?.name === 'AbortError';

export const createAbortError = () => {
  if (typeof DOMException !== 'undefined') return new DOMException('Aborted', 'AbortError');
  const err = new Error('Aborted');
  err.name = 'AbortError';
  return err;
};

// ข้อความภาษาไทยสำหรับผู้ใช้ — ไม่ใช่ข้อความ debug
// ห้ามมีคำของฝั่งผู้พัฒนา (เซิร์ฟเวอร์ แคช HTTP รหัสสถานะ) รายละเอียดพวกนั้นอยู่ใน console
//
// subject = สิ่งที่โหลดไม่สำเร็จ เช่น 'ข้อมูลจังหวัดเชียงใหม่' ใช้เฉพาะกรณีที่ปัญหา
// ผูกกับคำขอนั้นจริง ๆ (4xx/5xx) · ส่วน timeout กับ network เป็นอาการของ "ทั้งระบบ"
// ไม่ใช่ของคำขอใดคำขอหนึ่ง จึงตั้งใจไม่ใส่ subject — เพื่อให้ 4 คำขอที่ล้มพร้อมกัน
// ยุบเหลือข้อความเดียว (ดู toastKey ข้างล่าง)
export function apiErrorMessage(err, subject = 'ข้อมูล') {
  if (isApiError(err)) {
    switch (err.kind) {
      case API_ERROR.TIMEOUT:
        return 'รอนานแล้วยังไม่ได้ข้อมูล — ลองอีกครั้งได้เลย';
      case API_ERROR.NETWORK:
        return 'เชื่อมต่อระบบไม่ได้ — ตรวจสอบอินเทอร์เน็ตแล้วลองอีกครั้ง';
      case API_ERROR.SERVER:
        return `โหลด${subject}ไม่สำเร็จ — ระบบขัดข้องชั่วคราว รอสักครู่แล้วลองอีกครั้ง`;
      case API_ERROR.CLIENT:
        // มาถึงตรงนี้แปลว่า apiFetch ต่ออายุการเข้าสู่ระบบให้แล้วแต่ยังไม่ผ่าน
        if (err.status === 401) {
          return 'ยืนยันบัญชีของคุณไม่ได้ — ลองอีกครั้ง ถ้ายังไม่ได้ ให้ออกจากระบบแล้วเข้าสู่ระบบใหม่';
        }
        if (err.status === 429) return 'มีการเรียกข้อมูลถี่เกินไป — รอประมาณ 1 นาทีแล้วลองอีกครั้ง';
        // detail เป็นประโยคเต็มที่บอกเหตุผลและทางแก้อยู่แล้ว ไม่ต้องต่อท้าย "โหลด…ไม่สำเร็จ" ซ้ำ
        if (err.detail) return err.detail;
        break;
      default:
        break;
    }
  }
  return `โหลด${subject}ไม่สำเร็จ — ลองอีกครั้ง`;
}

// กุญแจสำหรับยุบ toast ซ้ำ
//
// timeout/network มีสาเหตุร่วมอันเดียว (เซิร์ฟเวอร์ไปไม่ถึง) — หน้าแดชบอร์ดยิงหลาย
// คำขอพร้อมกัน (useProvinceData, useDistrictData, useRankingData, useLanduseData…)
// ถ้าไม่ยุบ ผู้ใช้จะโดน toast เด้งซ้อนกัน 4-5 อันที่บอกเรื่องเดียวกัน
// ส่วน 4xx/5xx ผูกกับคำขอนั้นจริง จึงแยกกุญแจตาม subject ให้เห็นครบ
export function apiErrorToastKey(err, subject = 'ข้อมูล') {
  if (isApiError(err)) {
    if (err.kind === API_ERROR.TIMEOUT || err.kind === API_ERROR.NETWORK) return 'api:unreachable';
    // เข้าสู่ระบบไม่ผ่าน / เรียกถี่เกินไป กระทบทุกคำขอเหมือนกัน
    if (err.status === 401 || err.status === 429) return `api:${err.status}`;
  }
  return `api:${subject}`;
}

// ตัวช่วยที่ call site ควรเรียก แทนที่จะประกอบ pushError เองทุกที่
export function pushApiError(err, subject = 'ข้อมูล') {
  if (isAbortError(err)) return;  // ผู้ใช้เปลี่ยนใจ ไม่ใช่ความผิดพลาด
  pushError(apiErrorMessage(err, subject), { key: apiErrorToastKey(err, subject) });
}
