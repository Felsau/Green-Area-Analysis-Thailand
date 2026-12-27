import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell } from 'recharts';
import { PROVINCE_TH, AVAILABLE_YEARS, yearLabel } from '../../constants';
import { getNdviColor } from '../../colorUtils';
import { exportCompareCsv } from '../../utils/exportUtils';
import Pill from '../ui/Pill';
import ExportBar from '../ui/ExportBar';
import LoadErrorNote from '../ui/LoadErrorNote';
import { Note } from '../ui/Metric';

const thaiName = (p) => PROVINCE_TH[p] || p;

export default function CompareTab({ data, handlers }) {
  const {
    selectedProvince, selectedProvinceEN, selectedDistrict,
    compareList, compareYear, compareData, compareLoading, compareMetric,
    compareMissing, compareResultYear, compareError, compareFill, compareFillError,
  } = data;
  const { onAddToCompare, onRemoveFromCompare, setCompareMetric, setCompareYear, onFetchCompare, onFillCompare } = handlers;

  const cantAdd = compareList.includes(selectedProvinceEN) || !!selectedDistrict;

  return (
    <div id="export-compare" style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
      {selectedDistrict && (
        <div className="note note--warn">
          แสดงข้อมูลระดับจังหวัด · ยังไม่รองรับเปรียบเทียบระดับอำเภอ
        </div>
      )}

      <section className="section">
        <div className="section__head">
          <span className="section__title">จังหวัดที่เลือก</span>
          <span className="section__meta">{compareList.length} จังหวัด</span>
        </div>
        {compareList.length === 0 ? (
          <div className="helper">ยังไม่มี · คลิกจังหวัดบนแผนที่แล้วกด เพิ่ม</div>
        ) : (
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
            {compareList.map(p => (
              <span key={p} className="compare-chip">
                {PROVINCE_TH[p] || p}
                <button className="compare-chip__close" onClick={() => onRemoveFromCompare(p)} aria-label={`ลบ ${p}`}>×</button>
              </span>
            ))}
          </div>
        )}
        <button
          className="btn btn--sm"
          style={{ alignSelf: 'flex-start', marginTop: 4 }}
          onClick={() => onAddToCompare(selectedProvinceEN)}
          disabled={cantAdd}
          title={selectedDistrict ? 'ล้างอำเภอที่เลือกก่อน' : undefined}
        >
          + เพิ่ม {selectedProvince}
        </button>
      </section>

      <section className="section">
        <div className="section__head section__head--quiet">
          <span className="section__title">เงื่อนไข</span>
        </div>
        <div style={{ display: 'flex', gap: 8 }}>
          <select className="field" style={{ width: 100 }} value={compareYear} onChange={e => setCompareYear(Number(e.target.value))}>
            {AVAILABLE_YEARS.map(y => <option key={y} value={y}>{yearLabel(y)}</option>)}
          </select>
          <div style={{ display: 'flex', gap: 4, flex: 1 }}>
            <Pill active={compareMetric === 'ndvi_mean'}      onClick={() => setCompareMetric('ndvi_mean')}>NDVI</Pill>
            <Pill active={compareMetric === 'green_area_pct'} onClick={() => setCompareMetric('green_area_pct')}>% สีเขียว</Pill>
          </div>
        </div>
      </section>

      <button
        className="btn btn--primary btn--full"
        onClick={() => onFetchCompare(compareList, compareYear)}
        disabled={compareList.length < 2 || compareLoading}
      >
        {compareLoading ? 'กำลังโหลด…' : `เปรียบเทียบ ${compareList.length} จังหวัด`}
      </button>

      {compareList.length < 2 && (
        <div className="empty">
          ต้องมีอย่างน้อย <strong>สองจังหวัด</strong> · คลิกบนแผนที่แล้วกด เพิ่ม
        </div>
      )}

      {!compareLoading && (
        <LoadErrorNote
          message={compareError}
          onRetry={() => onFetchCompare(compareList, compareYear)}
          disabled={compareList.length < 2}
        />
      )}

      {!compareLoading && compareMissing.length > 0 && (
        <Note tone="warn" label={`ยังไม่มีข้อมูลปี ${yearLabel(compareResultYear)}`}>
          <div>{compareMissing.map(thaiName).join(', ')}</div>
          <div style={{ marginTop: 6 }} aria-live="polite">
            {compareFill
              ? `กำลังวิเคราะห์${thaiName(compareFill.province)} (${compareFill.step} จาก ${compareFill.total}) เปิดหน้านี้ค้างไว้ เสร็จแล้วผลจะขึ้นเอง`
              : compareFillError || 'กดปุ่มข้างล่างให้ระบบวิเคราะห์จากภาพดาวเทียม ใช้เวลาประมาณ 1 นาทีต่อจังหวัด หรือเลือกปีอื่น'}
          </div>
          <button className="btn btn--sm" style={{ marginTop: 8 }} onClick={onFillCompare} disabled={!!compareFill}>
            วิเคราะห์จังหวัดที่ขาด
          </button>
        </Note>
      )}

      {!compareLoading && compareData.length > 0 && (
        <section className="section">
          <div className="section__head">
            <span className="section__title">ผลเปรียบเทียบ ปี {yearLabel(compareResultYear)}</span>
            <span className="section__meta">{compareData.length} จังหวัด</span>
          </div>
          <div style={{ border: '1px solid var(--rule)', background: 'var(--surface)', padding: '8px 4px 0' }}>
            <ResponsiveContainer width="100%" height={200}>
              <BarChart
                data={compareData.map(d => ({ ...d, nameTH: PROVINCE_TH[d.province] || d.province }))}
                margin={{ top: 6, right: 8, left: -22, bottom: 32 }}
              >
                <XAxis dataKey="nameTH" tick={{ fill: '#6b736d', fontSize: 9, angle: -32, textAnchor: 'end' }} interval={0} axisLine={{ stroke: '#cdd1ca' }} tickLine={false} />
                <YAxis domain={compareMetric === 'ndvi_mean' ? [0, 1] : [0, 100]} tick={{ fill: '#6b736d', fontSize: 10 }} axisLine={false} tickLine={false} />
                <Tooltip
                  contentStyle={{ background: '#fff', border: '1px solid #cdd1ca', borderRadius: 3, fontSize: 12, padding: '4px 8px' }}
                  formatter={(v) => [compareMetric === 'ndvi_mean' ? v?.toFixed(3) : `${v?.toFixed(1)}%`, compareMetric === 'ndvi_mean' ? 'NDVI' : 'พื้นที่สีเขียว']}
                />
                <Bar dataKey={compareMetric} radius={[1, 1, 0, 0]}>
                  {compareData.map((entry, i) => <Cell key={i} fill={getNdviColor(entry.ndvi_mean)} />)}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </section>
      )}

      {compareData.length > 0 && (
        <ExportBar
          targetId="export-compare"
          disabled={compareLoading}
          baseName={`compare_${compareResultYear}`}
          onCsv={() => exportCompareCsv({ compareData, compareYear: compareResultYear, compareMetric })}
          onPdf={() => import('../../utils/reportPdf').then(m => m.buildCompareReport({ compareData, compareYear: compareResultYear, compareMetric }))}
        />
      )}
    </div>
  );
}
