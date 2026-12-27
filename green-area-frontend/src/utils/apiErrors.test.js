import { beforeEach, describe, expect, it } from 'vitest';
import {
  API_ERROR,
  ApiError,
  apiErrorMessage,
  apiErrorToastKey,
  clientError,
  createAbortError,
  isAbortError,
  isApiError,
  pushApiError,
} from './apiErrors';
import { subscribeToast } from './toast';

describe('การจำแนก error', () => {
  it('ApiError ถูกจำแนกได้ และ AbortError ไม่ใช่ ApiError', () => {
    const api = new ApiError(API_ERROR.TIMEOUT, 'หมดเวลา');
    expect(isApiError(api)).toBe(true);
    expect(isAbortError(api)).toBe(false);

    const abort = createAbortError();
    expect(abort.name).toBe('AbortError');
    expect(isAbortError(abort)).toBe(true);
    expect(isApiError(abort)).toBe(false);
  });
});

describe('ข้อความภาษาไทยตามชนิดของปัญหา', () => {
  const ofStatus = (kind, status, detail) => new ApiError(kind, `HTTP ${status}`, { status, detail });

  it('timeout บอกว่ารอนานแล้วยังไม่ได้ข้อมูล และลองใหม่ได้', () => {
    const msg = apiErrorMessage(new ApiError(API_ERROR.TIMEOUT, 'x'), 'ข้อมูลจังหวัด');
    expect(msg).toBe('รอนานแล้วยังไม่ได้ข้อมูล — ลองอีกครั้งได้เลย');
  });

  it('network บอกให้เช็คอินเทอร์เน็ต', () => {
    const msg = apiErrorMessage(new ApiError(API_ERROR.NETWORK, 'x'));
    expect(msg).toContain('เชื่อมต่อระบบไม่ได้');
    expect(msg).toContain('อินเทอร์เน็ต');
  });

  it('5xx ระบุว่าอะไรโหลดไม่สำเร็จ', () => {
    const msg = apiErrorMessage(ofStatus(API_ERROR.SERVER, 502), 'ข้อมูลอำเภอเมือง');
    expect(msg).toContain('ข้อมูลอำเภอเมือง');
    expect(msg).toContain('ระบบขัดข้องชั่วคราว');
  });

  it('401 บอกทางออก ไม่ใช่บอกว่าคำขอไม่ถูกต้อง', () => {
    expect(apiErrorMessage(ofStatus(API_ERROR.CLIENT, 401))).toContain('ออกจากระบบแล้วเข้าสู่ระบบใหม่');
  });

  it('429 บอกว่าต้องรอนานแค่ไหน', () => {
    expect(apiErrorMessage(ofStatus(API_ERROR.CLIENT, 429))).toContain('1 นาที');
  });

  it('4xx อื่นแสดงเหตุผลที่ระบบบอกมา ไม่บอก "ไม่สำเร็จ" ซ้ำสองชั้น', () => {
    const detail = 'หาจุดปลูกของปี 2026 ไม่สำเร็จ — ลองเลือกปีก่อนหน้านี้';
    expect(apiErrorMessage(ofStatus(API_ERROR.CLIENT, 422, detail), 'จุดปลูกที่แนะนำ')).toBe(detail);
    expect(apiErrorMessage(ofStatus(API_ERROR.CLIENT, 422), 'จุดปลูกที่แนะนำ'))
      .toBe('โหลดจุดปลูกที่แนะนำไม่สำเร็จ — ลองอีกครั้ง');
  });

  // เจ้าของสั่ง 25 ธ.ค. 2569: ข้อความบนจอต้องไม่มีคำของฝั่งผู้พัฒนา
  it('ไม่มีข้อความไหนมีคำของผู้พัฒนาหรือรหัสสถานะ', () => {
    const all = [
      new ApiError(API_ERROR.TIMEOUT, 'x'), new ApiError(API_ERROR.NETWORK, 'x'),
      ...[500, 502, 503].map(s => ofStatus(API_ERROR.SERVER, s)),
      ...[400, 401, 403, 422, 429].map(s => ofStatus(API_ERROR.CLIENT, s)),
      new Error('TypeError: x is undefined'),
    ].map(e => apiErrorMessage(e, 'ข้อมูลจังหวัด'));
    all.forEach(msg => expect(msg).not.toMatch(/HTTP|เซิร์ฟเวอร์|แคช|cache|TypeError|\b[45]\d\d\b/i));
  });

  it('error ที่ไม่รู้จักยังได้ข้อความที่อ่านรู้เรื่อง', () => {
    expect(apiErrorMessage(new Error('boom'), 'อันดับจังหวัด'))
      .toBe('โหลดอันดับจังหวัดไม่สำเร็จ — ลองอีกครั้ง');
  });
});

