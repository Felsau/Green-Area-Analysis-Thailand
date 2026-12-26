import { useEffect } from 'react';

// Data sources + methodology + citations — surfaced so the public dashboard is
// academically traceable. Kept as a modal so it's reachable from anywhere
// without taking a province-scoped sidebar tab slot.

// คำอธิบายสำหรับคนทั่วไป อยู่บนสุดของหน้า ใช้ชื่อเดียวกับที่เห็นบนจอ
// ต้องตรงกับที่ระบบคิดจริง (urban.py, access.py, cooling.py, scoring.py, impact.py)
const TERMS = [
  ['พื้นที่สีเขียว (NDVI)', 'ดาวเทียมวัดความเขียวออกมาเป็นค่า NDVI ยิ่งสูงยิ่งเขียว บริเวณที่ได้เกิน 0.3 นับเป็นพื้นที่สีเขียว ซึ่งรวมต้นไม้ สนามหญ้า ป่า และไร่นา ไม่ใช่เฉพาะสวนสาธารณะ'],
  ['พื้นที่สีเขียวต่อคน (m²/คน)', 'เอาพื้นที่สีเขียวหารด้วยจำนวนคน ตัวเลข 10 ตารางเมตรต่อคนที่ใช้เทียบคือเป้าหมายของกรุงเทพฯ ซึ่งนับเฉพาะพื้นที่สีเขียวในเมือง เช่น สวนสาธารณะ ส่วนเว็บนี้นับพืชทุกชนิด จึงบอกไม่ได้ว่าผ่านเป้าหมายหรือไม่'],
  ['ในเขตเมือง', 'คิดเฉพาะบริเวณที่มีอาคารและสิ่งก่อสร้าง ไม่รวมไร่นาและป่ารอบนอก'],
  ['ระยะ 300 เมตร', 'บอกว่ามีคนกี่เปอร์เซ็นต์ที่อยู่ห่างจากต้นไม้ไม่เกิน 300 เมตร วัดเป็นเส้นตรง และนับต้นไม้ทั่วไป ไม่ใช่เฉพาะสวนสาธารณะ เพราะยังไม่มีข้อมูลสวนครบทั้งประเทศ'],
  ['อุณหภูมิผิวพื้น (LST)', 'ความร้อนของพื้นดิน หลังคา และยอดไม้ที่ดาวเทียมวัดได้ มักสูงกว่าอุณหภูมิอากาศ 5 ถึง 20 องศา'],
  ['ความเย็น', 'เทียบอำเภอในจังหวัดเดียวกัน ว่าอำเภอที่เขียวกว่ามีพื้นเย็นกว่าแค่ไหน จังหวัดที่มีไม่ถึง 10 อำเภอหรือข้อมูลยังไม่พอ เว็บจะไม่สรุปเป็นตัวเลข'],
  ['จุดที่ควรปลูกต้นไม้', 'แต่ละจุดที่ปลูกได้มีคะแนน จุดที่ต้นไม้น้อย พื้นร้อน คนอยู่มาก และไกลจากต้นไม้เดิมจะได้คะแนนสูง สี่เรื่องนี้ปรับเองได้ว่าจะให้เรื่องไหนสำคัญกว่า ส่วนจุดที่อยู่ขอบเมืองและจุดที่ปลูกได้ง่ายจะได้คะแนนเพิ่ม'],
  ['ผลจากการปลูก', 'ตัวเลขคาร์บอนไดออกไซด์และความเย็นเป็นค่าประมาณของต้นไม้ที่โตเต็มที่แล้ว ค่าจริงขึ้นกับดิน ระยะปลูก และอากาศ'],
];

