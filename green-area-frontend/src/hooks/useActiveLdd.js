import { useCallback, useEffect, useMemo, useState } from 'react';
import { gisConfigured, gisRequest } from '../utils/gisClient';
import { publishedSnapshotMatches } from '../utils/publishedAnalysis';
import { activeLddView } from '../utils/activeLdd';

// LDD ฉบับที่เปิดใช้ของจังหวัดที่เลือก สำหรับชั้น "ที่ดิน" บนแผนที่หลักและการ์ดสัดส่วน
//   off      = ปิด GIS หรือยังไม่เลือกจังหวัด (ไม่ส่งคำขอใด)
//   checking = กำลังถามว่ามีฉบับที่เปิดใช้หรือไม่
//   none     = ไม่มี → ใช้ Dynamic World
//   active   = มี → ใช้ LDD · โหลดรูปแปลงเมื่อ wanted เท่านั้น เพราะไฟล์จริง 7-17 MB
//   error    = ถามหรืออ่านไม่ได้ → ใช้ Dynamic World และบอกผู้ใช้
export function useActiveLdd(provinceEN, district, wanted) {
  const [latest, setLatest] = useState(null);     // { province, status, year, snapshot }
  const [bundle, setBundle] = useState(null);
  const [revision, setRevision] = useState(0);
  const [preferDynamicWorld, setPreferDynamicWorld] = useState(false);
  const recheck = useCallback(() => setRevision(n => n + 1), []);
  const configured = gisConfigured();

  useEffect(() => { setBundle(null); setPreferDynamicWorld(false); }, [provinceEN]);

  useEffect(() => {
    if (!configured || !provinceEN) return undefined;
    const abort = new AbortController();
    (async () => {
      const found = await gisRequest('/published-ldd/latest', { query: { province: provinceEN }, signal: abort.signal, wake: true });
      if (abort.signal.aborted) return;
      setLatest(old => {
        const next = { province: provinceEN, status: found?.data_year ? 'active' : 'none',
          year: found?.data_year ?? null, snapshot: found?.snapshot_id ?? null };
        // ฉบับเดิม: คงค่าเดิมไว้ ไม่ให้โหลดรูปแปลงซ้ำทุกครั้งที่กลับมาที่แท็บ
        return old?.province === provinceEN && old.status === next.status && old.snapshot === next.snapshot ? old : next;
      });
    })().catch(() => {
      if (!abort.signal.aborted) setLatest({ province: provinceEN, status: 'error', year: null, snapshot: null });
    });
    return () => abort.abort();
  }, [configured, provinceEN, revision]);

  useEffect(() => {
    if (!configured) return undefined;
    window.addEventListener('focus', recheck);
    window.addEventListener('gis-ldd-publication-change', recheck);
    const channel = typeof BroadcastChannel === 'function' ? new BroadcastChannel('gis-ldd-publication') : null;
    if (channel) channel.onmessage = recheck;
    return () => {
      window.removeEventListener('focus', recheck);
      window.removeEventListener('gis-ldd-publication-change', recheck);
      channel?.close();
    };
  }, [configured, recheck]);

  // ค่าของจังหวัดก่อนหน้าใช้กับจังหวัดนี้ไม่ได้ แม้แต่ render เดียว
  const current = latest?.province === provinceEN ? latest : null;
  const status = !configured || !provinceEN ? 'off' : current?.status || 'checking';
  const inUse = status === 'active' && !preferDynamicWorld;
  const ready = inUse && bundle?.snapshot_id === current.snapshot ? bundle : null;
  const load = inUse && wanted && !ready;

  useEffect(() => {
    if (!load) return undefined;
    const abort = new AbortController();
    const query = { province: current.province, data_year: current.year };
    (async () => {
      const summary = await gisRequest('/published-ldd', { query, signal: abort.signal });
      const geometry = await gisRequest('/published-ldd/geometry',
        { query: { ...query, snapshot_id: current.snapshot }, signal: abort.signal });
      const next = { ...summary, geometry };
      if (next.snapshot_id !== current.snapshot
        || !publishedSnapshotMatches(next, { province: current.province, data_year: current.year, month: 0, product: 'landuse' })) {
        throw new Error('ACTIVE_LDD_MISMATCH');
      }
      if (!abort.signal.aborted) setBundle(next);
    })().catch(() => {
      if (!abort.signal.aborted) setLatest({ ...current, status: 'error' });
    });
    return () => abort.abort();
  }, [load, current]);

  const view = useMemo(() => (ready ? activeLddView(ready, district) : null), [ready, district]);
  return { status, inUse, year: current?.year ?? null, view, loading: load,
    preferDynamicWorld, setPreferDynamicWorld };
}
