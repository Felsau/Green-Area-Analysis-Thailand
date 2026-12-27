import { useState } from 'react';
import { fireEvent, render, screen } from '@testing-library/react';
import PlantingRecordForm from './PlantingRecordForm';
import { emptyPlantingForm, todayInThailand } from '../../../utils/plantingRecord';

const SPOT = { lat: 18.1, lng: 100.5 };
let onSubmit, onCancel;
beforeEach(() => { onSubmit = vi.fn(); onCancel = vi.fn(); });
afterEach(() => { vi.useRealTimers(); });

function Harness(props) {
  const [values, setValues] = useState(emptyPlantingForm(SPOT));
  return <PlantingRecordForm spotNumber={1} values={values} onChange={setValues}
    onSubmit={onSubmit} onCancel={onCancel} {...props} />;
}
const LABELS = {
  species: 'พันธุ์ไม้ที่ปลูก', quantity: 'จำนวนต้น', date: 'วันที่ปลูก', age: 'อายุต้นไม้ (ปี)', lat: 'ละติจูด', lng: 'ลองจิจูด',
};
const box = (name) => screen.getByLabelText(LABELS[name]);
const type = (name, value) => fireEvent.change(box(name), { target: { value } });
const press = () => fireEvent.click(screen.getByRole('button', { name: 'บันทึก' }));
const fill = (values = {}) => {
  const all = { species: 'พะยูง', quantity: '50', date: '2026-08-12', ...values };
  Object.entries(all).forEach(([name, value]) => { if (value) type(name, value); });
};

test('กรอกครบ → ส่งตัวเลขจริง ไม่ใช่ข้อความ และใช้พิกัดของจุดที่เติมไว้', () => {
  render(<Harness />);
  expect(box('lat')).toHaveValue('18.1');
  expect(box('lng')).toHaveValue('100.5');
  fill({ species: '  พะยูง ' });
  expect(screen.getByText('12 สิงหาคม 2569')).toBeInTheDocument();
  press();
  expect(onSubmit).toHaveBeenCalledWith({
    species: 'พะยูง', quantity: 50, planting_date: '2026-08-12', tree_age: null, location: { lat: 18.1, lng: 100.5 },
  });
});

test('ใช้อายุแทนวันที่ได้ รับเลขไทยและจำนวนที่มีจุลภาค', () => {
  render(<Harness />);
  fill({ quantity: '๑,๒๐๐', date: '', age: '0.5' });
  press();
  expect(onSubmit).toHaveBeenCalledWith(expect.objectContaining({ quantity: 1200, planting_date: null, tree_age: 0.5 }));
});

test.each([
  ['ไม่มีพันธุ์ไม้', { species: '' }, 'species', 'กรอกพันธุ์ไม้ที่ปลูก'],
  ['พันธุ์ไม้มีแต่ช่องว่าง', { species: '   ' }, 'species', 'กรอกพันธุ์ไม้ที่ปลูก'],
  ['ไม่มีจำนวน', { quantity: '' }, 'quantity', 'กรอกจำนวนต้น'],
  ['ศูนย์ต้น', { quantity: '0' }, 'quantity', 'จำนวนต้นต้องเป็นเลขจำนวนเต็ม 1 ถึง 1,000,000'],
  ['ครึ่งต้น', { quantity: '2.5' }, 'quantity', 'จำนวนต้นต้องเป็นเลขจำนวนเต็ม 1 ถึง 1,000,000'],
  ['ไม่มีทั้งวันที่และอายุ', { date: '' }, 'date', 'กรอกวันที่ปลูกหรืออายุต้นไม้อย่างน้อยหนึ่งช่อง'],
  ['พิมพ์ปี พ.ศ.', { date: '2569-08-12' }, 'date', 'ปีของวันที่ปลูกต้องเป็น ค.ศ. เช่น 2026 ไม่ใช่ 2569'],
  ['ก่อนปี 1900', { date: '0202-08-12' }, 'date', 'วันที่ปลูกต้องไม่ก่อน พ.ศ. 2443 (ค.ศ. 1900)'],
  ['อายุเกิน', { age: '201' }, 'age', 'อายุต้นไม้ต้องเป็นตัวเลข 0 ถึง 200 เช่น 2 หรือ 0.5'],
  ['อายุใช้จุลภาคแทนจุด', { age: '1,5' }, 'age', 'อายุต้นไม้ต้องเป็นตัวเลข 0 ถึง 200 เช่น 2 หรือ 0.5'],
  ['ละติจูดลืมจุด', { lat: '181' }, 'lat', 'ละติจูดต้องเป็นตัวเลข 5 ถึง 21 เช่น 18.1234'],
  ['ลองจิจูดเป็นตัวหนังสือ', { lng: 'abc' }, 'lng', 'ลองจิจูดต้องเป็นตัวเลข 97 ถึง 106 เช่น 100.5678'],
])('%s → บอกที่ช่องนั้น ย้ายไปช่องนั้น และไม่ส่ง', (_name, values, bad, text) => {
  render(<Harness />);
  fill(values);
  expect(screen.queryByRole('alert')).not.toBeInTheDocument();
  press();
  expect(onSubmit).not.toHaveBeenCalled();
  expect(box(bad)).toHaveAttribute('aria-invalid', 'true');
  expect(box(bad)).toHaveAccessibleDescription(expect.stringContaining(text));
  expect(box(bad)).toHaveFocus();
  expect(screen.getByRole('alert')).toHaveTextContent(text);
});

