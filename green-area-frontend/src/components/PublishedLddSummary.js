import { PROVINCE_TH } from '../constants';
import '../styles/published-geotiff.css';
import PublishedAnalysisAvailability from './PublishedAnalysisAvailability';

const OUTCOMES = { accepted: 'ผ่าน', accepted_with_warnings: 'ผ่านพร้อมข้อสังเกต' };

export default function PublishedLddSummary({ bundle }) {
  const source = bundle.source_identity, summary = bundle.summary, meta = summary.metadata || {};
  // ไฟล์รุ่น v2 คิดพื้นที่จากรูปแปลงเอง และอาจตรวจกับเส้นจังหวัดที่ผู้ผลิตข้อมูลให้มา
  const v2 = source.method_version === 'ldd-geometry-area-v2';
  const producerOutline = v2 && Array.isArray(meta.warnings) && meta.warnings.includes('BOUNDARY_FROM_DATA_PRODUCER');
  const outcome = OUTCOMES[meta.validation_outcome];
  return (
    <section className="published-ldd-summary" aria-label="สรุปไฟล์การใช้ที่ดินที่อัปโหลด" data-source-snapshot={bundle.snapshot_id}>
      <p><strong>{PROVINCE_TH[source.province] || source.province} ปี ค.ศ. {source.data_year}</strong></p>
      <p>{summary.feature_count.toLocaleString()} แปลง รวม {summary.total_area_m2.toLocaleString()} m² เฉพาะพื้นที่ที่มีในไฟล์ ไม่ใช่พื้นที่ครบทั้งจังหวัด</p>
      <p>ระบบไม่ได้รับรองว่าไฟล์นี้เป็นข้อมูลทางการของกรมพัฒนาที่ดิน และไม่นำไปใช้กับการจัดอันดับหรือจุดแนะนำปลูก</p>
      <table><caption>พื้นที่ตามรหัสการใช้ที่ดินในไฟล์</caption>
        <thead><tr><th>รหัส</th><th>พื้นที่ (m²)</th></tr></thead><tbody>
          {Object.entries(summary.area_by_code_m2).map(([code, area]) => <tr key={code}><td>{code}</td><td>{area.toLocaleString()}</td></tr>)}
        </tbody></table>
      <details>
        <summary>รายละเอียดของไฟล์</summary>
        {v2 && outcome && <p>ผลตรวจไฟล์: {outcome}</p>}
        <p>พื้นที่{v2 ? 'คำนวณจากรูปแปลงในระบบพิกัด UTM' : 'ใช้ค่าที่มากับไฟล์'} ไม่ได้ตัดตามเส้นขอบเขตจังหวัด</p>
        <p>{producerOutline ? 'ตรวจกับเส้นขอบเขตจังหวัดที่ผู้ผลิตข้อมูลให้มาพร้อมไฟล์ (ไม่ใช่แหล่งอิสระ)' : 'ตรวจกับเส้นขอบเขตจังหวัดแบบประมาณ'}</p>
        <p>ปีเป็นไปตามที่ผู้อัปโหลดระบุ</p>
        <p>ฉบับ <code>{source.edition_id}</code></p>
        <p>วิธีเตรียมข้อมูล <code>{source.method_version}</code></p>
        <p>รหัสข้อมูลที่กำลังแสดง <code>{bundle.snapshot_id}</code></p>
        <p>หน้านี้ตรวจให้เองทุก 10 วินาทีว่ามีการเปลี่ยนฉบับหรือไม่</p>
      </details>
      <PublishedAnalysisAvailability bundle={bundle} kind="landuse" />
    </section>
  );
}
