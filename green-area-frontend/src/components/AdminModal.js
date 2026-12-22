import { useEffect, useState } from 'react';

import { useAdmin } from '../hooks/useAdmin';
import { gisConfigured } from '../utils/gisClient';
import CacheStatusSection from './admin/CacheStatusSection';

const ROLE_OPTIONS = [
  { value: 'user',        label: 'ผู้ใช้ทั่วไป' },
  { value: 'gis_officer', label: 'เจ้าหน้าที่ GIS' },
  { value: 'admin',       label: 'ผู้ดูแลระบบ' },
];
const roleLabel = (role) => ROLE_OPTIONS.find((o) => o.value === role)?.label || role;

// ปิด GIS อยู่ = ไม่เสนอบทบาท "เจ้าหน้าที่ GIS" (ยังไม่มีหน้าให้ใช้ และฐานอาจยังไม่ได้รัน migration 058)
// แต่คนที่เป็นอยู่แล้วต้องเห็นบทบาทของตัวเองถูกต้อง ไม่อย่างนั้นช่องจะแสดงค่าอื่นแทน
const optionsFor = (role) => ROLE_OPTIONS.filter(
  (o) => o.value !== 'gis_officer' || role === 'gis_officer' || gisConfigured());

const fmtDate = (iso) => {
  if (!iso) return '—';
  try {
    return new Date(iso).toLocaleDateString('th-TH', { year: 'numeric', month: 'short', day: 'numeric' });
  } catch { return iso; }
};

