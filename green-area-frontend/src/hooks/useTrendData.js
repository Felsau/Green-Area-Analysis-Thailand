import { useCallback, useRef, useState } from 'react';
import { API_BASE, LATEST_FULL_YEAR } from '../constants';
import { pushError } from '../utils/toast';
import { apiErrorMessage, isAbortError } from '../utils/apiErrors';
import { fetchParts } from '../utils/fetchParts';
import { MONTHS_TH, trendGroup } from '../utils/trendResult';

// ผลของการกด "ดูแนวโน้ม" หนึ่งครั้ง
//   error  ปีไหนโหลดไม่สำเร็จเพราะอะไร ค้างไว้ใต้ปุ่ม
//   empty  ปีไหนไม่มีข้อมูล ได้คำตอบแล้ว ลองใหม่ก็เหมือนเดิม
//   gaps   ปีที่ไม่มีค่าในกราฟ [{year, reason: empty | unfinished | failed}]
//   test   ผล Mann-Kendall และปีที่ไม่ได้ใช้ · forecast แยกตามตัวชี้วัด points = [{x, value, lo, hi}]
//   scope  พื้นที่และเดือนของผลชุดนี้ ใช้ถามภาพของแต่ละจุด
const EMPTY_RUN = { rows: [], error: null, empty: null, gaps: [], test: null, forecast: null, scope: null };
const EMPTY_RUNS = { ndvi: EMPTY_RUN, lst: EMPTY_RUN };

const enc = encodeURIComponent;
// เดือนที่ยังไม่จบมีภาพไม่ครบ ไม่ขอเพราะค่าที่คิดตอนนี้จะค้างเป็นค่าของเดือนนั้นไปจนสิ้นปี (เทียบเวลา UTC เหมือนวันที่ของภาพ)
const monthIsOver = (year, month) => Date.now() >= Date.UTC(year, month, 1);

const toRow = (json, year, group, month) => {
  if (month) {
    const entry = json?.monthly?.find(m => m.month_num === month);
    return entry?.[group] == null ? null
      : { year, [`${group}_mean`]: entry[group], imagesUsed: entry.image_count ?? null };
  }
  if (json?.[`${group}_mean`] == null) return null;
  if (group === 'lst') return { year, lst_mean: json.lst_mean, imagesUsed: null };  // ระบบไม่ได้จดจำนวนภาพไว้
  const quality = json.data_quality ?? null;
  return { year, ndvi_mean: json.ndvi_mean, green_area_pct: json.green_area_pct,
    imagesUsed: quality?.image_count ?? null, quality };
};