// [ชื่อ, ใช้ทำอะไร, รหัสชุดข้อมูลสำหรับคนที่ต้องการตรวจที่มา]
export const DATASETS = [
  ['Sentinel-2 (ESA Copernicus)', 'ภาพดาวเทียมที่ใช้วัดความเขียว โดยตัดส่วนที่มีเมฆออก', 'COPERNICUS/S2_SR_HARMONIZED, NDVI 10 m, GOOGLE/CLOUD_SCORE_PLUS/V1/S2_HARMONIZED'],
  ['Landsat 8/9 (USGS/NASA)', 'ภาพดาวเทียมที่ใช้วัดอุณหภูมิผิวพื้น', 'LC08 / LC09 C02/T1_L2, LST 30 m'],
  ['ESA WorldCover v200', 'แผนที่ปี 2021 ที่บอกว่าตรงไหนเป็นเมืองและตรงไหนมีต้นไม้ — ใช้คิดค่าในเขตเมือง เรือนยอดไม้ยืนต้น ระยะ 300 เมตร และจุดแนะนำปลูก', 'Built-up (Urban subset), Tree cover'],
  ['Dynamic World (Google, WRI)', 'แผนที่การใช้ที่ดินที่ทำจากภาพดาวเทียม — ใช้วาดชั้น "ที่ดิน" บนแผนที่ และคิดสัดส่วนการใช้ที่ดินของแต่ละปี', 'GOOGLE/DYNAMICWORLD/V1'],
  ['กรมพัฒนาที่ดิน', 'แผนที่การใช้ที่ดินของทางราชการ — ใช้ตัดจุดที่ไม่เหมาะจะปลูกออก และคิดสัดส่วนการใช้ที่ดิน เฉพาะจังหวัดที่มีข้อมูล'],
  ['WorldPop', 'แผนที่จำนวนคนในแต่ละช่องขนาด 100 × 100 เมตร — ใช้คิดพื้นที่สีเขียวต่อคนในเขตเมืองและพื้นที่ที่วาดเอง ระยะ 300 เมตร และคะแนนจุดปลูก', 'WorldPop/GP/100m/pop'],
  ['SRTM (USGS/NASA)', 'แผนที่ความสูงของพื้นดิน — ใช้ตัดจุดที่ลาดชันเกินไปออกจากจุดแนะนำปลูก', 'USGS/SRTMGL1_003'],
  ['BGCI, Kew WCVP และ GBIF', 'ฐานข้อมูลพืชของโลก — ใช้ตรวจชื่อ ถิ่นกำเนิด และการพบจริงในไทยของพันธุ์ไม้ที่แนะนำ'],
  ['GADM 4.1', 'เส้นแบ่งเขตจังหวัดและอำเภอ'],
  ['CARTO + OpenStreetMap', 'แผนที่พื้นหลังแบบถนน'],
  ['Esri World Imagery', 'แผนที่พื้นหลังแบบภาพถ่ายดาวเทียม — Esri, Maxar, Earthstar Geographics'],
];

const CITATIONS = [
  'IPCC 2019 Refinement to 2006 Guidelines, Vol.4 Ch.4 — tropical biomass',
  'Bowler D.E. et al. 2010, Landscape & Urban Planning — urban cooling meta-analysis',
  'Chave J. et al. 2014, Global Change Biology — pan-tropical allometry',
  'U.S. EPA 2023 — passenger-vehicle CO₂ baseline',
  'US Forest Service i-Tree Eco — ecosystem-service valuation',
  'Nowak D.J. et al. 2014, Environmental Pollution — air-pollution removal by urban trees',
];