test('ไม่กรอกอะไรเลย → สรุปครบทุกข้อ แก้แล้วข้อนั้นหายไป', () => {
  render(<Harness />);
  press();
  expect(screen.getAllByRole('listitem').map(li => li.textContent)).toEqual([
    'กรอกพันธุ์ไม้ที่ปลูก', 'กรอกจำนวนต้น', 'กรอกวันที่ปลูกหรืออายุต้นไม้อย่างน้อยหนึ่งช่อง']);
  type('species', 'สัก');
  expect(screen.getAllByRole('listitem')).toHaveLength(2);
  expect(box('species')).not.toHaveAttribute('aria-invalid');
});

test('วันนี้นับตามเวลาไทย: หลังเที่ยงคืนที่ไทยบันทึกวันนี้ได้ พรุ่งนี้ไม่ได้', () => {
  vi.useFakeTimers({ now: new Date('2026-08-11T18:00:00Z') });  // ไทย = 12 ส.ค. 01:00
  expect(todayInThailand()).toBe('2026-08-12');
  render(<Harness />);
  expect(box('date')).toHaveAttribute('max', '2026-08-12');
  fill({ date: '2026-08-13' });
  press();
  expect(screen.getByRole('alert')).toHaveTextContent('วันที่ปลูกต้องไม่เลยวันนี้');
  type('date', '2026-08-12');
  press();
  expect(onSubmit).toHaveBeenCalledOnce();
});

test('วันที่กรอกค้างไว้ไม่ครบ → ไม่ทิ้งไปเงียบ ๆ แม้จะมีอายุ', () => {
  render(<Harness />);
  fill({ date: '', age: '2' });
  Object.defineProperty(box('date'), 'validity', { value: { badInput: true } });
  press();
  expect(onSubmit).not.toHaveBeenCalled();
  expect(screen.getByRole('alert')).toHaveTextContent('วันที่ปลูกยังกรอกไม่ครบ');
});

const paste = (name, text) => fireEvent.paste(box(name), { clipboardData: { getData: () => text } });

test.each(['18.77512, 100.77321', '(18.77512, 100.77321)', '18.77512 100.77321'])(
  'วางพิกัดคู่จาก Google Maps ในช่องเดียว (%s) → ลงครบสองช่อง', (text) => {
    render(<Harness />);
    paste('lng', text);
    expect(box('lat')).toHaveValue('18.77512');
    expect(box('lng')).toHaveValue('100.77321');
  });

test('พิมพ์พิกัดคู่เอง → ไม่ตัดระหว่างพิมพ์ แยกให้เมื่อออกจากช่องหรือกดบันทึก', () => {
  render(<Harness />);
  // พิมพ์ถึงเลขตัวแรกของลองจิจูดก็เข้ารูปพิกัดคู่แล้ว ถ้าแยกตอนนี้ที่พิมพ์ต่อจะหายไป
  type('lat', '18.77512, 1');
  expect(box('lat')).toHaveValue('18.77512, 1');
  type('lat', '18.77512, 100.77321');
  fireEvent.blur(box('lat'));
  expect(box('lat')).toHaveValue('18.77512');
  expect(box('lng')).toHaveValue('100.77321');
  fill();
  type('lat', '18.5, 100.6');
  press();
  expect(onSubmit).toHaveBeenCalledWith(expect.objectContaining({ location: { lat: 18.5, lng: 100.6 } }));
  expect(box('lng')).toHaveValue('100.6');
});

test('กดบันทึกทั้งที่ยังอยู่ในช่องพิกัด → ช่องไม่เสียโฟกัสก่อน ปุ่มจึงไม่เลื่อนหนีการคลิก', () => {
  render(<Harness />);
  expect(fireEvent.mouseDown(screen.getByRole('button', { name: 'บันทึก' }))).toBe(false);
});

test('วางเลขตัวเดียว → เป็นไปตามปกติของช่อง', () => {
  render(<Harness />);
  expect(paste('lat', '18.5')).toBe(true);   // ไม่ได้ห้ามการวางของเบราว์เซอร์
  expect(box('lng')).toHaveValue('100.5');
});

test('กลับมาเจอฟอร์มที่กรอกค้าง → ไม่ดึงโฟกัสเอง', () => {
  const { unmount } = render(<Harness focusOnOpen={false} />);
  expect(document.body).toHaveFocus();
  unmount();
  render(<Harness />);
  expect(screen.getByRole('form')).toHaveFocus();
});

test('ระหว่างบันทึกกดซ้ำไม่ได้', () => {
  render(<Harness saving />);
  expect(screen.getByRole('button', { name: 'กำลังบันทึก…' })).toBeDisabled();
  expect(screen.getByRole('button', { name: 'ยกเลิก' })).toBeDisabled();
});

test('บันทึกไม่สำเร็จ → เห็นเหตุผลในฟอร์ม · บอกก่อนบันทึกว่าใครเห็นรายการนี้', () => {
  render(<Harness saveError="ตำแหน่งอยู่นอกจังหวัด" suggestions={['พะยูง', 'สัก']} />);
  expect(screen.getByRole('alert')).toHaveTextContent('ตำแหน่งอยู่นอกจังหวัด');
  expect(screen.getByText(/ผู้ใช้ที่เข้าสู่ระบบทุกคนจะเห็นรายการนี้/)).toBeInTheDocument();
  const list = document.getElementById(box('species').getAttribute('list'));
  expect([...list.options].map(o => o.value)).toEqual(['พะยูง', 'สัก']);
});