// System administration — user roles and cached data.
// เปิดจากเมนูผู้ใช้ (ปุ่ม "จัดการระบบ") เฉพาะบัญชีที่มีบทบาทผู้ดูแลระบบ
//
// ทั้งสองงานนี้เดิมทำผ่านหน้าเว็บไม่ได้เลย — เปลี่ยนบทบาทต้องรัน SQL ใน Supabase
// ส่วนล้างแคชต้องยิง curl พร้อม X-Admin-Token หน่วยงานที่รับระบบไปใช้จึงต้องพึ่ง
// ผู้พัฒนาทุกครั้ง หน้านี้ปิดช่องว่างตรงนั้น
export default function AdminModal({ open, onClose }) {
  const { users, loading, error, loadUsers, setRole, clearCache } = useAdmin();

  const [busyId, setBusyId] = useState(null);
  const [note, setNote] = useState(null);          // { ok, text }
  const [pending, setPending] = useState(null);    // { user, role } รอผู้ดูแลระบบยืนยัน
  const [confirmClear, setConfirmClear] = useState(false);
  const [clearing, setClearing] = useState(false);

  useEffect(() => {
    if (open) {
      setNote(null);
      setPending(null);
      setConfirmClear(false);
      loadUsers();
    }
  }, [open, loadUsers]);

  if (!open) return null;

  const nameOf = (user) => user.display_name || user.email || user.id;

  // เลือกในช่องยังไม่เปลี่ยนจริง — ต้องกดยืนยันก่อน · เลือกค่าเดิมกลับ = ยกเลิก
  const onPickRole = (user, role) => {
    setNote(null);
    setPending(role === user.role ? null : { user, role });
  };

  const onConfirmRole = async () => {
    const { user, role } = pending;
    setBusyId(user.id);
    setNote(null);
    const res = await setRole(user.id, role);
    setBusyId(null);
    setPending(null);
    const name = nameOf(user);
    setNote(res.ok
      ? { ok: true, text: `เปลี่ยนบทบาทของ ${name} แล้ว` }
      : { ok: false, text: res.error });
  };

  const onClearCache = async () => {
    setClearing(true);
    setNote(null);
    const res = await clearCache();
    setClearing(false);
    setConfirmClear(false);
    setNote(res.ok ? { ok: true, text: res.message } : { ok: false, text: res.error });
  };

  return (
    <div className="modal-overlay">
      <button className="modal-overlay__backdrop" aria-label="ปิด" onClick={onClose} />
      <div className="modal admin-modal" role="dialog" aria-modal="true" aria-labelledby="admin-title">
        <div className="modal__head">
          <h2 id="admin-title" className="modal__title">จัดการระบบ</h2>
          <button className="modal__close" onClick={onClose} aria-label="ปิด">×</button>
        </div>

        <div className="modal__body">
          {note && (
            <p className={`account__feedback ${note.ok ? 'is-ok' : 'is-error'}`} role="status">
              {note.text}
            </p>
          )}

          <section className="account__section">
            <h3 className="account__section-head">ผู้ใช้งานและบทบาท</h3>
            <p className="admin__hint">
              ผู้ใช้ทั่วไปดูแผนที่และใช้ระบบวิเคราะห์ได้
              {gisConfigured() && ' เจ้าหน้าที่ GIS อัปโหลดและประมวลผลข้อมูล GIS ได้ด้วย'}
              {' '}ส่วนผู้ดูแลระบบเพิ่มสิทธิ์จัดการผู้ใช้และล้างข้อมูลที่จัดเก็บชั่วคราว
            </p>

            {loading && <p className="admin__hint">กำลังโหลด…</p>}
            {error && <p className="account__feedback is-error" role="status">{error}</p>}

            {users && users.length > 0 && (
              <div className="admin__table-wrap">
                <table className="admin__table">
                  <thead>
                    <tr>
                      <th scope="col">ผู้ใช้งาน</th>
                      <th scope="col">หน่วยงาน</th>
                      <th scope="col">สมัครเมื่อ</th>
                      <th scope="col">บทบาท</th>
                    </tr>
                  </thead>
                  <tbody>
                    {users.map((u) => (
                      <tr key={u.id}>
                        <td>
                          <span className="admin__name">
                            {u.display_name || '—'}
                            {u.is_me && <span className="admin__me-tag">คุณ</span>}
                          </span>
                          <span className="admin__email">{u.email || u.id}</span>
                        </td>
                        <td>{u.organization || '—'}</td>
                        <td>{fmtDate(u.created_at)}</td>
                        <td>
                          <select
                            className="admin__role-select"
                            value={pending?.user.id === u.id ? pending.role : u.role}
                            disabled={busyId !== null}
                            aria-label={`บทบาทของ ${nameOf(u)}`}
                            onChange={(e) => onPickRole(u, e.target.value)}
                          >
                            {optionsFor(u.role).map((o) => (
                              <option key={o.value} value={o.value}>{o.label}</option>
                            ))}
                          </select>
                          {pending?.user.id === u.id && (
                            <div className="admin__confirm" role="group" aria-label="ยืนยันการเปลี่ยนบทบาท">
                              <p role="alert">
                                เปลี่ยน {nameOf(u)} เป็น {roleLabel(pending.role)}? ผลจะมีทันทีเมื่อเขาโหลดหน้าใหม่
                              </p>
                              <button className="account__btn" onClick={onConfirmRole} disabled={busyId !== null}>
                                {busyId === u.id ? 'กำลังเปลี่ยน…' : 'ยืนยันเปลี่ยนบทบาท'}
                              </button>
                              <button className="account__btn" onClick={() => setPending(null)} disabled={busyId !== null}>
                                ยกเลิก
                              </button>
                            </div>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            {users && users.length === 0 && !loading && (
              <p className="admin__hint">ยังไม่มีผู้ใช้งานในระบบ</p>
            )}
          </section>

          <CacheStatusSection />

          <section className="account__section">
            <h3 className="account__section-head account__section-head--crit">
              ข้อมูลที่จัดเก็บชั่วคราว
            </h3>
            <p className="admin__hint">
              ล้างผลการคำนวณที่เก็บไว้ทั้งหมด ระบบจะคำนวณใหม่จากดาวเทียมเมื่อมีผู้เปิดดูครั้งถัดไป
              ซึ่งใช้เวลานานกว่าปกติจนกว่าจะเก็บครบอีกครั้ง
            </p>
            {!confirmClear ? (
              <button className="account__btn account__btn--crit" onClick={() => setConfirmClear(true)}>
                ล้างข้อมูลที่จัดเก็บชั่วคราว
              </button>
            ) : (
              <div className="account__actions">
                <span className="admin__hint">ยืนยันการล้างข้อมูลทั้งหมด?</span>
                <button className="account__btn account__btn--crit" onClick={onClearCache} disabled={clearing}>
                  {clearing ? 'กำลังล้าง…' : 'ยืนยัน'}
                </button>
                <button className="account__btn" onClick={() => setConfirmClear(false)} disabled={clearing}>
                  ยกเลิก
                </button>
              </div>
            )}
          </section>
        </div>
      </div>
    </div>
  );
}
