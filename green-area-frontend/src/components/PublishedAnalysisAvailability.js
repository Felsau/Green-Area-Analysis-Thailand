import { publishedAvailability } from '../utils/publishedAnalysis';

const LABELS = { supported: 'ทำได้', unsupported: 'ยังทำไม่ได้', unavailable: 'ยังไม่มีข้อมูล' };

// บอกว่าไฟล์ที่อัปโหลดใช้กับเครื่องมือไหนได้บ้าง — feature = แสดงเฉพาะเครื่องมือของแท็บนั้น
export default function PublishedAnalysisAvailability({ bundle, kind, feature }) {
  const availability = publishedAvailability(bundle, kind);
  const rows = feature ? availability.features.filter(f => f.key === feature) : availability.features;
  const body = <>
    <ul>{rows.map(f => <li key={f.key}><strong>{f.label} — {LABELS[f.status]}</strong><p>{f.reason}</p></li>)}</ul>
    <p>ส่วนที่ไฟล์ไม่มี ระบบเว้นว่างไว้ ไม่นำค่าปกติของเว็บมาใส่แทน ถ้าต้องการใช้ทุกเครื่องมือให้กลับไปแผนที่ปกติ</p>
  </>;
  return (
    <section aria-label="ไฟล์นี้ใช้ทำอะไรได้บ้าง" data-source-snapshot={availability.snapshot_id || ''}>
      {feature ? body : <details><summary>ไฟล์นี้ใช้ทำอะไรได้บ้าง</summary>{body}</details>}
    </section>
  );
}
