import { useCallback, useRef, useState } from 'react';
import { API_BASE, LATEST_FULL_YEAR } from '../constants';
import { pushError } from '../utils/toast';
import { apiErrorMessage, isAbortError } from '../utils/apiErrors';
import { fetchParts } from '../utils/fetchParts';

export function useTrendData() {
  const [trendYears, setTrendYears]     = useState([LATEST_FULL_YEAR - 2, LATEST_FULL_YEAR - 1, LATEST_FULL_YEAR]);
  const [trendData, setTrendData]       = useState([]);
  const [trendLoading, setTrendLoading] = useState(false);
  const [trendProgress, setTrendProgress] = useState('');
  const [trendMetric, setTrendMetric]   = useState('ndvi_mean');
  const [trendError, setTrendError]     = useState(null);   // ปีไหนโหลดไม่สำเร็จเพราะอะไร ค้างไว้ใต้ปุ่ม
  const [trendEmpty, setTrendEmpty]     = useState(null);   // ปีไหนไม่มีข้อมูล ได้คำตอบแล้ว ลองใหม่ก็เหมือนเดิม
  // forecast จาก /analysis/timeseries — keyed ตาม metric (ndvi_mean,
  // green_area_pct, lst_mean) แต่ละตัวมี points = [{x, value, lo, hi}]
  const [trendForecast, setTrendForecast] = useState(null);
  // กดใหม่หรือเปลี่ยนจังหวัดระหว่างโหลด ผลของรอบเก่าต้องไม่ไปโผล่ใต้ชื่อจังหวัดใหม่
  const abortRef = useRef(null);

  const fetchTrend = async (provinceName, years) => {
    if (!years.length) return;
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;
    const { signal } = controller;
    setTrendLoading(true);
    setTrendData([]);
    setTrendForecast(null);
    setTrendProgress('');
    setTrendError(null);
    setTrendEmpty(null);
    const enc = encodeURIComponent(provinceName);
    const sorted = [...years].sort((a, b) => a - b);
    const results = [];
    const failedYears = [];
    const emptyYears = [];
    let lastError = null;
    try {
      for (let i = 0; i < sorted.length; i++) {
        const year = sorted[i];
        setTrendProgress(`กำลังโหลดปี ${year} (${i + 1}/${sorted.length})...`);
        const [[json], failure] = await fetchParts([`${API_BASE}/ndvi/${enc}?year=${year}`], { signal });
        if (signal.aborted) return;
        if (failure) {
          console.error(`fetchTrend year ${year}:`, failure);
          failedYears.push(year);
          lastError = failure;
        } else if (json?.ndvi_mean != null) {
          results.push({ year, ndvi_mean: json.ndvi_mean, green_area_pct: json.green_area_pct });
          setTrendData([...results]);
        } else {
          emptyYears.push(year);
        }
      }
      if (failedYears.length) {
        const subject = `ข้อมูลแนวโน้มปี ${failedYears.join(', ')} `;  // เว้นวรรคท้ายให้ห่างจาก "ไม่สำเร็จ"
        const reason = apiErrorMessage(lastError, subject);
        const message = reason.includes(subject) ? reason : `โหลด${subject}ไม่สำเร็จ ${reason}`;
        setTrendError(message);
        pushError(message);
      }
      if (emptyYears.length) setTrendEmpty(`ปี ${emptyYears.join(', ')} ไม่มีข้อมูล ลองเลือกปีอื่น`);
      // คาดการณ์ — ใช้ปีที่เพิ่ง cache ข้างบน (timeseries อ่าน cache เท่านั้น
      // ไม่ trigger GEE) ต้อง ≥ 3 ปีถึงมี forecast · fail เงียบๆ ได้ ไม่ใช่ข้อมูลหลัก
      if (results.length >= 3) {
        setTrendProgress('กำลังคำนวณคาดการณ์...');
        const [[ts], failure] = await fetchParts([
          `${API_BASE}/analysis/timeseries/${enc}?start_year=${sorted[0]}&end_year=${sorted[sorted.length - 1]}`,
        ], { signal });
        if (signal.aborted) return;
        if (failure) console.error('fetchTrend forecast:', failure);
        setTrendForecast(ts?.forecast && Object.keys(ts.forecast).length ? ts.forecast : null);
      }
      setTrendProgress('');
      setTrendLoading(false);
    } catch (err) {
      if (!isAbortError(err)) throw err;  // ถูกแทนที่แล้ว สถานะเป็นของรอบใหม่
    }
  };

  const toggleTrendYear = (year) => {
    setTrendYears(prev =>
      prev.includes(year) ? prev.filter(y => y !== year) : [...prev, year].sort((a, b) => a - b)
    );
  };

  const resetTrend = useCallback(() => {
    abortRef.current?.abort();
    setTrendLoading(false);
    setTrendProgress('');
    setTrendData([]);
    setTrendForecast(null);
    setTrendError(null);
    setTrendEmpty(null);
  }, []);

  return {
    trendYears, trendData, trendLoading, trendProgress, trendMetric,
    trendForecast, trendError, trendEmpty,
    setTrendMetric, fetchTrend, toggleTrendYear, resetTrend,
  };
}
