import { useMemo } from 'react';
import { AVAILABLE_YEARS, yearLabel } from '../../constants';
import { exportTrendCsv } from '../../utils/exportUtils';
import {
  MONTHS_TH, describeTrend, forecastRange, formatTrendValue, trendArea, trendAxis, trendChartRows, trendInText, trendTitle,
} from '../../utils/trendResult';
import Pill from '../ui/Pill';
import ExportBar from '../ui/ExportBar';
import LoadErrorNote from '../ui/LoadErrorNote';
import TrendChart from './trend/TrendChart';
import TrendPoints from './trend/TrendPoints';

export default function TrendTab({ data, handlers }) {
  const {
    selectedProvince, selectedProvinceEN, selectedDistrict, selectedDistrictEN,
    trendYears, trendMonth = null, trendData, trendLoading, trendProgress, trendMetric,
    trendForecast, trendError, trendEmpty, trendTest, trendGaps = [], trendDetail,
  } = data;
  const {
    onToggleTrendYear, setTrendMetric, setTrendMonth, onFetchTrend, onOpenTrendDetail, onCloseTrendDetail,
  } = handlers;

  const blocked = trendYears.length === 0 || trendLoading;
  const fetchTrend = () => onFetchTrend(selectedProvinceEN, trendYears);

  const summary = useMemo(
    () => describeTrend({ trendData, trendMetric, trendMonth, trendTest, trendForecast, trendGaps }),
    [trendData, trendMetric, trendMonth, trendTest, trendForecast, trendGaps]);
  const chartRows = useMemo(
    () => trendChartRows({ trendData, trendMetric, summary }), [trendData, trendMetric, summary]);
  const fcPoints = summary.forecast?.points ?? [];
  const firstRange = fcPoints.length > 0 && forecastRange(trendMetric, fcPoints[0]);
  const exported = {
    selectedProvince, selectedProvinceEN, selectedDistrict, selectedDistrictEN,
    trendData, trendMetric, trendMonth, trendTest, trendForecast, trendGaps,
  };

  return (
    <div id="export-trend" style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
      <section className="section">
        <div className="section__head">
          <span className="section__title">ปีที่ต้องการ</span>
          <span className="section__meta">{trendYears.length} เลือกแล้ว</span>
        </div>
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
          {AVAILABLE_YEARS.map(y => (
            <Pill key={y} active={trendYears.includes(y)} onClick={() => onToggleTrendYear(y)}>{yearLabel(y)}</Pill>
          ))}
        </div>
      </section>

      <section className="section">
        <div className="section__head section__head--quiet">
          <span className="section__title">ช่วงเวลา</span>
        </div>
        <select
          className="field" aria-label="ช่วงเวลา" value={trendMonth ?? ''}
          onChange={e => setTrendMonth(e.target.value === '' ? null : Number(e.target.value))}
        >
          <option value="">ทั้งปี</option>
          {MONTHS_TH.map((name, i) => <option key={name} value={i + 1}>เฉพาะเดือน{name}</option>)}
        </select>
      </section>

      <section className="section">
        <div className="section__head section__head--quiet">
          <span className="section__title">ตัวชี้วัด</span>
        </div>
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
          <Pill active={trendMetric === 'ndvi_mean'}      onClick={() => setTrendMetric('ndvi_mean')}>NDVI</Pill>
          <Pill active={trendMetric === 'green_area_pct'} onClick={() => setTrendMetric('green_area_pct')} disabled={!!trendMonth}>พื้นที่สีเขียว %</Pill>
          <Pill active={trendMetric === 'lst_mean'}       onClick={() => setTrendMetric('lst_mean')}>อุณหภูมิผิวพื้น</Pill>
        </div>
        {trendMonth && <div className="helper">พื้นที่สีเขียว % มีเฉพาะค่าทั้งปี ไม่มีค่ารายเดือน</div>}
      </section>

      <button className="btn btn--primary btn--full" onClick={fetchTrend} disabled={blocked}>
        {trendLoading ? 'กำลังโหลด…' : 'ดูแนวโน้ม'}
      </button>

      {!trendLoading && (
        <LoadErrorNote
          message={trendError}
          partial={trendData.length > 0}
          onRetry={fetchTrend}
          disabled={blocked}
        />
      )}
      {!trendLoading && trendEmpty && <div className="helper">{trendEmpty}</div>}

      {trendLoading ? (
        <div className="helper">
          {trendProgress}
          {trendData.length > 0 && <> · โหลดแล้ว {trendData.length} ปี</>}
          <div>ปีที่ยังไม่เคยเปิดดูอาจต้องรอนานกว่าหนึ่งนาที</div>
        </div>
      ) : trendData.length > 0 ? (
        <section className="section">
          <div className="section__head">
            <span className="section__title">{trendTitle(trendMonth)}</span>
            <span className="section__meta">{trendArea({ selectedProvince, selectedDistrict })}</span>
          </div>
          {/* คำตอบมาก่อนกราฟ คนที่ไม่รู้สถิติอ่านสองบรรทัดนี้ก็พอ */}
          <div className="note" role="status">
            <strong>{summary.verdict}</strong>
            {summary.change && <div>{summary.change}</div>}
            {summary.notes.map(n => <div key={n}>{n}</div>)}
            {summary.advice && <div>{summary.advice}</div>}
          </div>
          <TrendChart rows={chartRows} metric={trendMetric} />
          <div className="helper">
            แสดงเฉพาะปีที่มีข้อมูล รวม {trendData.length} ปี
            {summary.unfinished.length > 0 && <div>จุดสีเทาคือค่าที่ภาพยังไม่ครบ จึงไม่ลากเส้นไปหา</div>}
          </div>
          {fcPoints.length > 0 && (
            <div className="helper">
              <div>
                คาดว่าปี {fcPoints[0].x} จะอยู่ราว {formatTrendValue(trendMetric, fcPoints[0].value)}
                {firstRange && ` (ช่วง ${firstRange})`}
              </div>
              <div>
                เส้นประคือค่าที่คาดไว้ของปี {fcPoints[0].x} ถึง {fcPoints[fcPoints.length - 1].x}{' '}
                แถบสีจางคือช่วงที่ค่าจริงน่าจะอยู่ (โอกาส 95%){' '}
                คิดจากแนวโน้มเส้นตรงในช่วงปีที่เลือก ค่า R² {summary.forecast.r2?.toFixed(2)}
              </div>
              {summary.forecastNotes.map(n => <div key={n}>{n}</div>)}
              {trendAxis(chartRows, trendMetric).bandCut && <div>แถบสีจางกว้างเกินกรอบกราฟ แตะที่จุดเพื่อดูตัวเลขเต็ม</div>}
            </div>
          )}
          <TrendPoints
            data={trendData} unfinished={summary.unfinished} gaps={trendGaps} forecast={fcPoints}
            metric={trendMetric} month={trendMonth}
            detail={trendDetail} onOpen={onOpenTrendDetail} onClose={onCloseTrendDetail}
          />
        </section>
      ) : !trendError && !trendEmpty && (
        <div className="empty">
          เลือกปีอย่างน้อยสองปี แล้วกด <strong>ดูแนวโน้ม</strong> เพื่อดู{trendInText(trendMetric)}ย้อนหลังเปรียบเทียบกัน
        </div>
      )}

      {trendData.length > 0 && (
        <ExportBar
          targetId="export-trend"
          disabled={trendLoading}
          baseName={['trend', selectedProvinceEN || 'province', selectedDistrictEN].filter(Boolean).join('_')}
          onCsv={() => exportTrendCsv(exported)}
          onPdf={() => import('../../utils/reportPdf').then(m => m.buildTrendReport(exported))}
        />
      )}
    </div>
  );
}
