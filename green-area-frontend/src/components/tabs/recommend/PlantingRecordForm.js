import { useEffect, useId, useRef, useState } from 'react';
import {
  MAX_SPECIES_LENGTH, checkPlantingForm, formatPlantingDate, splitCoordinatePair, todayInThailand,
} from '../../../utils/plantingRecord';

// ฟอร์มบันทึกการปลูกจริง เปิดใต้จุดที่เลือก · ค่าที่กรอกอยู่กับผู้เรียก (values/onChange)
// เพื่อให้ย้ายไปอีกจุดแล้วไม่ต้องกรอกพันธุ์ไม้กับจำนวนใหม่
export default function PlantingRecordForm({
  spotNumber, values, onChange, suggestions = [], saving, saveError, onSubmit, onCancel, focusOnOpen = true,
}) {
  const id = useId();
  const formRef = useRef(null);
  const [errors, setErrors] = useState(null);  // null = ยังไม่เคยกดบันทึก อย่าเพิ่งฟ้องช่องที่ยังไม่ถึง

  // ปุ่มที่กดเปิดหายไปแล้ว ย้ายโฟกัสมาที่ฟอร์ม ไม่ใช่ช่องแรก แป้นพิมพ์มือถือจะได้ไม่เด้งบังฟอร์ม
  // กลับมาจากแท็บอื่นแล้วเจอฟอร์มที่กรอกค้าง ไม่ได้กดเปิดเอง จึงไม่ดึงโฟกัส
  useEffect(() => { if (focusOnOpen) formRef.current?.focus(); }, []);  // eslint-disable-line react-hooks/exhaustive-deps

  const check = (next) => checkPlantingForm(next, {
    dateIncomplete: !!formRef.current?.elements.plantingDate.validity?.badInput,
  });
  const change = (patch) => {
    const next = { ...values, ...patch };
    onChange(next);
    if (errors) setErrors(check(next).errors);
  };
  // พิกัดคู่จาก Google Maps ลงสองช่องเมื่อวางหรือเมื่อออกจากช่อง
  // ไม่แยกระหว่างพิมพ์ เพราะพิมพ์ลองจิจูดได้ตัวเดียวก็จะถูกตัดไปแล้ว
  const positionHandlers = (key) => ({
    onChange: e => change({ [key]: e.target.value }),
    onPaste: e => {
      const pair = splitCoordinatePair(e.clipboardData.getData('text'));
      if (pair) { e.preventDefault(); change(pair); }
    },
    onBlur: e => { const pair = splitCoordinatePair(e.target.value); if (pair) change(pair); },
  });

  const submit = (event) => {
    event.preventDefault();
    if (saving) return;
    // กด Enter ทั้งที่ยังอยู่ในช่อง พิกัดคู่จึงยังไม่ถูกแยก
    const pair = splitCoordinatePair(values.lat) ?? splitCoordinatePair(values.lng);
    const all = { ...values, ...pair };
    if (pair) onChange(all);
    const result = check(all);
    setErrors(result.errors);
    const [first] = Object.keys(result.errors);
    if (first) formRef.current.elements[first === 'when' ? 'plantingDate' : first].focus();
    else onSubmit(result.record);
  };

  const field = (name, { hint, group } = {}) => {
    const wrong = errors?.[name] || (group && errors?.[group]);
    return {
      name, id: `${id}-${name}`, className: 'field', value: values[name], disabled: saving,
      'aria-invalid': wrong ? true : undefined,
      'aria-describedby': [
        errors?.[name] && `${id}-${name}-error`,
        group && errors?.[group] && `${id}-${group}-error`,
        hint && `${id}-${hint}-hint`,
      ].filter(Boolean).join(' ') || undefined,
    };
  };
  const problem = (name) => errors?.[name] && (
    <div className="plant-form__error" id={`${id}-${name}-error`}>{errors[name]}</div>
  );
  const problems = Object.values(errors ?? {});

  return (
    <form className="plant-form" ref={formRef} tabIndex={-1} noValidate onSubmit={submit}
      aria-labelledby={`${id}-title`} data-html2canvas-ignore="true">
      <div className="plant-form__title" id={`${id}-title`}>บันทึกการปลูก จุดที่ {spotNumber}</div>

      <div>
        <label className="label" htmlFor={`${id}-species`}>พันธุ์ไม้ที่ปลูก</label>
        <input type="text" autoComplete="off" maxLength={MAX_SPECIES_LENGTH} list={`${id}-suggestions`}
          {...field('species', { hint: 'species' })} onChange={e => change({ species: e.target.value })} />
        <datalist id={`${id}-suggestions`}>
          {suggestions.map(name => <option key={name} value={name} />)}
        </datalist>
        {problem('species')}
        <div className="helper" id={`${id}-species-hint`}>ถ้าปลูกหลายพันธุ์ ให้บันทึกทีละพันธุ์</div>
      </div>

      <div>
        <label className="label" htmlFor={`${id}-quantity`}>จำนวนต้น</label>
        <input type="text" inputMode="numeric" autoComplete="off"
          {...field('quantity')} onChange={e => change({ quantity: e.target.value })} />
        {problem('quantity')}
      </div>

      <div>
        <div className="plant-form__pair">
          <div>
            <label className="label" htmlFor={`${id}-plantingDate`}>วันที่ปลูก</label>
            <input type="date" min="1900-01-01" max={todayInThailand()}
              {...field('plantingDate', { hint: 'when', group: 'when' })}
              onChange={e => change({ plantingDate: e.target.value })} />
            {/* ช่องวันที่ของบางเครื่องขึ้นเดือนก่อนวัน ทวนเป็นภาษาไทยให้เห็นว่าเลือกถูกวัน */}
            {!errors?.plantingDate && values.plantingDate && (
              <div className="helper">{formatPlantingDate(values.plantingDate)}</div>
            )}
            {problem('plantingDate')}
          </div>
          <div>
            <label className="label" htmlFor={`${id}-treeAge`}>อายุต้นไม้ (ปี)</label>
            <input type="text" inputMode="decimal" autoComplete="off"
              {...field('treeAge', { hint: 'when', group: 'when' })}
              onChange={e => change({ treeAge: e.target.value })} />
            {problem('treeAge')}
          </div>
        </div>
        {problem('when')}
        <div className="helper" id={`${id}-when-hint`}>
          กรอกอย่างน้อยหนึ่งช่อง อายุต้นไม้ให้นับถึงวันนี้ ครึ่งปีกรอก 0.5
        </div>
      </div>

      <fieldset>
        <legend className="label">ตำแหน่งที่ปลูก</legend>
        <div className="plant-form__pair">
          <div>
            <label className="helper" htmlFor={`${id}-lat`}>ละติจูด</label>
            <input type="text" inputMode="decimal" autoComplete="off"
              {...field('lat', { hint: 'position' })} {...positionHandlers('lat')} />
            {problem('lat')}
          </div>
          <div>
            <label className="helper" htmlFor={`${id}-lng`}>ลองจิจูด</label>
            <input type="text" inputMode="decimal" autoComplete="off"
              {...field('lng', { hint: 'position' })} {...positionHandlers('lng')} />
            {problem('lng')}
          </div>
        </div>
        <div className="helper" id={`${id}-position-hint`}>
          ใส่พิกัดของจุดที่แนะนำไว้ให้แล้ว ถ้าปลูกจริงตรงอื่นในจังหวัดนี้ ให้แก้เป็นพิกัดที่ปลูก
          คัดลอกพิกัดจาก Google Maps มาวางในช่องละติจูดได้เลย
        </div>
      </fieldset>

      {problems.length > 0 ? (
        <div className="note note--crit" role="alert">
          <span className="note__label">ยังไม่ได้บันทึก แก้ตามนี้ก่อน</span>
          <ul className="plant-form__problems">{problems.map(text => <li key={text}>{text}</li>)}</ul>
        </div>
      ) : saveError && !saving && (
        <div className="note note--crit" role="alert">{saveError}</div>
      )}

      <div className="helper">
        ผู้ใช้ที่เข้าสู่ระบบทุกคนจะเห็นรายการนี้ โดยไม่เห็นชื่อคุณ บันทึกแล้วแก้ไขไม่ได้ ถ้ากรอกผิดให้ลบแล้วบันทึกใหม่
      </div>
      {/* กดปุ่มทั้งที่ยังอยู่ในช่องพิกัด: ถ้าช่องเสียโฟกัสก่อน ข้อความเตือนจะหาย ปุ่มเลื่อนขึ้นหนีเมาส์ การคลิกจึงไม่ติด */}
      <div className="plant-form__actions" onMouseDown={e => e.preventDefault()}>
        <button type="submit" className="btn btn--primary" disabled={saving}>{saving ? 'กำลังบันทึก…' : 'บันทึก'}</button>
        <button type="button" className="btn" onClick={onCancel} disabled={saving}>ยกเลิก</button>
      </div>
    </form>
  );
}
