import { useState, useCallback } from 'react';
import { API_BASE } from '../constants';
import { API_ERROR, ApiError, pushApiError } from '../utils/apiErrors';
import { fetchWithRetry } from '../utils/fetchRetry';

// เกณฑ์ 3-30-300 รายจังหวัด (GET /analysis/sufficiency) — endpoint อ่าน cache อย่างเดียว
// จึงเรียกได้ทุกครั้งที่โหลดอันดับรายปีโดยไม่เสียเวลา GEE · การจัดระดับอยู่ใน utils/sufficiency.js
export function useSufficiencyData() {
  const [sufficiencyData, setSufficiencyData] = useState([]);
  const [sufficiencyLoading, setSufficiencyLoading] = useState(false);

  const fetchSufficiency = useCallback(async (year) => {
    setSufficiencyLoading(true);
    try {
      const res = await fetchWithRetry(`${API_BASE}/analysis/sufficiency?year=${year}`);
      if (!res.ok) throw new ApiError(API_ERROR.CLIENT, `HTTP ${res.status}`, { status: res.status });
      const data = await res.json();
      setSufficiencyData(data.data || []);
    } catch (e) {
      setSufficiencyData([]);
      pushApiError(e, `เกณฑ์ความเพียงพอปี ${year}`);
    } finally {
      setSufficiencyLoading(false);
    }
  }, []);

  return { sufficiencyData, sufficiencyLoading, fetchSufficiency };
}
