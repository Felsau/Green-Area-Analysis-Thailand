import { useEffect, useState } from 'react';
import { gisRequest } from '../utils/gisClient';

const PART_STATUS_LABELS = {
  counted: 'นับแล้ว',
  pending: 'ยังตรวจ/เตรียมไม่เสร็จ',
  failed: 'ล้มเหลว',
  withdrawn: 'ถูกถอน',
};

const REASON_LABELS = {
  SET_PART_PENDING: 'มีส่วนที่ยังตรวจหรือเตรียมข้อมูลไม่เสร็จ',
  SET_PART_FAILED: 'มีส่วนที่ล้มเหลวและยังไม่ถูกถอน',
  SET_AREA_UNKNOWN: 'ยังไม่ทราบพื้นที่บางส่วน',
  BOUNDARY_OUTSIDE_AREA_REVIEW_REQUIRED: 'พื้นที่นอกเขตจังหวัดทั้งชุดเกินเกณฑ์ ต้องตรวจทาน',
};

// Render multi-part LDD provincial set status only when the dataset has set parts.
export default function LddSetStatus({ dataset, version }) {
  const [status, setStatus] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (!dataset?.id || dataset.kind !== 'ldd_shapefile') return;
    const abort = new AbortController();
    setStatus(null);
    setError(null);
    gisRequest(`/datasets/${dataset.id}/ldd-set-status`, { signal: abort.signal })
      .then(value => { if (!abort.signal.aborted) setStatus(value); })
      .catch(err => { if (!abort.signal.aborted) setError(err); });
    return () => abort.abort();
  }, [dataset?.id, dataset?.kind, version]);

  if (error) {
    return <p role="alert" className="gis-error">{error.message || 'โหลดข้อมูลไม่สำเร็จ'}</p>;
  }

  const partStatus = Array.isArray(status?.part_status) ? status.part_status : [];
  const failedFiles = Array.isArray(status?.failed_files) ? status.failed_files : [];
  const withdrawnParts = Array.isArray(status?.withdrawn_parts) ? status.withdrawn_parts : [];
  const reasons = Array.isArray(status?.reasons) ? status.reasons : [];
  const hasSetParts = Boolean(
    status && (status.parts > 0 || partStatus.length > 0 || failedFiles.length > 0 || withdrawnParts.length > 0)
  );
  if (!hasSetParts) return null;

  // Parts in the set exclude withdrawn ones; the withdrawn count is shown apart.
  const withdrawnCount = partStatus.filter(part => part.status === 'withdrawn').length;
  const activeCount = partStatus.length - withdrawnCount;
  const shareReady = Number.isFinite(status.share);
  const shareText = shareReady ? `${(status.share * 100).toFixed(2)}%` : 'ยังคำนวณไม่ได้';
  const outsideAreaText = Number.isFinite(status.outside_area_m2)
    ? `${status.outside_area_m2.toLocaleString('en-US')} ตร.ม.`
    : null;
  const shareMaxPercent = Number.isFinite(status.share_max) ? Number((status.share_max * 100).toFixed(4)) : '—';
  const minM2 = status.min_m2 ?? '—';

  return (
    <section className="gis-edition" aria-label="สถานะชุดข้อมูล LDD หลายไฟล์">
      <h4>สถานะชุดจังหวัด (LDD หลายไฟล์)</h4>
      <p>
        <span className={`gis-status ${status.flagged ? 'gis-status--failed' : 'gis-status--validated'}`}>
          {status.flagged ? 'ชุดยังไม่พร้อม' : 'ชุดครบ ไม่มีธง'}
        </span>
      </p>
      <p>
        จำนวนส่วนในชุด: {activeCount} ส่วน{withdrawnCount > 0 ? ` (ถอนแล้ว ${withdrawnCount} ส่วน)` : ''} · นับรวมในชุดแล้ว{' '}
        {Number(status.parts) || 0} ส่วน
      </p>
      <p>
        พื้นที่นอกเขตจังหวัดทั้งชุด: {shareText}
        {outsideAreaText ? ` (${outsideAreaText})` : ''}
      </p>
      <p className="gis-help">เกณฑ์: เกิน {shareMaxPercent}% และเกิน {minM2} ตร.ม.</p>

      {reasons.length > 0 && (
        <ul>
          {reasons.map(code => (
            <li key={code}>{REASON_LABELS[code] || code}</li>
          ))}
        </ul>
      )}

      {partStatus.length > 0 && (
        <div className="gis-table-wrap">
          <table>
            <thead>
              <tr>
                <th>ส่วนของชุด</th>
                <th>สถานะ</th>
                <th>อัปโหลดเมื่อ</th>
              </tr>
            </thead>
            <tbody>
              {partStatus.map((part, index) => (
                <tr key={part.edition_id || `${part.set_part}-${index}`}>
                  <td>{part.set_part}</td>
                  <td>{PART_STATUS_LABELS[part.status] || part.status}</td>
                  <td>{part.uploaded_at || '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {failedFiles.length > 0 && (
        <div>
          <h5>ไฟล์ที่ล้มเหลวในชุด</h5>
          <div className="gis-table-wrap">
            <table>
              <thead>
                <tr>
                  <th>ส่วนของชุด</th>
                  <th>รหัสข้อผิดพลาด</th>
                  <th>ผลต่อชุด</th>
                </tr>
              </thead>
              <tbody>
                {failedFiles.map((file, index) => (
                  <tr key={file.job_id || file.edition_id || `${file.set_part}-${index}`}>
                    <td>{file.set_part}</td>
                    <td>{file.report_error_code || file.job_error_code || '—'}</td>
                    <td>{file.blocking ? 'บล็อกชุด จนกว่าจะถอนไฟล์นี้' : 'ไม่บล็อก มีไฟล์ที่ผ่านแล้วในส่วนนี้'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {withdrawnParts.length > 0 && (
        <p>ส่วนที่ถูกถอน: {withdrawnParts.join(', ')}</p>
      )}

      {(partStatus.some(part => part.edition_id) || failedFiles.some(file => file.edition_id)) && (
        <details className="gis-technical">
          <summary>รายละเอียดทางเทคนิค</summary>
          <ul>
            {partStatus.filter(part => part.edition_id).map((part, index) => (
              <li key={`part-${part.edition_id}-${index}`}>{part.set_part} · รหัสฉบับ: {part.edition_id}</li>
            ))}
            {failedFiles.filter(file => file.edition_id).map((file, index) => (
              <li key={`failed-${file.edition_id}-${index}`}>{file.set_part} (ไฟล์ที่ล้มเหลว) · รหัสฉบับ: {file.edition_id}</li>
            ))}
          </ul>
        </details>
      )}
    </section>
  );
}
