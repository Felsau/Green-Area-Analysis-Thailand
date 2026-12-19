import { useEffect, useMemo, useState } from 'react';
import { PROVINCE_TH } from '../../../constants';
import { sortFilterRanking } from '../../../utils/rankingRows';

// ตารางจัดอันดับครบทุกจังหวัดที่มีข้อมูล ซ่อนไว้จนกว่าผู้ใช้กดกาง
// ผู้ใช้มาหา "จังหวัดเราอยู่อันดับไหน" กับ "จังหวัดไหนขาดมากสุด" จึงมีช่องค้นชื่อ
// และคลิกชื่อจังหวัดเพื่อเปิดดูรายละเอียดต่อได้ทันที
// อันดับใช้เลขเดียวกับรายการห้าจังหวัดด้านบน (1 = พื้นที่สีเขียวต่อคนน้อยที่สุด)
// ไม่มีคอลัมน์เทียบ 10 m²/คน: ตัวชี้วัดนี้นับพืชพรรณทุกชนิดในเขตเมือง ทุกจังหวัดจึงสูงกว่า 10
// คอลัมน์นั้นจะขึ้นค่าเดียวกันทุกแถวและอ่านเหมือนคำตัดสินว่าถึงเป้าแล้ว

// จำสถานะไว้ในหน่วยความจำของหน้าเว็บ: กดชื่อจังหวัดแล้วกด "← ดูภาพรวมประเทศ"
// แผงภาพรวมถูกถอดแล้วสร้างใหม่ ถ้าเก็บใน useState ตารางจะหุบและคำค้นหาย
// ไม่ใช้ localStorage/sessionStorage (ต้องแก้นโยบายคุกกี้) รีเฟรชหน้าแล้วเริ่มใหม่
const INITIAL = { open: false, query: '', sort: { key: 'rank', dir: 'asc' } };
let remembered = INITIAL;
export const resetFullRankingMemory = () => { remembered = INITIAL; };

const nameOf = (p) => PROVINCE_TH[p] || p;
const fmt = (v, digits) => (typeof v === 'number' ? v.toFixed(digits) : '—');
const fmtInt = (v) => (typeof v === 'number' ? Math.round(v).toLocaleString('th-TH') : '—');

const COLUMNS = [
  { key: 'rank', label: 'อันดับ (1 = น้อยสุด)', render: (r) => String(r.rank).padStart(2, '0') },
  { key: 'province', label: 'จังหวัด' },
  { key: 'm2_per_person_urban', label: 'm²/คน', render: (r) => fmt(r.m2_per_person_urban, 1) },
  { key: 'green_share_in_urban_pct', label: 'สีเขียวในเมือง %', render: (r) => fmt(r.green_share_in_urban_pct, 1) },
  { key: 'ndvi_mean_urban', label: 'NDVI ในเมือง', render: (r) => fmt(r.ndvi_mean_urban, 3) },
  { key: 'population_urban', label: 'ประชากรในเมือง', render: (r) => fmtInt(r.population_urban) },
];

export default function FullRankingTable({ rankingData, year, totalProvinces, onSelectProvince }) {
  const [open, setOpen] = useState(remembered.open);
  const [query, setQuery] = useState(remembered.query);
  const [sort, setSort] = useState(remembered.sort);

  useEffect(() => { remembered = { open, query, sort }; }, [open, query, sort]);

  const rows = useMemo(
    () => sortFilterRanking(rankingData, { ...sort, query }, nameOf),
    [rankingData, sort, query],
  );

  const onSort = (key) => setSort((s) => (s.key === key
    ? { key, dir: s.dir === 'asc' ? 'desc' : 'asc' }
    : { key, dir: 'asc' }));

  return (
    <section className="section">
      <button
        type="button"
        className="btn btn--sm"
        aria-expanded={open}
        onClick={() => setOpen((o) => !o)}
      >
        {open ? 'ซ่อนตารางทุกจังหวัด' : `ดูอันดับทั้งหมด ${rankingData.length} จังหวัด`}
      </button>
      {open && (
        <div className="full-rank">
          <div className="helper">
            ปี {year} คิดเฉพาะเขตเมืองของแต่ละจังหวัด มีข้อมูล {rankingData.length} จาก {totalProvinces} จังหวัด
          </div>
          <input
            className="field full-rank__search"
            type="search"
            placeholder="ค้นชื่อจังหวัด"
            aria-label="ค้นชื่อจังหวัด"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
          <div className="full-rank__scroll">
            <table className="full-rank__table">
              <thead>
                <tr>
                  {COLUMNS.map((c) => {
                    const active = sort.key === c.key;
                    return (
                      <th
                        key={c.key}
                        aria-sort={active ? (sort.dir === 'asc' ? 'ascending' : 'descending') : 'none'}
                      >
                        <button type="button" onClick={() => onSort(c.key)}>
                          {c.label}{active ? (sort.dir === 'asc' ? ' ▲' : ' ▼') : ''}
                        </button>
                      </th>
                    );
                  })}
                </tr>
              </thead>
              <tbody>
                {rows.map((r) => (
                  <tr key={r.province}>
                    {COLUMNS.map((c) => (
                      <td key={c.key}>
                        {c.key === 'province' ? (
                          <button
                            type="button"
                            className="full-rank__link"
                            title="เปิดดูจังหวัดนี้"
                            onClick={() => onSelectProvince?.(r.province)}
                          >
                            {nameOf(r.province)}
                          </button>
                        ) : c.render(r)}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {rows.length === 0 && <div className="helper">ไม่พบจังหวัดที่ค้น</div>}
          <div className="helper">กดชื่อจังหวัดเพื่อเปิดดูรายละเอียด กดหัวคอลัมน์เพื่อเรียง</div>
        </div>
      )}
    </section>
  );
}
