import { useCallback, useRef, useState } from 'react';

// ตำแหน่งที่แผนที่แสดงอยู่ (ลองจิจูด ละติจูด ซูม)
//
// deck.gl เป็นตัวเลื่อนแผนที่ แล้วรายงานตำแหน่งกลับมาทาง onViewStateChange · ถ้าเชื่อทุกรายงาน
// คำสั่งจากหน้าเว็บ (เลือกจังหวัด เปิดจากลิงก์ ?p= รีเซ็ตมุมมอง) หายกลางทางได้สามแบบ
//   1. แผนที่เพิ่งพร้อม: รายงานตำแหน่งเริ่มต้นมาทั้งที่ไม่ได้ขยับ ทับคำสั่งที่ยังไม่ทันได้ render
//      เปิดจากลิงก์หรือรีเฟรชแล้วแผนที่จึงค้างที่ระดับประเทศ
//   2. แผนที่เปลี่ยนขนาดระหว่างเลื่อน (หมุนจอ ซ่อนแผงข้าง คีย์บอร์ดมือถือหุบ): การเลื่อนถูกยกเลิก
//      แล้วค้างกลางทาง
//   3. สั่งที่ใหม่ระหว่างเลื่อน: จังหวะที่ค้างของการเลื่อนเดิมทับคำสั่งใหม่ แล้วแผนที่ไปจบที่เดิม
// จึงจำปลายทางที่หน้าเว็บสั่งไว้ และพาไปให้ถึง จนกว่าผู้ใช้จะขยับแผนที่เอง
const withoutFlight = (view) => ({ ...view, transitionDuration: 0 });

export function useMapView(initialView) {
  const [viewState, setView] = useState(initialView);
  const latest = useRef(initialView);  // ตำแหน่งล่าสุดที่ deck.gl รายงาน
  const goal = useRef(null);           // ปลายทางที่หน้าเว็บสั่ง · null = ไม่มี หรือผู้ใช้ขยับเองแล้ว
  const flight = useRef(null);         // ปลายทางของการเลื่อนครั้งล่าสุดที่ deck.gl เริ่มไปแล้ว

  const setViewState = useCallback((next) => {
    // แบบฟังก์ชันคิดต่อจากปลายทาง ไม่ใช่จุดกลางทาง และไม่ยืมการเลื่อนของคำสั่งก่อน
    const view = typeof next === 'function'
      ? next(withoutFlight(goal.current || latest.current))
      : next;
    goal.current = view;
    setView({
      ...view,
      onTransitionStart: () => { flight.current = view; },
      // ถ้าผู้ใช้ขยับเองหรือมีคำสั่งใหม่ goal จะเปลี่ยนไปก่อนแล้ว · ที่เหลือคือแผนที่เปลี่ยนขนาด
      onTransitionInterrupt: () => { if (goal.current === view) setView(withoutFlight(view)); },
    });
  }, []);

  const handleViewStateChange = useCallback(({ viewState: next, interactionState: s = {} }) => {
    latest.current = next;
    // ยังไม่เริ่มเลื่อนไปปลายทางใหม่ = จังหวะที่ค้างของการเลื่อนเดิม
    if (goal.current && s.inTransition && flight.current !== goal.current) return;
    if (s.isDragging || s.isPanning || s.isZooming || s.isRotating) goal.current = null;
    // มีปลายทางแต่ไม่ได้กำลังเลื่อน = แผนที่เพิ่งพร้อมหรือเปลี่ยนขนาด ไม่มีใครขยับ
    setView(goal.current && !s.inTransition ? withoutFlight(goal.current) : next);
  }, []);

  return { viewState, setViewState, handleViewStateChange };
}
