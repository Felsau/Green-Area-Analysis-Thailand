import { useCallback, useEffect, useRef, useState } from 'react';
import { API_BASE } from '../constants';
import { pushError, pushInfo } from '../utils/toast';
import { API_ERROR, apiErrorMessage, clientError, isAbortError } from '../utils/apiErrors';
import { fetchWithRetry } from '../utils/fetchRetry';

const NOTHING = { province: null, records: null, total: 0 };

// บันทึก/ลบถูกปฏิเสธ (4xx) คือยังไม่มีอะไรเปลี่ยนแน่นอน บอกเหตุผลที่ระบบให้มา
// ส่วนคำขอที่ขาดกลางทางอาจทำสำเร็จไปแล้ว ห้ามบอกว่า "ไม่สำเร็จ" เพราะผู้ใช้จะกดซ้ำแล้วได้สองรายการ
function changeErrorMessage(err, { failed, unsure }) {
  if (err?.kind === API_ERROR.CLIENT) {
    return err.detail || err.status === 401 || err.status === 429 ? apiErrorMessage(err) : `${failed} — ลองอีกครั้ง`;
  }
  return unsure;
}

// บันทึกการปลูกจริงของจังหวัดที่เลือก (/planting-records) ทุกบัญชีเห็นรายการเดียวกัน
export function usePlantingRecords() {
  // เก็บจังหวัดไว้คู่กับรายการเสมอ ผู้เรียกจะได้ไม่แสดงรายการใต้จังหวัดอื่น · records null = ยังไม่รู้ ไม่ใช่ไม่มี
  const [list, setList] = useState(NOTHING);
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);
  // ฟอร์มที่กรอกค้างไว้ { province, spot, values, error } · อยู่ที่นี่ ไม่ใช่ในแท็บ
  // เพราะแท็บหายจากจอทุกครั้งที่สลับไปดูอย่างอื่น สิ่งที่กรอกไว้ต้องไม่หายตาม
  const [draft, setDraft] = useState(null);
  const abortRef = useRef(null);
  const provinceRef = useRef(null);
  const shortRef = useRef(false);   // ที่แสดงอยู่ไม่ใช่ทั้งหมดของจังหวัด
  const knownRef = useRef(false);   // มีรายการของ provinceRef แล้ว
  const savingRef = useRef(false);  // กันแตะปุ่มบันทึกสองครั้งก่อนปุ่มจะถูกปิด

  const load = useCallback(async (province) => {
    if (!province) return;
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;
    const { signal } = controller;
    if (provinceRef.current !== province) {
      provinceRef.current = province;
      knownRef.current = false;
      setList({ ...NOTHING, province });
    }
    setLoading(true);
    setError(null);
    try {
      const res = await fetchWithRetry(
        `${API_BASE}/planting-records?province=${encodeURIComponent(province)}`, { signal });
      const json = await res.json().catch(() => null);
      if (signal.aborted) return;
      if (!res.ok) throw clientError(res, json);
      if (!Array.isArray(json?.data)) throw new Error('planting-records: คำตอบอ่านไม่ได้');
      const total = json.total ?? json.data.length;
      knownRef.current = true;
      shortRef.current = total > json.data.length;
      setList({ province, records: json.data, total });
    } catch (err) {
      if (isAbortError(err) || signal.aborted) return;
      console.error('list planting-records error:', err);
      setError(apiErrorMessage(err, 'ประวัติการปลูก'));
    } finally {
      if (abortRef.current === controller) {
        abortRef.current = null;
        setLoading(false);
      }
    }
  }, []);

  useEffect(() => () => abortRef.current?.abort(), []);

  // คืน { ok } และ { message } เมื่อไม่สำเร็จ เพื่อให้ฟอร์มค้างข้อความไว้ได้นานกว่า toast
  const save = useCallback(async (payload) => {
    if (savingRef.current) return { ok: false };
    savingRef.current = true;
    setSaving(true);
    try {
      // ห้ามยิงซ้ำเอง: คำขอที่ขาดกลางทางอาจถูกบันทึกแล้ว
      const res = await fetchWithRetry(`${API_BASE}/planting-records`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      }, { retryOnError: false });
      const json = await res.json().catch(() => null);
      if (!res.ok) throw clientError(res, json);
      pushInfo('บันทึกการปลูกแล้ว ดูได้ที่ประวัติการปลูกท้ายแท็บแนะนำจุดปลูก');
      // เปลี่ยนจังหวัดระหว่างรอ รายการต้องไม่ไปโผล่ในประวัติของจังหวัดใหม่
      if (payload.province === provinceRef.current) {
        const known = knownRef.current && json?.id != null;
        // โหลดใหม่ระหว่างรอ (เช่น สลับแท็บไปกลับ) อาจได้รายการนี้มาก่อนแล้ว ใส่ซ้ำจะดูเหมือนบันทึกสองครั้ง
        if (known) setList(prev => (prev.records.some(r => r.id === json.id)
          ? prev : { ...prev, records: [json, ...prev.records], total: prev.total + 1 }));
        // คำตอบของการโหลดที่ค้างอยู่อาจออกมาก่อนรายการนี้ ต้องโหลดใหม่ ไม่งั้นมันจะทับหาย
        if (!known || abortRef.current) load(payload.province);
      }
      return { ok: true };
    } catch (err) {
      if (isAbortError(err)) return { ok: false };  // ออกจากระบบไประหว่างรอ
      console.error('save planting-record error:', err);
      const message = changeErrorMessage(err, {
        failed: 'บันทึกการปลูกไม่สำเร็จ',
        unsure: 'ยังไม่แน่ใจว่าบันทึกแล้วหรือไม่ เพราะการเชื่อมต่อขัดข้อง — '
          + 'ดูที่ประวัติการปลูกท้ายแท็บแนะนำจุดปลูกก่อน ถ้ายังไม่มีรายการนี้ ให้กดบันทึกอีกครั้ง',
      });
      pushError(message);
      if (err?.kind !== API_ERROR.CLIENT && payload.province === provinceRef.current) load(payload.province);
      return { ok: false, message };
    } finally {
      savingRef.current = false;
      setSaving(false);
    }
  }, [load]);

  const remove = useCallback(async (id) => {
    try {
      const res = await fetchWithRetry(`${API_BASE}/planting-records/${id}`, { method: 'DELETE' }, { retryOnError: false });
      // 404 = ถูกลบไปก่อนแล้ว (อีกแท็บ หรือผู้ดูแลระบบ) ผลที่ผู้ใช้ต้องการเกิดขึ้นแล้ว
      if (!res.ok && res.status !== 404) throw clientError(res, await res.json().catch(() => null));
      setList(prev => (prev.records?.some(r => r.id === id)
        ? { ...prev, records: prev.records.filter(r => r.id !== id), total: prev.total - 1 } : prev));
      // แสดงไม่ครบอยู่: ลบไปแล้วต้องดึงรายการถัดไปขึ้นมาแทน ไม่งั้นลบจนหมดจอแล้วจะดูเหมือนไม่มีข้อมูล
      if (abortRef.current || shortRef.current) load(provinceRef.current);
      pushInfo(res.ok ? 'ลบบันทึกการปลูกแล้ว' : 'รายการนี้ถูกลบไปก่อนแล้ว');
      return true;
    } catch (err) {
      if (isAbortError(err)) return false;
      console.error('delete planting-record error:', err);
      pushError(changeErrorMessage(err, {
        failed: 'ลบบันทึกการปลูกไม่สำเร็จ',
        unsure: 'ยังไม่แน่ใจว่าลบแล้วหรือไม่ เพราะการเชื่อมต่อขัดข้อง — ถ้ายังเห็นรายการนี้ในประวัติการปลูก ให้ลบอีกครั้ง',
      }));
      if (err?.kind !== API_ERROR.CLIENT) load(provinceRef.current);
      return false;
    }
  }, [load]);

  return { ...list, loading, saving, error, draft, setDraft, load, save, remove };
}