export function useTrendData() {
  const [trendYears, setTrendYears]     = useState([LATEST_FULL_YEAR - 2, LATEST_FULL_YEAR - 1, LATEST_FULL_YEAR]);
  const [trendMonth, setMonthState]     = useState(null);   // null = ทั้งปี
  const [trendMetric, setMetricState]   = useState('ndvi_mean');
  // เก็บแยก NDVI กับอุณหภูมิ สลับดูไปมาได้โดยไม่ต้องโหลดใหม่ และค่าไม่ปนกัน
  const [runs, setRuns]                 = useState(EMPTY_RUNS);
  const [trendLoading, setTrendLoading] = useState(false);
  const [trendProgress, setTrendProgress] = useState('');
  const [trendDetail, setTrendDetail]   = useState(null);   // {year, loading, error, info} ภาพของจุดที่เปิดดู
  // กดใหม่หรือเปลี่ยนจังหวัดระหว่างโหลด ผลของรอบเก่าต้องไม่ไปโผล่ใต้ชื่อจังหวัดใหม่
  const abortRef = useRef(null);
  const detailAbortRef = useRef(null);
  const detailSeen = useRef(new Map());   // คำตอบที่เคยได้แล้ว เปิดซ้ำไม่ต้องถามใหม่

  const group = trendGroup(trendMetric);
  const run = runs[group];

  const closeTrendDetail = useCallback(() => {
    detailAbortRef.current?.abort();
    detailAbortRef.current = null;
    setTrendDetail(null);
  }, []);

  const stopLoading = useCallback(() => {
    abortRef.current?.abort();
    setTrendLoading(false);
    setTrendProgress('');
  }, []);

  const resetTrend = useCallback(() => {
    stopLoading();
    closeTrendDetail();
    setRuns(EMPTY_RUNS);
  }, [stopLoading, closeTrendDetail]);

  const setTrendMetric = (metric) => {
    if (metric === trendMetric) return;
    closeTrendDetail();
    // เปลี่ยนไปดูอีกชุดระหว่างโหลด: หยุดแล้วทิ้งชุดที่ได้ไม่ครบปี ไม่งั้นกลับมาจะดูเหมือนโหลดเสร็จแล้ว
    if (trendLoading && trendGroup(metric) !== group) {
      stopLoading();
      setRuns(prev => ({ ...prev, [group]: EMPTY_RUN }));
    }
    setMetricState(metric);
  };

  const setTrendMonth = (month) => {
    setMonthState(month);
    if (month && trendMetric === 'green_area_pct') setMetricState('ndvi_mean');  // ไม่มีพื้นที่สีเขียวรายเดือน
    resetTrend();
  };

  const fetchTrend = async (provinceName, years, districtName = null) => {
    if (!years.length) return;
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;
    const { signal } = controller;
    const month = trendMonth;
    const update = (patch) => setRuns(prev => ({ ...prev, [group]: { ...prev[group], ...patch } }));
    closeTrendDetail();
    setTrendLoading(true);
    setTrendProgress('');
    update({ ...EMPTY_RUN, scope: { provinceName, districtName, month } });
    const area = districtName ? `${enc(provinceName)}/districts/${enc(districtName)}` : enc(provinceName);
    const sorted = [...years].sort((a, b) => a - b);
    const results = [];
    const gaps = [];
    const gapYears = (reason) => gaps.filter(g => g.reason === reason).map(g => g.year);
    let lastError = null;
    try {
      for (let i = 0; i < sorted.length; i++) {
        const year = sorted[i];
        if (month && !monthIsOver(year, month)) {
          gaps.push({ year, reason: 'unfinished' });
          continue;
        }
        setTrendProgress(`กำลังโหลดปี ${year} (${i + 1}/${sorted.length})...`);
        const [[json], failure] = await fetchParts(
          [`${API_BASE}/${group}/${area}${month ? '/monthly' : ''}?year=${year}`], { signal });
        if (signal.aborted) return;
        const row = failure ? null : toRow(json, year, group, month);
        if (failure) {
          console.error(`fetchTrend year ${year}:`, failure);
          gaps.push({ year, reason: 'failed' });
          lastError = failure;
        } else if (row) {
          results.push(row);
          update({ rows: [...results] });
        } else {
          gaps.push({ year, reason: 'empty' });
        }
      }
      const failedYears = gapYears('failed');
      const emptyYears = gapYears('empty');
      const unfinishedYears = gapYears('unfinished');
      update({ gaps });
      if (failedYears.length) {
        const subject = `ข้อมูลแนวโน้มปี ${failedYears.join(', ')} `;  // เว้นวรรคท้ายให้ห่างจาก "ไม่สำเร็จ"
        const reason = apiErrorMessage(lastError, subject);
        const message = reason.includes(subject) ? reason : `โหลด${subject}ไม่สำเร็จ ${reason}`;
        update({ error: message });
        pushError(message);
      }
      const monthName = month && MONTHS_TH[month - 1];
      const empty = [
        emptyYears.length && (month
          ? `ไม่มีค่าเดือน${monthName}ของปี ${emptyYears.join(', ')} ในระบบ ลองเลือกปีหรือเดือนอื่น`
          : `ปี ${emptyYears.join(', ')} ไม่มีข้อมูล ลองเลือกปีอื่น`),
        unfinishedYears.length && `เดือน${monthName}ของปี ${unfinishedYears.join(', ')} ยังไม่จบ จึงยังไม่มีค่า`,
      ].filter(Boolean).join(' ');
      if (empty) update({ empty });
      // ผลทดสอบและคาดการณ์ อ่านจากค่าที่เพิ่งได้ข้างบน ไม่คำนวณภาพใหม่ · ไม่ส่งปีที่โหลดไม่สำเร็จ
      // เพราะผลทดสอบต้องมาจากจุดที่เห็นในกราฟเท่านั้น
      if (results.length) {
        setTrendProgress('กำลังทดสอบแนวโน้มและคาดการณ์...');
        const asked = sorted.filter(y => !failedYears.includes(y));
        const [[ts], failure] = await fetchParts([
          `${API_BASE}/analysis/timeseries/${enc(provinceName)}?years=${asked.join(',')}`
          + (month ? `&month=${month}` : '')
          + (districtName ? `&district_name=${enc(districtName)}` : ''),
        ], { signal });
        if (signal.aborted) return;
        if (failure) console.error('fetchTrend test:', failure);
        // คำตอบที่ไม่บอกปีกลับมาเป็นของระบบรุ่นก่อน ซึ่งไม่สนปีและเดือนที่เลือก ใช้ไม่ได้
        if (!Array.isArray(ts?.years)) {
          update({ test: { failed: true, reason: failure ? apiErrorMessage(failure, 'ผลทดสอบแนวโน้ม') : null } });
        } else {
          const { summary = {}, missing = {}, excluded_years: excluded = [], forecast } = ts;
          update({
            test: {
              results: { ndvi_mean: summary.ndvi_trend, green_area_pct: summary.green_trend, lst_mean: summary.lst_trend },
              missing, excluded,
            },
            forecast: forecast && Object.keys(forecast).length ? forecast : null,
          });
        }
      }
      setTrendProgress('');
      setTrendLoading(false);
    } catch (err) {
      if (!isAbortError(err)) throw err;  // ถูกแทนที่แล้ว สถานะเป็นของรอบใหม่
    }
  };

  // ภาพที่อยู่เบื้องหลังจุดหนึ่งจุด · ใช้พื้นที่และเดือนของผลที่แสดงอยู่ ไม่ใช่ที่กำลังเลือก
  const openTrendDetail = async (year) => {
    if (!run.scope) return;
    const { provinceName, districtName, month } = run.scope;
    const url = `${API_BASE}/analysis/timeseries/${enc(provinceName)}/images?metric=${group}&year=${year}`
      + (month ? `&month=${month}` : '')
      + (districtName ? `&district_name=${enc(districtName)}` : '');
    detailAbortRef.current?.abort();
    const controller = new AbortController();
    detailAbortRef.current = controller;
    const { signal } = controller;
    const seen = detailSeen.current.get(url);
    setTrendDetail({ year, loading: !seen, error: null, info: seen ?? null });
    if (seen) return;
    try {
      const [[info], failure] = await fetchParts([url], { signal });
      if (signal.aborted) return;
      if (failure) console.error('openTrendDetail:', failure);
      if (info) detailSeen.current.set(url, info);
      const error = info ? null : apiErrorMessage(failure, `รายละเอียดภาพปี ${year} `);
      setTrendDetail({ year, loading: false, error, info });
    } catch (err) {
      if (!isAbortError(err)) throw err;
    }
  };

  const toggleTrendYear = (year) => {
    setTrendYears(prev =>
      prev.includes(year) ? prev.filter(y => y !== year) : [...prev, year].sort((a, b) => a - b)
    );
  };

  return {
    trendYears, trendMonth, trendMetric, trendLoading, trendProgress,
    trendData: run.rows, trendForecast: run.forecast, trendError: run.error, trendEmpty: run.empty,
    trendTest: run.test, trendGaps: run.gaps, trendDetail,
    setTrendMetric, setTrendMonth, fetchTrend, toggleTrendYear, resetTrend,
    openTrendDetail, closeTrendDetail,
  };
}
