// deck.gl รายงานตำแหน่งกลับมาหลายแบบ เทสต์ชุดนี้จำลองลำดับที่วัดได้จาก deck.gl 9.3.4 จริง
// และยืนยันว่าปลายทางที่หน้าเว็บสั่งไม่หายกลางทาง โดยไม่แย่งแผนที่จากมือผู้ใช้
import { expect, test } from 'vitest';
import { act, renderHook } from '@testing-library/react';
import { useMapView } from './useMapView';

const COUNTRY = { longitude: 101, latitude: 13, zoom: 5.5, pitch: 0, bearing: 0 };
const CHIANG_MAI = { longitude: 98.8, latitude: 18.7, zoom: 7.5, pitch: 0, bearing: 0 };
const KORAT = { longitude: 102.1, latitude: 15, zoom: 8.1, pitch: 0, bearing: 0 };
const DRAGGED = { longitude: 100, latitude: 16, zoom: 7, pitch: 0, bearing: 0 };
const fly = (to) => ({ ...to, transitionDuration: 800, transitionInterpolator: {} });

// interactionState ที่ deck.gl ส่งมาในแต่ละจังหวะ
const IDLE = { isDragging: false };
const FLYING = { isDragging: false, inTransition: true };

const setup = () => {
  const { result } = renderHook(() => useMapView(COUNTRY));
  return {
    at: () => result.current.viewState,
    // หน้าเว็บสั่ง → render → deck.gl เริ่มเลื่อนและเรียก onTransitionStart ก่อนรายงานจังหวะแรก
    order: (view) => {
      act(() => result.current.setViewState(view));
      const { transitionDuration, onTransitionStart } = result.current.viewState;
      if (transitionDuration > 0) act(() => onTransitionStart?.());
    },
    report: (viewState, interactionState) => act(() =>
      result.current.handleViewStateChange({ viewState, interactionState })),
    result,
  };
};

test('เปิดจากลิงก์: แผนที่เพิ่งพร้อมแล้วรายงานตำแหน่งเริ่มต้น ต้องไม่ทับจังหวัดที่สั่งไว้', () => {
  const { at, result } = setup();
  // ลำดับจริง: สั่งไปจังหวัด → แผนที่พร้อมและรายงานก่อนหน้าเว็บ render รอบใหม่
  act(() => {
    result.current.setViewState(fly(CHIANG_MAI));
    result.current.handleViewStateChange({ viewState: COUNTRY, interactionState: IDLE });
  });
  expect(at()).toMatchObject(CHIANG_MAI);
  // แล้วแผนที่ได้ขนาดจริง รายงานตำแหน่งเดิมอีกครั้ง
  act(() => result.current.handleViewStateChange({ viewState: COUNTRY, interactionState: IDLE }));
  expect(at()).toMatchObject(CHIANG_MAI);
});

test('ไม่มีคำสั่งจากหน้าเว็บ: รับตำแหน่งที่แผนที่รายงานตามปกติ', () => {
  const { at, report } = setup();
  report({ ...COUNTRY, zoom: 5.6 }, IDLE);
  expect(at().zoom).toBe(5.6);
});

test('ระหว่างแผนที่กำลังเลื่อน ต้องรับทุกจังหวะ ไม่กระโดดไปปลายทาง', () => {
  const { at, order, report } = setup();
  order(fly(CHIANG_MAI));
  expect(at()).toMatchObject({ ...CHIANG_MAI, transitionDuration: 800 });
  report(COUNTRY, FLYING);
  expect(at()).toEqual(COUNTRY);
  const halfway = { ...COUNTRY, latitude: 16, zoom: 6.3 };
  report(halfway, FLYING);
  expect(at()).toEqual(halfway);
});

test('จอเปลี่ยนขนาดระหว่างเลื่อน: deck.gl ยกเลิกการเลื่อน แต่แผนที่ต้องไปถึงปลายทาง', () => {
  const { at, order, report } = setup();
  order(fly(CHIANG_MAI));
  const { onTransitionInterrupt } = at();
  report({ ...COUNTRY, zoom: 6 }, FLYING);
  act(() => onTransitionInterrupt());
  // ไม่เลื่อนซ้ำ ไปที่ปลายทางเลย
  expect(at()).toMatchObject({ ...CHIANG_MAI, transitionDuration: 0 });
});

test('ผู้ใช้ขยับแผนที่เองระหว่างเลื่อน: ต้องหยุดตามมือ ไม่ถูกดึงไปปลายทาง', () => {
  const gestures = ['isDragging', 'isPanning', 'isZooming', 'isRotating'];
  for (const gesture of gestures) {
    const { at, order, report } = setup();
    order(fly(CHIANG_MAI));
    const { onTransitionInterrupt } = at();
    report(DRAGGED, { inTransition: true, [gesture]: true });
    act(() => onTransitionInterrupt());
    expect(at(), gesture).toEqual(DRAGGED);
    report(DRAGGED, IDLE);  // ปล่อยมือ หรือจอเปลี่ยนขนาดทีหลัง
    expect(at(), gesture).toEqual(DRAGGED);
  }
});

