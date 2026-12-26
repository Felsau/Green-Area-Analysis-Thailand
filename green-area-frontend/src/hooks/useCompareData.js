import { useCallback, useState } from 'react';
import { API_BASE, LATEST_FULL_YEAR } from '../constants';
import { pushApiError } from '../utils/apiErrors';
import { fetchParts } from '../utils/fetchParts';

export function useCompareData() {
  const [compareList, setCompareList]       = useState([]);
  const [compareYear, setCompareYear]       = useState(LATEST_FULL_YEAR);
  const [compareData, setCompareData]       = useState([]);
  const [compareLoading, setCompareLoading] = useState(false);
  const [compareMetric, setCompareMetric]   = useState('ndvi_mean');

  const fetchCompareData = async (provinces, year) => {
    if (provinces.length < 2) return;
    setCompareLoading(true);
    try {
      const [[json], failure] = await fetchParts([`${API_BASE}/compare?provinces=${provinces.join(',')}&year=${year}`]);
      if (failure) throw failure;
      setCompareData(json?.data?.filter(d => d.available) ?? []);
    } catch (err) {
      console.error('fetchCompareData error:', err);
      pushApiError(err, 'ข้อมูลเปรียบเทียบ');
    } finally {
      setCompareLoading(false);
    }
  };

  const addToCompare    = (p) => { if (!compareList.includes(p)) setCompareList(prev => [...prev, p]); };
  const removeFromCompare = (p) => { setCompareList(prev => prev.filter(x => x !== p)); setCompareData([]); };
  const resetCompare    = useCallback(() => { setCompareList([]); setCompareData([]); }, []);

  return {
    compareList, compareYear, compareData, compareLoading, compareMetric,
    setCompareYear, setCompareMetric,
    fetchCompareData, addToCompare, removeFromCompare, resetCompare,
  };
}
