import { useEffect, useRef } from 'react';
import { AVAILABLE_YEARS, PROVINCE_TH, yearLabel } from '../../constants';
import { DEFAULT_WEIGHTS } from '../../hooks/useRecommendData';
import { exportRecommendCsv } from '../../utils/exportUtils';
import { emptyPlantingForm, samePosition, spotPosition } from '../../utils/plantingRecord';
import ExportBar from '../ui/ExportBar';
import { Note } from '../ui/Metric';
import ImpactSection from './recommend/ImpactSection';
import PlantingHistory from './recommend/PlantingHistory';
import PlantingRecordForm from './recommend/PlantingRecordForm';
import SpeciesSection from './recommend/SpeciesSection';

const WEIGHT_SLIDERS = [
  { key: 'ndvi',   label: 'NDVI ต่ำ' },
  { key: 'lst',    label: 'LST สูง' },
  { key: 'pop',    label: 'ประชากร' },
  { key: 'access', label: 'เข้าถึงสีเขียวยาก' },
];

// อธิบายว่า top-spot แต่ละจุดคะแนนสูงเพราะอะไร (factors จาก backend, ค่า 0–1)
// peri_urban = โอกาสลดร้อนสูงสุดที่ขอบเมืองกำลังขยาย (Moukomla et al. 2026, Earth 7:76)
const FACTOR_LABELS = {
  ndvi_deficit: 'ขาดต้นไม้',
  lst_heat: 'ร้อนกว่าเฉลี่ย',
  pop_need: 'ชุมชนหนาแน่น',
  access_need: 'ไกลพื้นที่สีเขียว',
  peri_urban: 'ขอบเมืองลดร้อนคุ้ม',
};

const factorText = (factors) =>
  Object.entries(factors)
    .filter(([k]) => FACTOR_LABELS[k])
    .sort((a, b) => b[1] - a[1])            // เด่นสุดก่อน
    .map(([k, v]) => `${FACTOR_LABELS[k]} ${v.toFixed(1)}`)
    .join(' · ');

