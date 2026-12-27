import { useCallback, useRef, useState } from 'react';
import { API_BASE, LATEST_FULL_YEAR } from '../constants';
import { apiErrorMessage, isAbortError, pushApiError } from '../utils/apiErrors';
import { fetchParts } from '../utils/fetchParts';

const SUBJECT = 'ข้อมูลเปรียบเทียบ';
const NO_RESULT = { year: null, provinces: [], rows: [], missing: [] };

export function useCompareData() {
  const [compareList, setCompareList]       = useState([]);
  const [compareYear, setCompareYear]       = useState(LATEST_FULL_YEAR);
  // ผลจำปีของตัวเอง ช่องเลือกปีเปลี่ยนได้โดยยังไม่กดเปรียบเทียบใหม่
  const [compareResult, setCompareResult]   = useState(NO_RESULT);
  const [compareError, setCompareError]     = useState(null);
  const [compareLoading, setCompareLoading] = useState(false);
  // การวิเคราะห์จังหวัดที่ยังไม่มีข้อมูล: กำลังทำจังหวัดไหน และครั้งล่าสุดไม่สำเร็จเพราะอะไร
  const [compareFill, setCompareFill]       = useState(null);
  const [compareFillError, setCompareFillError] = useState(null);
  const [compareMetric, setCompareMetric]   = useState('ndvi_mean');
  // ล้างหรือเอาจังหวัดออกระหว่างโหลด คำตอบของรอบเก่าต้องไม่โผล่ขึ้นมาทีหลัง
  const abortRef = useRef(null);

  const start = () => {
    abortRef.current?.abort();
    abortRef.current = new AbortController();
    setCompareFill(null);
    setCompareFillError(null);
    setCompareError(null);
    return abortRef.current;
  };
  const finish = (controller) => {
    if (abortRef.current !== controller) return;
    abortRef.current = null;
    setCompareLoading(false);
    setCompareFill(null);
  };

  const clearResult = useCallback(() => {
    abortRef.current?.abort();
    abortRef.current = null;
    setCompareLoading(false);
    setCompareFill(null);
    setCompareFillError(null);
    setCompareResult(NO_RESULT);
    setCompareError(null);
  }, []);

  const readComparison = async (provinces, year, signal) => {
    const [[json], failure] = await fetchParts(
      [`${API_BASE}/compare?provinces=${provinces.join(',')}&year=${year}`], { signal });
    if (signal.aborted) return;
    if (failure) throw failure;
    const answers = json?.data ?? [];
    setCompareResult({
      year,
      provinces,
      rows: answers.filter(d => d.available),
      missing: answers.filter(d => !d.available).map(d => d.province),
    });
  };
  const showFailure = (err) => {
    if (isAbortError(err)) return;
    console.error('fetchCompareData error:', err);
    setCompareError(apiErrorMessage(err, SUBJECT));
    pushApiError(err, SUBJECT);
  };

  const fetchCompareData = async (provinces, year) => {
    if (provinces.length < 2) return;
    clearResult();
    const controller = start();
    setCompareLoading(true);
    try {
      await readComparison(provinces, year, controller.signal);
    } catch (err) {
      showFailure(err);
    } finally {
      finish(controller);
    }
  };

  // จังหวัดที่ยังไม่มีข้อมูลของปีนั้น เปิดทีละจังหวัดให้ระบบวิเคราะห์เก็บไว้ (แบบเดียวกับแท็บแนวโน้ม)
  // แล้วเปรียบเทียบใหม่ · จังหวัดที่มีผลอยู่แล้วแสดงค้างไว้ระหว่างรอ
  const fillMissing = async () => {
    const { year, provinces, missing } = compareResult;
    if (!missing.length) return;
    const controller = start();
    const { signal } = controller;
    let lastError = null;
    let noImages = false;
    try {
      for (const [i, province] of missing.entries()) {
        setCompareFill({ province, step: i + 1, total: missing.length });
        const [[body], failure] = await fetchParts([`${API_BASE}/ndvi/${encodeURIComponent(province)}?year=${year}`], { signal });
        if (signal.aborted) return;
        if (failure) {
          console.error(`fillMissing ${province}/${year}:`, failure);
          lastError = failure;
        } else if (!body) {
          noImages = true;
        }
      }
      await readComparison(provinces, year, signal);
      if (signal.aborted) return;
      if (lastError) setCompareFillError(apiErrorMessage(lastError, `ข้อมูลปี ${year} `));
      else if (noImages) setCompareFillError(`ยังไม่มีภาพดาวเทียมที่ใช้ได้ของปี ${year} ลองเลือกปีอื่น`);
    } catch (err) {
      showFailure(err);
    } finally {
      finish(controller);
    }
  };

  const addToCompare    = (p) => { if (!compareList.includes(p)) setCompareList(prev => [...prev, p]); };
  const removeFromCompare = (p) => { setCompareList(prev => prev.filter(x => x !== p)); clearResult(); };
  const resetCompare    = useCallback(() => { setCompareList([]); clearResult(); }, [clearResult]);

  return {
    compareList, compareYear, compareLoading, compareMetric, compareError, compareFill, compareFillError,
    compareData: compareResult.rows,
    compareMissing: compareResult.missing,
    compareResultYear: compareResult.year,
    setCompareYear, setCompareMetric,
    fetchCompareData, fillMissing, addToCompare, removeFromCompare, resetCompare,
  };
}
