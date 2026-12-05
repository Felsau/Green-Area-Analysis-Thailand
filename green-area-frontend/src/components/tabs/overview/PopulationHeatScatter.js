// ประชากรเทียบอุณหภูมิ (คอมเมนต์อาจารย์ 27 พ.ย. 2569) — กราฟจุดหนึ่งจุดต่อจังหวัด
// x = ความหนาแน่นประชากรเขตเมือง (คน/km²) จาก /analysis/ranking
// y = อุณหภูมิผิวเฉลี่ยทั้งจังหวัด (°C) จาก /timelapse/lst/provinces ปีเดียวกัน
// อ่านจากแคชอย่างเดียว ไม่สั่งคำนวณ GEE ใหม่ จังหวัดที่ขาดค่าใดค่าหนึ่งไม่ถูกวาด
import { useEffect, useMemo, useState } from 'react';
import {
  ScatterChart, Scatter, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid,
} from 'recharts';
import { API_BASE, PROVINCE_TH } from '../../../constants';
import { fetchWithRetry } from '../../../utils/fetchRetry';
import { Note } from '../../ui/Metric';
import { joinPopulationLst, pearson, spearman } from '../../../utils/sufficiency';

const fmtInt = (v) => Math.round(v).toLocaleString('th');

function PointTooltip({ active, payload }) {
  if (!active || !payload?.length) return null;
  const p = payload[0].payload;
  return (
    <div style={{ background: '#fff', border: '1px solid #cdd1ca', borderRadius: 3, fontSize: 12, padding: '4px 8px' }}>
      <div style={{ fontWeight: 600 }}>{PROVINCE_TH[p.province] || p.province}</div>
      <div>{fmtInt(p.density)} คน/km² (เขตเมือง)</div>
      <div>{p.lst.toFixed(1)}°C (ทั้งจังหวัด)</div>
    </div>
  );
}

export default function PopulationHeatScatter({ rankingData = [], year }) {
  const [lst, setLst] = useState(null);       // { [province]: { [year]: °C } }
  const [state, setState] = useState('idle'); // idle | loading | error | ready

  useEffect(() => {
    if (!rankingData.length || year == null) return undefined;
    const controller = new AbortController();
    setState('loading');
    fetchWithRetry(
      `${API_BASE}/timelapse/lst/provinces?start_year=${year}&end_year=${year}`,
      { signal: controller.signal },
    )
      .then(r => (r.ok ? r.json() : Promise.reject(new Error(`HTTP ${r.status}`))))
      .then(d => { setLst(d.data || {}); setState('ready'); })
      .catch(e => { if (e.name !== 'AbortError') setState('error'); });
    return () => controller.abort();
  }, [rankingData.length, year]);

  const points = useMemo(
    () => (lst ? joinPopulationLst(rankingData, lst, year) : []),
    [rankingData, lst, year],
  );
  const r = useMemo(() => pearson(points.map(p => p.density), points.map(p => p.lst)), [points]);
  const rho = useMemo(() => spearman(points.map(p => p.density), points.map(p => p.lst)), [points]);

  if (!rankingData.length) return null;

  return (
    <section className="section" aria-label="ประชากรเทียบอุณหภูมิผิว">
      <div className="section__head">
        <span className="section__title">ประชากรเทียบอุณหภูมิผิว ปี {year}</span>
        {state === 'ready' && <span className="section__meta">{points.length} จังหวัด</span>}
      </div>

      {state === 'loading' && <div className="helper">กำลังโหลดอุณหภูมิผิว…</div>}
      {state === 'error' && <div className="helper">โหลดอุณหภูมิผิวไม่สำเร็จ ลองโหลดอันดับใหม่อีกครั้ง</div>}
      {state === 'ready' && points.length === 0 && (
        <div className="helper">ยังไม่มีอุณหภูมิผิวของปี {year} ในแคช</div>
      )}

      {state === 'ready' && points.length > 0 && (
        <>
          <div style={{ border: '1px solid var(--rule)', background: 'var(--surface)', padding: '8px 4px 0' }}>
            <ResponsiveContainer width="100%" height={220}>
              <ScatterChart margin={{ top: 10, right: 12, left: -6, bottom: 4 }}>
                <CartesianGrid stroke="#eef0ec" />
                <XAxis
                  type="number" dataKey="density" name="ความหนาแน่น" scale="log" domain={['auto', 'auto']}
                  tick={{ fill: '#6b736d', fontSize: 10 }}
                  axisLine={{ stroke: '#cdd1ca' }} tickLine={false}
                  tickFormatter={fmtInt}
                />
                <YAxis
                  type="number" dataKey="lst" name="LST" unit="°C" domain={['auto', 'auto']}
                  tick={{ fill: '#6b736d', fontSize: 10 }}
                  axisLine={false} tickLine={false}
                />
                <Tooltip cursor={{ strokeDasharray: '3 3' }} content={<PointTooltip />} />
                <Scatter data={points} fill="#1f6f43" />
              </ScatterChart>
            </ResponsiveContainer>
          </div>
          <div className="helper" style={{ marginTop: 4 }}>
            แกนนอนคือคนต่อ km² ในเขตเมือง (สเกลลอการิทึม) แกนตั้งคืออุณหภูมิผิวเฉลี่ยทั้งจังหวัด
          </div>

          <div className="kv-row" style={{ marginTop: 10 }}>
            <div className="kv">
              <div className="kv__label">Pearson r</div>
              <div className="kv__value">{r == null ? '—' : r.toFixed(2)}</div>
            </div>
            <div className="kv">
              <div className="kv__label">Spearman ρ</div>
              <div className="kv__value">{rho == null ? '—' : rho.toFixed(2)}</div>
            </div>
          </div>

          <Note label="ข้อควรระวัง">
            ค่าสหสัมพันธ์บอกแค่ว่าสองค่าขึ้นลงไปด้วยกันมากน้อยเพียงใด ไม่ได้บอกว่าประชากรเป็นสาเหตุของความร้อน
            อุณหภูมิเป็นค่าเฉลี่ยทั้งจังหวัด ส่วนประชากรเป็นค่าเฉพาะเขตเมือง
            และประชากรมาจาก WorldPop ปีเดียวที่ระบบตั้งไว้ (ปัจจุบันคือปี 2020) ไม่ใช่ปี {year}
          </Note>
        </>
      )}
    </section>
  );
}