export default function RecommendTab({ data, handlers }) {
  const {
    selectedProvince, selectedProvinceEN, selectedDistrict, selectedDistrictEN,
    recommendData, recommendLoading, recommendVisible, recommendScope, recommendYear, recommendWeights,
    plantingRecords, plantingTotal, plantingLoading, plantingSaving, plantingError, plantingDraft = null,
    districtNames, isAdmin,
  } = data;
  const {
    onFetchRecommend, onToggleRecommend, onClearRecommend,
    setRecommendYear, setRecommendWeights,
    onLoadPlantings, onSavePlanting, onRemovePlanting, onPlantingDraft,
  } = handlers;

  const recordButtons = useRef([]);
  const openedRow = useRef(null);   // แถวที่ผู้ใช้กดเอง ใช้ตัดสินว่าจะย้ายโฟกัสหรือไม่
  // ผลวิเคราะห์ของจังหวัดก่อนหน้ายังค้างอยู่หลังเลือกจังหวัดใหม่ บันทึกจากตรงนั้นจะไปอยู่ผิดจังหวัด
  const canRecord = recommendScope?.province === selectedProvinceEN;
  // ฟอร์มที่กรอกค้างไว้ของจังหวัดนี้ · จำจุดด้วยพิกัด วิเคราะห์ใหม่แล้วได้จุดเดิมฟอร์มจึงยังเปิดอยู่
  // จุดเดิมไม่อยู่ในผลใหม่ = ฟอร์มซ่อนไป แต่สิ่งที่กรอกไว้ตามไปที่จุดถัดไปที่กด
  const draft = canRecord && plantingDraft?.province === recommendScope.province ? plantingDraft : null;
  const speciesNames = (recommendData?.recommended_species?.species ?? []).map(s => s.name_th).filter(Boolean);

  // ปิดฟอร์มแล้วคืนโฟกัสให้ปุ่มของจุดเดิม ไม่งั้นคนใช้แป้นพิมพ์ต้องไล่จากบนสุดใหม่
  useEffect(() => {
    if (draft || openedRow.current == null) return;
    recordButtons.current[openedRow.current]?.focus();
    openedRow.current = null;
  }, [draft]);

  const openForm = (spot, row) => {
    openedRow.current = row;
    onPlantingDraft({
      province: recommendScope.province, spot: { lat: spot.lat, lng: spot.lng }, error: null,
      values: draft ? { ...draft.values, ...spotPosition(spot) } : emptyPlantingForm(spot),
    });
  };
  const closeForm = (row) => { openedRow.current = row; onPlantingDraft(null); };

  const savePlanting = async (spot, row, record) => {
    const { province } = recommendScope;
    openedRow.current = row;
    const { ok, message } = await onSavePlanting({
      province,
      district: recommendScope.district || null,
      recommendation_year: recommendScope.year,
      spot: { lat: spot.lat, lng: spot.lng },
      ...record,
    });
    onPlantingDraft(cur => (cur?.province !== province || !samePosition(cur.spot, spot) ? cur
      : ok ? null : { ...cur, error: message }));
  };

  return (
    <>
    <div id="export-recommend" style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>

      <p className="helper" style={{ fontSize: 13, lineHeight: 1.55, color: 'var(--ink-2)' }}>
        วิเคราะห์จุดที่ควรปลูกต้นไม้ในพื้นที่เป้าหมาย โดยถ่วงน้ำหนัก NDVI, อุณหภูมิผิวพื้น,
        ความหนาแน่นของประชากร (WorldPop) และระยะถึงพื้นที่สีเขียวเดิม (การเข้าถึง)
      </p>

      <section className="section">
        <div className="section__head">
          <span className="section__title">น้ำหนักตัวแปร</span>
          <button
            className="btn--text"
            onClick={() => setRecommendWeights({ ...DEFAULT_WEIGHTS })}
          >รีเซ็ตค่า</button>
        </div>
        {WEIGHT_SLIDERS.map(({ key, label }) => (
          <div className="weight-row" key={key}>
            <span className="weight-row__label">{label}</span>
            <input
              type="range" min="0" max="1" step="0.05"
              value={recommendWeights[key]}
              onChange={e => setRecommendWeights({ ...recommendWeights, [key]: Number(e.target.value) })}
              disabled={recommendLoading}
            />
            <span className="weight-row__val">{recommendWeights[key].toFixed(2)}</span>
          </div>
        ))}
        <div className="helper">ไม่ต้องปรับให้รวมกันได้ 1 ระบบคิดสัดส่วนให้เอง</div>
      </section>

      <div style={{ display: 'flex', gap: 8 }}>
        <select className="field" style={{ width: 100 }} value={recommendYear} onChange={e => setRecommendYear(Number(e.target.value))} disabled={recommendLoading}>
          {AVAILABLE_YEARS.map(y => <option key={y} value={y}>{yearLabel(y)}</option>)}
        </select>
        <button
          className="btn btn--primary"
          style={{ flex: 1 }}
          onClick={() => onFetchRecommend(selectedProvinceEN, selectedDistrictEN || null, recommendYear, recommendWeights)}
          disabled={recommendLoading}
        >
          {recommendLoading
            ? 'กำลังวิเคราะห์…'
            : `วิเคราะห์${selectedDistrict ? 'อำเภอ' : 'จังหวัด'}`}
        </button>
      </div>

      {recommendData && (
        <>
          <div style={{ display: 'flex', gap: 6 }}>
            <button className="btn btn--sm" style={{ flex: 1 }} onClick={onToggleRecommend}>
              {recommendVisible ? 'ซ่อน Heatmap' : 'แสดง Heatmap'}
            </button>
            <button className="btn btn--sm" onClick={onClearRecommend}>ล้างผล</button>
          </div>

          <section className="section">
            <div className="section__head">
              <span className="section__title">น้ำหนักที่ใช้จริง</span>
            </div>
            {[
              { k: 'NDVI ต่ำ',          v: recommendData.weights.ndvi },
              { k: 'LST สูง',           v: recommendData.weights.lst },
              { k: 'ประชากรหนาแน่น',    v: recommendData.weights.population },
              { k: 'เข้าถึงสีเขียวยาก', v: recommendData.weights.access },
            ].filter(({ v }) => v != null).map(({ k, v }) => (
              <div className="weight-row" key={k}>
                <span className="weight-row__label" style={{ width: 110 }}>{k}</span>
                <div className="score-bar">
                  <div className="score-bar__fill" style={{ width: `${v * 100}%` }} />
                </div>
                <span className="weight-row__val">{(v * 100).toFixed(0)}%</span>
              </div>
            ))}
            {recommendData.worldpop_year && (
              <div className="helper">ประชากรอ้างอิง WorldPop ปี {recommendData.worldpop_year}</div>
            )}
          </section>

          <section className="section">
            <div className="section__head">
              <span className="section__title">สเกล Priority Score</span>
            </div>
            <div className="legend" />
            <div className="legend-labels">
              <span>ต่ำ</span>
              <span>สูง · ปลูกด่วน</span>
            </div>
          </section>

          <section className="section">
            <div className="section__head">
              <span className="section__title">จุดที่ควรปลูกสูงสุด · Top 10</span>
              <span className="section__meta">คลิกเพื่อเปิด Google Maps</span>
            </div>
            {recommendData.ldd_filter && (
              <div className="helper" style={{ color: 'var(--ink-4)', fontSize: 11 }}>
                ระบบตัดจุดที่ไม่เหมาะจะปลูกออกให้แล้ว เช่น ถนน สนามบิน แหล่งน้ำ บ่อปลา โรงงาน ย่านการค้า เหมืองที่ยังขุดอยู่ และป่าที่มีอยู่แล้ว{recommendData.ldd_filter.outside_dropped && ' รวมถึงจุดที่เลยเขตจังหวัดออกไป'} โดยดูจากแผนที่การใช้ที่ดินของกรมพัฒนาที่ดิน ปี {recommendData.ldd_filter.edition_year}
              </div>
            )}
            {!canRecord && recommendScope && (
              <div className="helper helper--warn">
                จุดชุดนี้เป็นของ{PROVINCE_TH[recommendScope.province] || recommendScope.province} กดวิเคราะห์ใหม่เพื่อดูจุดของ{selectedProvince}
              </div>
            )}
            <div className="rank-table">
              {recommendData.top_locations?.length > 0 ? recommendData.top_locations.map((p, i) => (
                <div key={i} className="loc-item">
                  <a
                    href={`https://www.google.com/maps?q=${p.lat},${p.lng}`}
                    target="_blank" rel="noreferrer"
                    className="loc-row"
                  >
                    <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                      <span className="loc-row__rank">{String(i + 1).padStart(2, '0')}</span>
                      <span className="loc-row__coord">{p.lat.toFixed(4)}, {p.lng.toFixed(4)}</span>
                      <span className="loc-row__score" style={{ marginLeft: 'auto' }}>{p.score.toFixed(2)}</span>
                    </div>
                    {p.factors && (
                      <div style={{ fontSize: 11, color: 'var(--ink-3)' }}>{factorText(p.factors)}</div>
                    )}
                    {/* ประเภทการใช้ที่ดินที่จุดนี้ (5 ประเภทหลักตามนิยาม LDD) — จุดจาก
                        cache รุ่นก่อนยังไม่มี field นี้ จึงต้องเช็คก่อนแสดง ·
                        guidance (แนวทางการปลูกตามประเภทที่ดิน) มาตั้งแต่ cache v8 */}
                    {p.ldd?.name_th ? (
                      <div style={{ fontSize: 11, color: 'var(--ink-3)' }}>
                        การใช้ที่ดิน: {p.ldd.name_th}
                        {/* ไม่ต่อ guidance ของ DW เพราะเขียนตามประเภทจากดาวเทียม อาจขัดกับ
                            ประเภทจริงของ LDD (เช่น DW ว่าชุมชน แต่ LDD ว่าทุ่งหญ้า) */}
                        {p.ldd.rule === 'prefer' && ' (ที่ว่างหรือที่ร้าง เหมาะจะปลูก)'}
                      </div>
                    ) : p.landuse && (
                      <div style={{ fontSize: 11, color: 'var(--ink-3)' }}>
                        {/* จังหวัดที่มีแผนที่ของกรม แต่จุดนี้ไม่อยู่ในแปลงใด ต้องบอกว่ามาจากดาวเทียม */}
                        การใช้ที่ดิน: {p.landuse.name_th}{recommendData.ldd_filter && ' (ดูจากภาพดาวเทียม)'}
                        {p.landuse.guidance && (
                          <span style={{ color: 'var(--ink-4)' }}> — {p.landuse.guidance}</span>
                        )}
                      </div>
                    )}
                  </a>
                  {canRecord && (samePosition(draft?.spot, p) ? (
                    <PlantingRecordForm
                      spotNumber={i + 1}
                      values={draft.values}
                      onChange={values => onPlantingDraft(cur => ({ ...cur, values }))}
                      focusOnOpen={openedRow.current === i}
                      suggestions={speciesNames}
                      saving={plantingSaving}
                      saveError={draft.error}
                      onSubmit={record => savePlanting(p, i, record)}
                      onCancel={() => closeForm(i)}
                    />
                  ) : (
                    <button
                      className="btn btn--sm" data-html2canvas-ignore="true"
                      ref={el => { recordButtons.current[i] = el; }}
                      onClick={() => openForm(p, i)} disabled={plantingSaving}
                      aria-label={`บันทึกการปลูก จุดที่ ${i + 1}`}
                    >บันทึกการปลูก</button>
                  ))}
                </div>
              )) : (
                <div className="helper">ไม่พบจุดที่เหมาะสม</div>
              )}
            </div>
          </section>

          <ImpactSection impact={recommendData.impact} />

          <SpeciesSection recommendedSpecies={recommendData.recommended_species} />

          {recommendData.from_cache && (
            <div className="helper" style={{ textAlign: 'right' }}>
              คำนวณไว้เมื่อ {new Date(recommendData.cached_at).toLocaleString('th')}
            </div>
          )}
        </>
      )}

      {!recommendData && !recommendLoading && (
        <Note label="หมายเหตุ">
          ใช้สูตรถ่วงน้ำหนักจาก Sentinel-2 (NDVI), Landsat 8/9 (LST), WorldPop (ประชากร)
          และ ESA WorldCover (ระยะถึงพื้นที่สีเขียว). คะแนนสูง = ควรปลูกก่อน
        </Note>
      )}

      {recommendData && (
        <ExportBar
          targetId="export-recommend"
          baseName={`recommend_${(selectedDistrictEN || selectedProvinceEN || 'thailand').replace(/\s+/g, '_')}`}
          onCsv={() => exportRecommendCsv({ recommendData, selectedProvinceEN, selectedDistrict, selectedDistrictEN })}
          onPdf={() => import('../../utils/reportPdf').then(m => m.buildRecommendReport({ recommendData, selectedProvince, selectedProvinceEN, selectedDistrict, selectedDistrictEN }))}
        />
      )}
    </div>

    {/* อยู่นอก #export-recommend: ไฟล์ที่ส่งออกเป็นผลแนะนำจุดปลูก ไม่ใช่รายการที่ผู้ใช้คนอื่นบันทึก */}
    <PlantingHistory
      province={selectedProvinceEN}
      records={plantingRecords}
      total={plantingTotal}
      loading={plantingLoading}
      error={plantingError}
      isAdmin={isAdmin}
      districtNames={districtNames}
      onLoad={onLoadPlantings}
      onRemove={onRemovePlanting}
    />
    </>
  );
}
