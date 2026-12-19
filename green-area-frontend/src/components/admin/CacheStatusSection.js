import { useMemo, useState } from 'react';

import { API_BASE, API_COMPUTE_TIMEOUT_MS, CURRENT_YEAR, DATA_START_YEAR, PROVINCE_TH, LATEST_FULL_YEAR, yearLabel } from '../../constants';
import { fetchWithRetry } from '../../utils/fetchRetry';

// Data readiness before other people use the site (e.g. a user test).
//
// The admin comes here with one question: "for the province, district and year the
// testers will open, is every result already computed, or will the first person wait
// for Earth Engine?" Before this section that took a developer reading Supabase.
// GET /admin/cache-status answers it with the same freshness rules the data endpoints
// use; "คำนวณตอนนี้" calls the very endpoint a user would trigger (warm_path), so the
// result is cached exactly as if a user had opened it.

const STATUS_TEXT = {
  ready: 'พร้อม',
  stale: 'มีแต่เป็นรุ่นเก่า จะคำนวณใหม่',
  missing: 'ยังไม่มี',
};
const LEVEL_TEXT = { province: 'จังหวัด', district: 'อำเภอ' };

const fmtDate = (iso) => {
  if (!iso) return '—';
  try {
    return new Date(iso).toLocaleDateString('th-TH', { year: 'numeric', month: 'short', day: 'numeric' });
  } catch { return iso; }
};

const PROVINCES = Object.keys(PROVINCE_TH)
  .sort((a, b) => PROVINCE_TH[a].localeCompare(PROVINCE_TH[b], 'th'));
const YEARS = Array.from({ length: CURRENT_YEAR - DATA_START_YEAR + 1 }, (_, i) => CURRENT_YEAR - i);