export default function AboutModal({ open, onClose, onCookieSettings, onOpenPolicy }) {
  useEffect(() => {
    if (!open) return undefined;
    const onKey = (e) => { if (e.key === 'Escape') onClose(); };
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div className="modal-overlay">
      {/* full-screen backdrop button = click-outside-to-close, keyboard-accessible */}
      <button className="modal-overlay__backdrop" aria-label="ปิด" onClick={onClose} />
      <div className="modal" role="dialog" aria-modal="true" aria-labelledby="about-title">
        <div className="modal__head">
          <h2 id="about-title" className="modal__title">ข้อมูลและระเบียบวิธี</h2>
          <button className="modal__close" onClick={onClose} aria-label="ปิด">×</button>
        </div>

        <div className="modal__body">
          <p>
            เว็บนี้ใช้ภาพจากดาวเทียมดูว่าแต่ละจังหวัดและอำเภอของไทยเขียวแค่ไหน พื้นร้อนแค่ไหน
            และควรปลูกต้นไม้เพิ่มตรงไหน เป็นวิทยานิพนธ์ระดับปริญญาตรี โดย Felsau
          </p>

          <h3 className="modal__h3">ตัวเลขในเว็บหมายความว่าอะไร</h3>
          <dl className="about-terms">
            {TERMS.map(([term, meaning]) => (
              <div key={term}><dt>{term}</dt><dd>{meaning}</dd></div>
            ))}
          </dl>

          <h3 className="modal__h3">ข้อมูลมาจากไหน</h3>
          <ul className="modal__list">
            {DATASETS.map(([name, use, id]) => (
              <li key={name}>
                <strong>{name}</strong> — {use}
                {id && <span className="about-source-id">{id}</span>}
              </li>
            ))}
          </ul>

          <h3 className="modal__h3">วิธีคิดแบบละเอียด</h3>
          <p className="modal__note">ส่วนนี้ใช้ศัพท์เทคนิค สำหรับผู้ที่ต้องการตรวจสอบหรือนำไปอ้างอิง</p>
          <ul className="modal__list">
            <li>ประมวลผลภาพดาวเทียมด้วย Google Earth Engine</li>
            <li>พื้นที่สีเขียว: NDVI &gt; 0.3 (รวมพืชเกษตร) · พืชพรรณหนาแน่น: NDVI ≥ 0.6</li>
            <li>ค่าอ้างอิง 10 m²/คน (เป้าหมายโครงการ Green Bangkok 2030 ของ กทม.) — ใช้เทียบขนาดเท่านั้น ไม่ใช่เกณฑ์ตัดสิน เพราะเป้าหมายนี้นับพื้นที่สีเขียวในเมือง เช่น สวนสาธารณะ ส่วนระบบนี้วัดพืชพรรณทุกชนิด · ค่า 9 m²/คน ที่มักอ้างว่าเป็นของ WHO ไม่พบในเอกสารต้นทางของ WHO · Urban subset จำกัดขอบเขตเหลือเฉพาะในเขตเมือง</li>
            <li>เกณฑ์ 300 ม.: ต้นฉบับ (Konijnendijk 2023; WHO Europe 2016) วัดระยะถึงพื้นที่สีเขียวสาธารณะ แต่ระบบวัดระยะเส้นตรงถึงพิกเซลต้นไม้ของ ESA WorldCover 2021 เป็นตัวแทน เพราะไม่มีข้อมูลสวนสาธารณะทั่วประเทศ — จึงไม่ใช่นิยามเดียวกับต้นฉบับ</li>
            <li>แนะนำจุดปลูก: Priority = 0.70·(0.35·NDVI deficit + 0.25·LST heat + 0.25·population need + 0.15·green-space access need) + 0.15·peri-urban cooling + 0.15·planting feasibility (น้ำหนัก 4 ตัวในวงเล็บเป็นค่าเริ่มต้น ปรับได้ และถูกปรับให้รวมเป็น 1)</li>
            <li>Cooling: regression ของ LST ต่อ NDVI ระดับอำเภอ (slope &lt; 0 = ยิ่งเขียวยิ่งเย็น)</li>
          </ul>

          <h3 className="modal__h3">เอกสารอ้างอิงเรื่องผลจากต้นไม้</h3>
          <ul className="modal__list">
            {CITATIONS.map((c) => <li key={c}>{c}</li>)}
          </ul>

          <h3 className="modal__h3">สัญญาอนุญาต</h3>
          <p className="modal__note">
            โค้ดของเว็บเปิดให้นำไปใช้ต่อได้ตามสัญญา MIT ส่วนข้อมูลแต่ละชุดใช้ได้ตามเงื่อนไขของเจ้าของ
            (Copernicus, USGS public domain, CC BY 4.0, GADM academic, OSM ODbL)
          </p>

          {/* ช่องทางถอน/แก้ความยินยอมคุกกี้สำหรับผู้ใช้ที่ล็อกอินแล้ว — หน้าแรกที่มี
              ลิงก์ชุดเดียวกันถูกข้ามไปเมื่อมี session อยู่ ถ้าไม่มีตรงนี้ผู้ใช้ประจำ
              จะไม่มีทางถอนความยินยอมได้เลย */}
          <h3 className="modal__h3">ข้อมูลส่วนบุคคลและคุกกี้</h3>
          <p className="modal__note consent-links">
            <button className="consent-link" onClick={onCookieSettings}>ตั้งค่าคุกกี้</button>
            <button className="consent-link" onClick={() => onOpenPolicy('cookies')}>นโยบายคุกกี้</button>
            <button className="consent-link" onClick={() => onOpenPolicy('privacy')}>นโยบายความเป็นส่วนตัว</button>
            <button className="consent-link" onClick={() => onOpenPolicy('terms')}>ข้อกำหนดการใช้งาน</button>
          </p>
        </div>
      </div>
    </div>
  );
}
