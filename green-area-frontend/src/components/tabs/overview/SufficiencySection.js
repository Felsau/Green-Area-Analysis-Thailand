// เกณฑ์ความเพียงพอของพื้นที่สีเขียวแบบหลายระดับตามกฎ 3-30-300 — นับจังหวัดตามจำนวน
// ขาที่ถึงเกณฑ์ และสลับสีแผนที่ให้ระบายตามระดับ
// ขา/เส้นผ่าน/แหล่งอ้างอิงทั้งหมดมาจาก utils/sufficiency.js
import { Note } from '../../ui/Metric';
import {
  SUFFICIENCY_LEVELS, SUFFICIENCY_LEGS, SUFFICIENCY_IS_DRAFT, countByLevel, legCoverage, legSummary,
} from '../../../utils/sufficiency';

export default function SufficiencySection({
  sufficiencyData = [], loading = false, choropleth, onChoroplethChange,
}) {
  const { counts, noData, partial } = countByLevel(sufficiencyData);
  const coverage = legCoverage(sufficiencyData);
  const summary = legSummary(sufficiencyData);
  const pct = v => `${v.toFixed(1)}%`;
  const total = sufficiencyData.length;
  const mapOn = choropleth === 'sufficiency';

  return (
    <section className="section" aria-label="เกณฑ์ความเพียงพอของพื้นที่สีเขียว">
      <div className="section__head">
        <span className="section__title">ระดับพื้นที่สีเขียวตามเกณฑ์ 3-30-300</span>
        {SUFFICIENCY_IS_DRAFT && <span className="section__meta">ฉบับร่าง</span>}
      </div>

      <div className="rank-table" aria-label="เกณฑ์ที่ใช้">
        {SUFFICIENCY_LEGS.map(leg => (
          <div className="rank-row" key={leg.id} style={{ alignItems: 'flex-start' }}>
            <span className="rank-row__num">{leg.rule}</span>
            <span className="rank-row__name">
              {leg.label}
              <div className="helper">อ้างอิง: {leg.source}</div>
              {summary[leg.id].n > 0 && (
                <div className="helper">
                  ถึงเกณฑ์ {summary[leg.id].passed} จังหวัด · ค่าที่วัดได้ {pct(summary[leg.id].min)}–{pct(summary[leg.id].max)} (ค่ากลาง {pct(summary[leg.id].median)})
                </div>
              )}
            </span>
            <span className="rank-row__val helper">
              มีข้อมูล {coverage[leg.id]}/{total}
            </span>
          </div>
        ))}
      </div>

      {loading && !total ? (
        <p className="helper">กำลังโหลด…</p>
      ) : (
        <div className="rank-table" style={{ marginTop: 8 }}>
          {[...SUFFICIENCY_LEVELS].reverse().map(l => (
            <div className="rank-row" key={l.id}>
              <span
                className="legend-card__swatch"
                style={{ background: l.color, flex: '0 0 auto' }}
                aria-hidden="true"
              />
              <span className="rank-row__name">{l.label}</span>
              <span className="rank-row__val">{counts[l.id]} จังหวัด</span>
            </div>
          ))}
          {noData > 0 && (
            <div className="rank-row">
              <span className="rank-row__name helper">ยังไม่มีข้อมูล</span>
              <span className="rank-row__val">{noData} จังหวัด</span>
            </div>
          )}
        </div>
      )}

      {onChoroplethChange && total > 0 && (
        <div style={{ marginTop: 10 }}>
          <button
            className="btn btn--sm"
            aria-pressed={mapOn}
            onClick={() => onChoroplethChange(mapOn ? 'ndvi' : 'sufficiency')}
          >
            {mapOn ? 'กลับไประบายสีตาม NDVI' : 'ระบายสีแผนที่ตามระดับนี้'}
          </button>
        </div>
      )}

      <Note label="อ่านระดับนี้อย่างไร">
        ระดับนับจากจำนวนเกณฑ์ที่ค่าที่วัดได้ถึง ไม่ใช่การตัดสินว่าจังหวัดผ่านหรือไม่ผ่าน
        เรือนยอดไม้คิดทั้งจังหวัด ไม่ใช่เฉพาะเขตเมือง และนับสวนยางหรือสวนผลไม้เป็นต้นไม้ด้วย
        ส่วนการเข้าถึงวัดระยะถึงต้นไม้ทุกขนาด ไม่ใช่สวนสาธารณะขนาด 0.5 เฮกตาร์ตามนิยามของ WHO
        {partial > 0 && ` · มี ${partial} จังหวัดที่ยังมีข้อมูลไม่ครบทั้ง 2 เกณฑ์ ระดับจึงนับจากเกณฑ์ที่มีข้อมูลเท่านั้น`}
        {' · เกณฑ์ 300 ม. ใช้ 100% ตามตัวกฎที่เขียนว่าประชากรทุกคน'}
        {SUFFICIENCY_IS_DRAFT && ' · เส้นผ่านของเกณฑ์ 300 ม. ยังเป็นฉบับร่าง'}
      </Note>
    </section>
  );
}
