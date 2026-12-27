import { useEffect, useRef, useState } from 'react';
import LoadErrorNote from '../../ui/LoadErrorNote';
import { formatPlantingDate, formatRecordedAt } from '../../../utils/plantingRecord';

const count = (n) => Number(n).toLocaleString('th-TH');

// ชื่อเขตของกรุงเทพฯ มีคำว่า "เขต" มาในข้อมูลแล้ว จังหวัดอื่นมีแต่ชื่ออำเภอเปล่า ๆ
const districtLabel = (name) => (name.startsWith('เขต') ? name : `อำเภอ${name}`);

function PlantingRecordRow({ record, districtNames, isAdmin, onRemove }) {
  const [step, setStep] = useState('idle');  // idle | confirm | deleting
  const deleteButton = useRef(null);
  const asked = useRef(false);
  // ปุ่มที่โฟกัสอยู่หายไปพร้อมกล่องยืนยัน คืนโฟกัสให้ปุ่มลบ ไม่งั้นคนใช้แป้นพิมพ์ต้องไล่จากบนสุดใหม่
  useEffect(() => {
    if (step === 'idle' && asked.current) deleteButton.current?.focus();
    asked.current = step !== 'idle';
  }, [step]);
  const { species, quantity, location } = record;
  const position = location && `${location.lat.toFixed(4)}, ${location.lng.toFixed(4)}`;
  const recordedAt = formatRecordedAt(record.created_at);

  const confirm = async () => {
    setStep('deleting');
    await onRemove(record.id);
    setStep('idle');  // ลบสำเร็จแถวนี้หายไปแล้ว มาถึงตรงนี้มีผลเฉพาะตอนลบไม่ได้
  };

  return (
    <li className="plant-row">
      <div className="plant-row__title">
        {species} {count(quantity)} ต้น
        {record.mine && <span className="saved-item__badge">ของฉัน</span>}
      </div>
      <div>
        {record.planting_date && <>ปลูกเมื่อ {formatPlantingDate(record.planting_date)} </>}
        {record.tree_age != null && <>อายุ {count(record.tree_age)} ปี ณ วันที่บันทึก</>}
      </div>
      <div>
        {record.district && <>{districtNames?.[record.district] ? districtLabel(districtNames[record.district]) : record.district} </>}
        {position && (
          <a href={`https://www.google.com/maps?q=${location.lat},${location.lng}`} target="_blank" rel="noreferrer"
            title="เปิดใน Google Maps">พิกัด {position}</a>
        )}
      </div>
      <div className="plant-row__foot">
        <span>{recordedAt && `บันทึกเมื่อ ${recordedAt}`}</span>
        {(record.mine || isAdmin) && step === 'idle' && (
          <button className="btn--text" ref={deleteButton} onClick={() => setStep('confirm')}
            aria-label={`ลบบันทึก ${species} ${count(quantity)} ต้น`}>ลบ</button>
        )}
      </div>
      {step !== 'idle' && (
        <div className="plant-row__confirm" role="group" aria-label="ยืนยันการลบ">
          <span>{record.mine ? 'ลบรายการนี้หรือไม่' : 'รายการนี้เป็นของผู้ใช้คนอื่น ลบหรือไม่'} ลบแล้วกู้คืนไม่ได้</span>
          <button className="btn btn--sm" onClick={confirm} disabled={step === 'deleting'}>
            {step === 'deleting' ? 'กำลังลบ…' : 'ยืนยันลบ'}
          </button>
          <button className="btn btn--sm" autoFocus onClick={() => setStep('idle')} disabled={step === 'deleting'}>ยกเลิก</button>
        </div>
      )}
    </li>
  );
}

// โหลดเมื่อส่วนนี้ขึ้นจอ จึงไม่มีคำขอเพิ่มสำหรับคนที่ไม่ได้เปิดแท็บแนะนำจุดปลูก
export default function PlantingHistory({
  province, records, total, loading, error, isAdmin, districtNames, onLoad, onRemove,
}) {
  useEffect(() => { onLoad(province); }, [province, onLoad]);
  const section = useRef(null);
  const remove = async (id) => { if (await onRemove(id)) section.current?.focus(); };

  return (
    <section className="section plant-history" aria-label="ประวัติการปลูก" ref={section} tabIndex={-1}>
      <div className="section__head">
        <span className="section__title">ประวัติการปลูก</span>
        {records && <span className="section__meta">{count(total)} รายการ</span>}
      </div>
      <div className="helper">
        ผู้ใช้ที่เข้าสู่ระบบทุกคนเห็นรายการนี้ โดยไม่เห็นชื่อผู้บันทึก ข้อมูลเป็นไปตามที่ผู้บันทึกกรอก ระบบไม่ได้ไปตรวจที่ปลูกจริง
      </div>

      {!loading && (
        <LoadErrorNote message={error} partial={records?.length > 0} onRetry={() => onLoad(province)} />
      )}
      {/* ยังไม่รู้ว่ามีกี่รายการ ห้ามบอกว่ายังไม่มี */}
      {!records && !error && <div className="helper" role="status">กำลังโหลดประวัติการปลูก…</div>}

      {records?.length === 0 && total === 0 && (
        <div className="empty">
          <strong>ยังไม่มีบันทึกการปลูกในจังหวัดนี้</strong><br />
          ถ้าปลูกแล้ว ให้กดวิเคราะห์เพื่อดูจุดที่ควรปลูก แล้วกด “บันทึกการปลูก” ใต้จุดที่ปลูก
        </div>
      )}
      {records?.length > 0 && (
        <>
          {total > records.length && (
            <div className="helper">แสดงรายการล่าสุดกับรายการของคุณทั้งหมด รวม {count(records.length)} จาก {count(total)} รายการ</div>
          )}
          <ul className="plant-list">
            {records.map(record => (
              <PlantingRecordRow key={record.id} record={record} districtNames={districtNames}
                isAdmin={isAdmin} onRemove={remove} />
            ))}
          </ul>
        </>
      )}
    </section>
  );
}