it('clientError เก็บ detail เฉพาะที่เป็นข้อความ (422 ของ FastAPI ส่งเป็น array)', () => {
  expect(clientError({ status: 404 }, { detail: 'ไม่พบภาพ' }).detail).toBe('ไม่พบภาพ');
  expect(clientError({ status: 422 }, { detail: [{ loc: ['year'] }] }).detail).toBeNull();
  expect(clientError({ status: 400 }, null).detail).toBeNull();
  // ข้อความมาตรฐานของ FastAPI เป็นอังกฤษล้วน ต้องไม่ขึ้นจอ
  expect(clientError({ status: 404 }, { detail: 'Not Found' }).detail).toBeNull();
});

describe('การยุบข้อความซ้ำ', () => {
  it('timeout กับ network ของทุกคำขอใช้กุญแจร่วมกัน (สาเหตุเดียวกัน)', () => {
    const t = apiErrorToastKey(new ApiError(API_ERROR.TIMEOUT, 'x'), 'ข้อมูลจังหวัด A');
    const n = apiErrorToastKey(new ApiError(API_ERROR.NETWORK, 'x'), 'ข้อมูลอำเภอ B');
    expect(t).toBe('api:unreachable');
    expect(n).toBe('api:unreachable');
  });

  it.each([401, 429])('%s ของทุกคำขอใช้กุญแจร่วมกัน ไม่ขึ้นซ้อนกันหลายใบ', (status) => {
    const key = (subject) => apiErrorToastKey(new ApiError(API_ERROR.CLIENT, 'x', { status }), subject);
    expect(key('ข้อมูลจังหวัด A')).toBe(key('ข้อมูลอำเภอ B'));
  });

  it('4xx/5xx แยกกุญแจตาม subject — คนละคำขอคนละเรื่อง', () => {
    const a = apiErrorToastKey(new ApiError(API_ERROR.SERVER, 'x', { status: 500 }), 'ข้อมูลจังหวัด A');
    const b = apiErrorToastKey(new ApiError(API_ERROR.SERVER, 'x', { status: 500 }), 'ข้อมูลจังหวัด B');
    expect(a).not.toBe(b);
  });
});

describe('pushApiError', () => {
  let received;
  beforeEach(() => { received = []; });

  it('ส่ง toast พร้อมกุญแจที่ถูกต้อง', () => {
    const unsub = subscribeToast(t => received.push(t));
    pushApiError(new ApiError(API_ERROR.TIMEOUT, 'x'), 'ข้อมูลจังหวัด');
    unsub();
    expect(received).toHaveLength(1);
    expect(received[0].key).toBe('api:unreachable');
    expect(received[0].type).toBe('error');
  });

  it('AbortError ต้องเงียบสนิท — ผู้ใช้เปลี่ยนใจ ไม่ใช่ความผิดพลาด', () => {
    const unsub = subscribeToast(t => received.push(t));
    pushApiError(createAbortError(), 'ข้อมูลจังหวัด');
    unsub();
    expect(received).toHaveLength(0);
  });
});
