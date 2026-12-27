// ค่าทีละปีเป็นตาราง พร้อมปุ่มเปิดดูว่าค่านั้นมาจากภาพชุดไหน · ใช้ปุ่มแทนการแตะจุดบนกราฟ
// เพราะจุดเล็กเกินไปสำหรับนิ้ว และแป้นพิมพ์ไปไม่ถึง
import { useEffect, useRef, useState } from 'react';
import LoadErrorNote from '../../ui/LoadErrorNote';
import { MONTHS_TH, formatImageTime, formatTrendValue, imageCountNote, trendGapText } from '../../../utils/trendResult';

const count = (n) => Number(n).toLocaleString('th-TH');

function ImageList({ images }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <button type="button" className="btn btn--sm" aria-expanded={open} onClick={() => setOpen(!open)}>
        {open ? 'ซ่อนรายการภาพ' : `ดูรายการภาพทั้ง ${count(images.length)} ภาพ`}
      </button>
      {open && (
        // เลื่อนดูด้วยแป้นพิมพ์ได้เพราะรับโฟกัส
        <ol className="trend-images__scenes" tabIndex={0} aria-label="รายการภาพที่ใช้">
          {images.map(i => (
            <li key={i.id}>
              {/* dateTime เก็บเวลาต้นฉบับ (UTC) ไว้ตรวจย้อนกลับ */}
              <time dateTime={i.time}>{formatImageTime(i.time)}</time> เมฆ {i.cloud_pct.toFixed(1)}%
              <div className="trend-images__id">{i.id}</div>
            </li>
          ))}
        </ol>
      )}
    </>
  );
}

function ImageDetail({ info, row, metric, unfinished }) {
  const { quality } = row ?? {};
  const note = imageCountNote({ used: row?.imagesUsed, listed: info.image_count, unfinished });
  const missing = info.missing_months;
  return (
    <>
      <dl className="trend-images__list">
        <dt>ค่าของจุดนี้</dt><dd>{formatTrendValue(metric, row?.[metric])}</dd>
        <dt>สถานะ</dt><dd>{unfinished ? 'ค่าจริง แต่ภาพยังไม่ครบ' : 'ค่าจริงจากภาพดาวเทียม'}</dd>
        <dt>ดาวเทียม</dt><dd>{info.source}{info.sensor && ` เซนเซอร์ ${info.sensor}`}</dd>
        {info.total_count != null && <><dt>ภาพทั้งหมด</dt><dd>{count(info.total_count)} ภาพ</dd></>}
        <dt>ผ่านการคัดกรอง</dt><dd>{count(info.image_count)} ภาพ</dd>
        <dt>เกณฑ์เมฆ</dt><dd>ใช้เฉพาะภาพที่มีเมฆน้อยกว่า {info.cloud_limit_pct}%</dd>
        {info.image_count > 0 && (
          <>
            <dt>ภาพแรก</dt><dd>{formatImageTime(info.first_image)}</dd>
            <dt>ภาพสุดท้าย</dt><dd>{formatImageTime(info.last_image)}</dd>
          </>
        )}
        {missing && (
          <>
            <dt>เดือนที่ไม่มีภาพ</dt>
            <dd>{missing.length ? missing.map(m => MONTHS_TH[m - 1]).join(', ') : `มีภาพครบทุกเดือน${unfinished ? 'ที่จบแล้ว' : ''}`}</dd>
          </>
        )}
        {quality && (
          <>
            <dt>คุณภาพข้อมูล NDVI</dt>
            <dd>{quality.uncertainty != null && `คลาดเคลื่อนได้ราว ±${(2 * quality.uncertainty).toFixed(3)} `}{quality.label}</dd>
          </>
        )}
      </dl>
      {info.image_count > 0 && <div>เวลาที่แสดงเป็นเวลาประเทศไทย (UTC+7)</div>}
      {note && <div>{note}</div>}
      {info.images?.length > 0 && <ImageList images={info.images} />}
    </>
  );
}

function ImagePanel({ detail, row, metric, month, unfinished, onRetry, onClose }) {
  const { year, loading, error, info } = detail;
  const when = month ? `เดือน${MONTHS_TH[month - 1]} ${year}` : `ปี ${year}`;
  const panel = useRef(null);
  // กล่องอยู่ใต้ตาราง บนมือถืออาจพ้นจอไปแล้ว เลื่อนให้เห็นทั้งตอนเปิดและตอนข้อมูลมาถึง
  useEffect(() => { panel.current?.scrollIntoView?.({ block: 'nearest' }); }, [loading]);
  return (
    <div id="trend-images" className="note" role="region" aria-label={`ภาพที่ใช้ ${when}`} aria-live="polite" ref={panel}>
      <div className="trend-images__head">
        <strong>ภาพที่ใช้ {when}</strong>
        <button type="button" className="btn btn--sm" onClick={onClose}>ปิด</button>
      </div>
      {loading && <div>กำลังค้นรายการภาพ อาจใช้เวลาสักครู่</div>}
      {error && <LoadErrorNote message={error} onRetry={onRetry} />}
      {info && <ImageDetail info={info} row={row} metric={metric} unfinished={unfinished} />}
    </div>
  );
}

export default function TrendPoints({ data, unfinished, gaps, forecast = [], metric, month, detail, onOpen, onClose }) {
  const rows = [...data, ...gaps].sort((a, b) => a.year - b.year);
  const buttons = useRef({});
  // ปุ่มปิดหายไปพร้อมกล่อง คืนโฟกัสให้ปุ่มของปีนั้น คนใช้แป้นพิมพ์จะได้ไม่ต้องไล่จากบนสุดใหม่
  const close = () => { buttons.current[detail.year]?.focus(); onClose(); };
  return (
    <>
      <table className="trend-table">
        <thead>
          <tr><th scope="col">ปี</th><th scope="col">ค่า</th><th scope="col">ที่มาของค่า</th></tr>
        </thead>
        <tbody>
          {rows.map(r => (
            <tr key={r.year}>
              <th scope="row">{r.year}</th>
              <td>
                {r.reason ? trendGapText(r.reason) : formatTrendValue(metric, r[metric])}
                {unfinished.includes(r.year) && ' (ภาพยังไม่ครบ)'}
              </td>
              <td>
                {!r.reason && (
                  <button
                    type="button" className="btn btn--sm" aria-label={`ดูภาพที่ใช้ ปี ${r.year}`}
                    ref={el => { buttons.current[r.year] = el; }}
                    aria-expanded={detail?.year === r.year}
                    onClick={() => (detail?.year === r.year ? onClose() : onOpen(r.year))}
                  >
                    ดูภาพที่ใช้
                  </button>
                )}
              </td>
            </tr>
          ))}
          {forecast.map(p => (
            <tr key={`forecast-${p.x}`} className="trend-table__forecast">
              <th scope="row">{p.x}</th>
              <td>{formatTrendValue(metric, p.value)}</td>
              <td>ค่าที่คาดไว้</td>
            </tr>
          ))}
        </tbody>
      </table>
      {detail && (
        <ImagePanel
          key={detail.year}
          detail={detail} row={data.find(d => d.year === detail.year)} metric={metric} month={month}
          unfinished={unfinished.includes(detail.year)}
          onRetry={() => onOpen(detail.year)} onClose={close}
        />
      )}
    </>
  );
}