test('เลือกจังหวัดใหม่ระหว่างเลื่อน: การขัดของคำสั่งเก่าต้องไม่พากลับจังหวัดเก่า', () => {
  const { at, order } = setup();
  order(fly(CHIANG_MAI));
  const { onTransitionInterrupt } = at();
  order(fly(KORAT));
  act(() => onTransitionInterrupt());
  expect(at()).toMatchObject({ ...KORAT, transitionDuration: 800 });
});

test('เลือกจังหวัดใหม่ระหว่างเลื่อน: จังหวะที่ค้างของการเลื่อนเดิมต้องไม่ทับคำสั่งใหม่', () => {
  // ค้างจากคำสั่งก่อน หรือค้างจากการซูมของผู้ใช้ (ดับเบิลคลิกแล้ว deck.gl ยังเลื่อนไม่จบ)
  for (const leftover of [FLYING, { ...FLYING, isZooming: true, isPanning: true }]) {
    const { at, order, report, result } = setup();
    order(fly(CHIANG_MAI));
    act(() => {
      result.current.setViewState(fly(KORAT));
      result.current.handleViewStateChange({
        viewState: { ...COUNTRY, latitude: 16 }, interactionState: leftover });
    });
    expect(at()).toMatchObject({ ...KORAT, transitionDuration: 800 });
    // deck.gl เริ่มเลื่อนไปที่ใหม่แล้ว จึงรับทุกจังหวะต่อจากนี้
    act(() => at().onTransitionStart());
    report({ ...COUNTRY, latitude: 15 }, FLYING);
    expect(at()).toEqual({ ...COUNTRY, latitude: 15 });
  }
});

test('คำสั่งแบบฟังก์ชันที่ไม่ได้ขอให้เลื่อน: ไปที่นั่นทันที ไม่ยืมการเลื่อนของคำสั่งก่อน', () => {
  const { at, order } = setup();
  order(fly(CHIANG_MAI));
  order((view) => ({ ...view, ...KORAT }));
  expect(at()).toMatchObject({ ...KORAT, transitionDuration: 0 });
});

test('ผู้ใช้ดับเบิลคลิกซูมหลังเลือกจังหวัด: รับทุกจังหวะของการซูม', () => {
  const { at, order, report } = setup();
  order(fly(CHIANG_MAI));
  order(KORAT);
  report(DRAGGED, { isZooming: true, isPanning: true });
  const zoomed = { ...DRAGGED, zoom: 7.5 };
  report(zoomed, { ...FLYING, isZooming: true, isPanning: true });
  expect(at()).toEqual(zoomed);
});

test('เปิดชั้นภาพระหว่างเลื่อน: ปรับมุมกล้องโดยยังไปจังหวัดเดิม', () => {
  const { at, order, report } = setup();
  order(fly(CHIANG_MAI));
  report({ ...COUNTRY, zoom: 6 }, FLYING);
  order((view) => ({ ...view, pitch: 0, bearing: 0, transitionDuration: 400 }));
  expect(at()).toMatchObject({ ...CHIANG_MAI, transitionDuration: 400 });
});

test('เปิดชั้นภาพหลังผู้ใช้ขยับแผนที่: อยู่ที่เดิมที่ผู้ใช้เลื่อนไว้', () => {
  const { at, order, report } = setup();
  order(fly(CHIANG_MAI));
  report(DRAGGED, { isDragging: true });
  order((view) => ({ ...view, pitch: 0, bearing: 0, transitionDuration: 400 }));
  expect(at()).toMatchObject({ ...DRAGGED, transitionDuration: 400 });
});

test('คำสั่งย้ายแบบฟังก์ชันหลังผู้ใช้ขยับแผนที่ ก็ต้องไปถึงปลายทางเมื่อจอเปลี่ยนขนาด', () => {
  const { at, order, report } = setup();
  report(DRAGGED, { isDragging: true });
  order((view) => ({ ...view, ...fly(KORAT) }));
  const { onTransitionInterrupt } = at();
  report({ ...DRAGGED, zoom: 7.4 }, FLYING);
  act(() => onTransitionInterrupt());
  expect(at()).toMatchObject({ ...KORAT, transitionDuration: 0 });
});

test('ฟังก์ชันที่คืนมาเป็นตัวเดิมทุกครั้งที่ render (Dashboard ใช้ใน deps ว่าง)', () => {
  const { result, order } = setup();
  const { setViewState, handleViewStateChange } = result.current;
  order(fly(CHIANG_MAI));
  expect(result.current.setViewState).toBe(setViewState);
  expect(result.current.handleViewStateChange).toBe(handleViewStateChange);
});