export default function CacheStatusSection() {
  const [province, setProvince] = useState('');
  const [district, setDistrict] = useState('');
  const [year, setYear] = useState(LATEST_FULL_YEAR);
  const [result, setResult] = useState(null);       // response of /admin/cache-status
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [warming, setWarming] = useState({});       // rowId → 'busy' | error text

  const rowId = (r) => `${r.level}:${r.key}`;

  const check = async (prov = province, dist = district, yr = year) => {
    if (!prov) return;
    setLoading(true);
    setError('');
    const qs = new URLSearchParams({ province: prov, year: String(yr) });
    if (dist) qs.set('district', dist);
    try {
      const res = await fetchWithRetry(`${API_BASE}/admin/cache-status?${qs}`);
      const json = await res.json().catch(() => null);
      if (!res.ok) throw new Error(json?.detail || 'ตรวจสถานะไม่สำเร็จ');
      setResult(json);
    } catch (err) {
      setError(err.message || 'ตรวจสถานะไม่สำเร็จ');
    } finally {
      setLoading(false);
    }
  };

  const warm = async (row) => {
    const id = rowId(row);
    setWarming((w) => ({ ...w, [id]: 'busy' }));
    try {
      const res = await fetchWithRetry(`${API_BASE}${row.warm_path}`, {},
                                       { timeoutMs: API_COMPUTE_TIMEOUT_MS });
      if (!res.ok) {
        const json = await res.json().catch(() => null);
        throw new Error(json?.detail || `คำนวณไม่สำเร็จ (${res.status})`);
      }
      setWarming((w) => { const n = { ...w }; delete n[id]; return n; });
    } catch (err) {
      setWarming((w) => ({ ...w, [id]: err.message || 'คำนวณไม่สำเร็จ' }));
    }
  };

  const notReady = useMemo(() => (result?.rows || []).filter((r) => r.status !== 'ready'), [result]);

  // one at a time: each call can hold an Earth Engine job for minutes, and running
  // them together on the free server competes with real users
  const warmAll = async () => {
    for (const row of notReady) {
      await warm(row);
    }
    await check();
  };
  const warmOne = async (row) => { await warm(row); await check(); };

  const busy = Object.values(warming).includes('busy');
  const readyCount = (result?.rows || []).length - notReady.length;

  return (
    <section className="account__section">
      <h3 className="account__section-head">ความพร้อมของข้อมูล</h3>
      <p className="admin__hint">
        เลือกจังหวัด อำเภอ และปีที่ผู้ใช้จะเปิด รายการที่ยังไม่พร้อมจะทำให้คนแรกที่เปิด
        ต้องรอระบบคำนวณจากดาวเทียมหลายนาที กด &quot;คำนวณตอนนี้&quot; เพื่อเตรียมไว้ก่อน
      </p>

      <div className="admin__cache-form">
        <select
          className="admin__role-select" aria-label="จังหวัด" value={province}
          onChange={(e) => { setProvince(e.target.value); setDistrict(''); setResult(null); check(e.target.value, '', year); }}
        >
          <option value="">เลือกจังหวัด</option>
          {PROVINCES.map((p) => <option key={p} value={p}>{PROVINCE_TH[p]}</option>)}
        </select>
        <select
          className="admin__role-select" aria-label="อำเภอ" value={district}
          disabled={!result}
          onChange={(e) => { setDistrict(e.target.value); check(province, e.target.value, year); }}
        >
          <option value="">ทั้งจังหวัด (ไม่ดูอำเภอ)</option>
          {(result?.districts || []).map((d) => <option key={d.name} value={d.name}>{d.name_th}</option>)}
        </select>
        <select
          className="admin__role-select" aria-label="ปี" value={year}
          onChange={(e) => { const y = Number(e.target.value); setYear(y); check(province, district, y); }}
        >
          {YEARS.map((y) => <option key={y} value={y}>{yearLabel(y)}</option>)}
        </select>
      </div>

      {loading && <p className="admin__hint">กำลังตรวจ…</p>}
      {error && <p className="account__feedback is-error" role="status">{error}</p>}

      {result && (
        <>
          <p className="admin__hint" role="status">
            พร้อม {readyCount} จาก {result.rows.length} รายการ
          </p>
          <div className="admin__table-wrap">
            <table className="admin__table">
              <thead>
                <tr>
                  <th scope="col">ข้อมูล</th>
                  <th scope="col">ระดับ</th>
                  <th scope="col">สถานะ</th>
                  <th scope="col">เก็บเมื่อ</th>
                  <th scope="col">เตรียมไว้ก่อน</th>
                </tr>
              </thead>
              <tbody>
                {result.rows.map((r) => {
                  const w = warming[rowId(r)];
                  return (
                    <tr key={rowId(r)}>
                      <td>{r.label}</td>
                      <td>{LEVEL_TEXT[r.level]}</td>
                      <td>{STATUS_TEXT[r.status] || r.status}</td>
                      <td>{fmtDate(r.cached_at)}</td>
                      <td>
                        {r.status !== 'ready' && (
                          <button
                            className="account__btn" disabled={busy}
                            aria-label={`คำนวณ ${r.label} ระดับ${LEVEL_TEXT[r.level]}`}
                            onClick={() => warmOne(r)}
                          >
                            {w === 'busy' ? 'กำลังคำนวณ…' : 'คำนวณตอนนี้'}
                          </button>
                        )}
                        {w && w !== 'busy' && <span className="admin__hint">{w}</span>}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          {notReady.length > 1 && (
            <div className="account__actions">
              <button className="account__btn" disabled={busy} onClick={warmAll}>
                {busy ? 'กำลังคำนวณทีละรายการ…' : `คำนวณทั้ง ${notReady.length} รายการที่ยังไม่พร้อม`}
              </button>
              <span className="admin__hint">ทำทีละรายการ อาจใช้เวลารวมหลายนาที เปิดหน้านี้ทิ้งไว้ได้</span>
            </div>
          )}
        </>
      )}
    </section>
  );
}
