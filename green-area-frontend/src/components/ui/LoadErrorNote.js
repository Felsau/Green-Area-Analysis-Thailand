import { Note } from './Metric';

// แถบสถานะด้านบน (Sidebar) กับกล่องนี้ต้องใช้คำเดียวกัน ไม่งั้นอ่านเป็นสองเรื่อง
export const loadErrorLabel = (partial) => (partial ? 'โหลดข้อมูลไม่ครบ' : 'โหลดข้อมูลไม่สำเร็จ');

/** เหตุผลที่โหลดไม่สำเร็จพร้อมปุ่มลองใหม่ ค้างไว้จนกว่าจะโหลดใหม่
 *  ไม่งั้นเหลือแต่ "—" ที่ดูเหมือนพื้นที่นี้ไม่มีข้อมูล */
export default function LoadErrorNote({ message, partial, onRetry, disabled }) {
  if (!message) return null;
  return (
    <Note tone="warn" label={loadErrorLabel(partial)}>
      <div>{message}</div>
      <button className="btn btn--sm" style={{ marginTop: 8 }} onClick={onRetry} disabled={disabled}>ลองอีกครั้ง</button>
    </Note>
  );
}
