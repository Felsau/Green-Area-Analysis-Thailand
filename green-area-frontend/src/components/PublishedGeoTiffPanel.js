import { PROVINCE_TH } from '../constants';
import '../styles/published-geotiff.css';
import PublishedAnalysisAvailability from './PublishedAnalysisAvailability';

const METRICS = { ndvi: 'NDVI (ความเขียว)', lst: 'LST (อุณหภูมิผิวพื้น)' };
const MONTHS = ['มกราคม', 'กุมภาพันธ์', 'มีนาคม', 'เมษายน', 'พฤษภาคม', 'มิถุนายน',
  'กรกฎาคม', 'สิงหาคม', 'กันยายน', 'ตุลาคม', 'พฤศจิกายน', 'ธันวาคม'];
const PROVINCES = Object.entries(PROVINCE_TH).sort((a, b) => a[1].localeCompare(b[1], 'th'));

// กล่องของเจ้าหน้าที่ GIS ตอนดูไฟล์ที่อัปโหลด — ขึ้นแทนปุ่มเลือกแผนที่ที่มุมเดียวกัน
// จึงไม่มีจังหวะที่บังปุ่มของแผนที่ปกติ และมีปุ่มกลับอยู่ในกล่องเสมอ
export default function PublishedGeoTiffPanel({ view }) {
  const { source, scope, setScope, bundle, error, loading, load, lddMode, lddShown, onExit } = view;
  const geo = source === 'published';
  if (!geo && !lddMode) return null;

  const head = (
    <div className="published-geotiff-panel__head">
      <strong>{geo ? 'ไฟล์ GeoTIFF ที่อัปโหลด' : 'ไฟล์การใช้ที่ดินที่อัปโหลด'}</strong>
      <button type="button" className="btn btn--sm" onClick={onExit}>กลับไปแผนที่ปกติ</button>
    </div>
  );
  if (!geo) return (
    <section className="published-geotiff-panel" aria-label="ไฟล์ที่กำลังดูบนแผนที่">
      {head}
      <p>{lddShown ? 'แผนที่แสดงเฉพาะพื้นที่ที่มีในไฟล์' : 'เลือกจังหวัดและปีของไฟล์ในแผงข้อมูล แล้วกดแสดงบนแผนที่'}</p>
    </section>
  );

  const id = bundle?.source_identity;
  const stats = bundle?.summary.statistics;
  const value = v => v.toLocaleString('th-TH', { maximumFractionDigits: 3 }) + (stats.units === 'celsius' ? ' °C' : '');
  return (
    <section className="published-geotiff-panel" aria-label="ไฟล์ที่กำลังดูบนแผนที่" data-source-snapshot={bundle?.snapshot_id || ''}>
      {head}
      {/* ได้ไฟล์แล้วพับช่องเลือกเก็บ กล่องจะได้ไม่ทับภาพบนมือถือ */}
      <details open={!bundle}>
        <summary>{bundle ? 'เลือกไฟล์อื่น' : 'เลือกไฟล์ที่จะดู'}</summary>
        <p>ดูไฟล์ที่อัปโหลดและเปิดใช้แล้ว ค่าในไฟล์ไม่ถูกนำไปใช้กับการจัดอันดับ จุดแนะนำปลูก หรือตัวเลขของจังหวัด</p>
        <label>จังหวัด
          <select className="field" aria-label="จังหวัด" value={scope.province} onChange={e => setScope({ province: e.target.value })}>
            <option value="">เลือกจังหวัด</option>
            {PROVINCES.map(([en, th]) => <option key={en} value={en}>{th}</option>)}
          </select>
        </label>
        <label>ตัวชี้วัด
          <select className="field" aria-label="ตัวชี้วัด" value={scope.product} onChange={e => setScope({ product: e.target.value })}>
            {Object.entries(METRICS).map(([key, name]) => <option key={key} value={key}>{name}</option>)}
          </select>
        </label>
        <label>ปี (ค.ศ.)
          <input className="field" aria-label="ปี (ค.ศ.)" type="number" min="1980" max="2200" value={scope.data_year}
            onChange={e => setScope({ data_year: Number(e.target.value) })} />
        </label>
        <label>ช่วงเวลา
          <select className="field" aria-label="ช่วงเวลา" value={scope.month} onChange={e => setScope({ month: Number(e.target.value) })}>
            <option value={0}>ทั้งปี</option>
            {MONTHS.map((name, i) => <option key={name} value={i + 1}>{name}</option>)}
          </select>
        </label>
        <button type="button" className="btn btn--primary" disabled={loading || !scope.province} onClick={load}>แสดงบนแผนที่</button>
      </details>
      {loading && <p role="status">กำลังเปิดไฟล์…</p>}
      {error && <p role="alert">{error}</p>}
      {bundle && (
        <div aria-label="ข้อมูลของไฟล์ที่กำลังแสดง" data-source-snapshot={bundle.snapshot_id}>
          <p><strong>{METRICS[id.product]} {PROVINCE_TH[id.province] || id.province} {id.month ? `เดือน${MONTHS[id.month - 1]} ` : ''}ปี {id.data_year}</strong></p>
          <div role="img" aria-label="แถบสีของไฟล์ที่กำลังแสดง" data-source-snapshot={bundle.snapshot_id}>
            <div className="published-geotiff-gradient" style={{ background: `linear-gradient(to right, ${bundle.legend.palette.map(c => `#${c}`).join(',')})` }} />
            <div className="legend-labels"><span>{value(bundle.legend.min)}</span><span>{value(bundle.legend.max)}</span></div>
          </div>
          <p>ค่าเฉลี่ย {value(stats.mean)} ต่ำสุด {value(stats.min)} สูงสุด {value(stats.max)}</p>
          <p>แสดงเฉพาะพื้นที่ที่มีในไฟล์ จึงอาจไม่เต็มจังหวัด ปีและเดือนเป็นไปตามที่ผู้อัปโหลดระบุ ยังไม่ได้ตรวจกับแหล่งอื่น</p>
          <details>
            <summary>รายละเอียดของไฟล์</summary>
            <p>ภาพบนแผนที่เป็นภาพย่อ ไม่เกิน 64 × 64 จุด ส่วนค่าเฉลี่ย ต่ำสุด และสูงสุดคิดจากทุกจุดที่มีค่าในไฟล์</p>
            <p>จุดภาพที่มีค่า {stats.valid_pixels.toLocaleString()} จุด ไม่มีค่า {stats.nodata_pixels.toLocaleString()} จุด</p>
            {bundle.summary.metadata.kelvin_to_celsius_count > 0 && <p>แปลงหน่วยจากเคลวินเป็นเซลเซียสแล้ว</p>}
            <p>ใช้เส้นขอบเขตจังหวัดแบบประมาณ</p>
            <p>ฉบับ <code>{id.edition_id}</code></p>
            <p>วิธีเตรียมข้อมูล <code>{id.method_version}</code></p>
            <p>รหัสข้อมูลที่กำลังแสดง <code>{bundle.snapshot_id}</code></p>
            <p>หน้านี้ตรวจให้เองทุก 10 วินาทีว่ามีการเปลี่ยนฉบับหรือไม่</p>
          </details>
        </div>
      )}
      <PublishedAnalysisAvailability bundle={bundle} kind="raster" />
    </section>
  );
}
