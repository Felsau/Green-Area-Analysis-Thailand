import { act, fireEvent, render, screen, within } from '@testing-library/react';
import PlantingHistory from './PlantingHistory';

const RECORD = {
  id: 7, province: 'Nan', district: 'Pua', year: 2026, location: { lat: 18.1, lng: 100.5 }, species: 'พะยูง',
  quantity: 1250, planting_date: '2026-08-12', tree_age: null, created_at: '2026-08-31T18:30:00+00:00', mine: false,
};
let onLoad, onRemove;
beforeEach(() => { onLoad = vi.fn(); onRemove = vi.fn(async () => {}); });

const element = (props = {}) => (
  <PlantingHistory province="Nan" records={[RECORD]} total={props.records?.length ?? 1} loading={false} error={null}
    districtNames={{ Pua: 'ปัว' }} onLoad={onLoad} onRemove={onRemove} {...props} />
);
const show = (props) => render(element(props));
const deleteButton = () => screen.queryByRole('button', { name: 'ลบบันทึก พะยูง 1,250 ต้น' });

test('โหลดเมื่อขึ้นจอ และโหลดใหม่เมื่อเปลี่ยนจังหวัด', () => {
  const { rerender } = show();
  expect(onLoad.mock.calls).toEqual([['Nan']]);
  rerender(element({ province: 'Phuket' }));
  expect(onLoad.mock.calls).toEqual([['Nan'], ['Phuket']]);
});

test('แสดงรายการของคนอื่น: ข้อมูลครบเป็นไทย เปิดแผนที่ได้ แต่ลบไม่ได้', () => {
  show();
  const item = screen.getByRole('listitem');
  expect(item).toHaveTextContent('พะยูง 1,250 ต้น');
  expect(item).toHaveTextContent('ปลูกเมื่อ 12 สิงหาคม 2569');
  expect(item).toHaveTextContent('อำเภอปัว');
  expect(item).toHaveTextContent('บันทึกเมื่อ 1 กันยายน 2569');  // 01:30 เวลาไทยของวันถัดไป
  expect(within(item).getByRole('link')).toHaveAttribute('href', 'https://www.google.com/maps?q=18.1,100.5');
  expect(item).not.toHaveTextContent('ของฉัน');
  expect(deleteButton()).not.toBeInTheDocument();
  expect(screen.getByText(/โดยไม่เห็นชื่อผู้บันทึก.*ระบบไม่ได้ไปตรวจที่ปลูกจริง/)).toBeInTheDocument();
});

test('บันทึกด้วยอายุ เขตของกรุงเทพฯ และอำเภอที่ไม่รู้ชื่อไทย', () => {
  show({
    districtNames: { 'Bang Kapi': 'เขตบางกะปิ' },
    records: [{ ...RECORD, planting_date: null, tree_age: 0.5, district: 'Bang Kapi' },
      { ...RECORD, id: 8, planting_date: null, tree_age: 0, district: null }, { ...RECORD, id: 9 }],
  });
  const [bangkok, noDistrict, unknown] = screen.getAllByRole('listitem');
  expect(bangkok).toHaveTextContent('อายุ 0.5 ปี ณ วันที่บันทึก');
  expect(bangkok).not.toHaveTextContent('ปลูกเมื่อ');
  expect(bangkok).toHaveTextContent('เขตบางกะปิ');
  expect(bangkok).not.toHaveTextContent('อำเภอ');
  expect(noDistrict).toHaveTextContent('อายุ 0 ปี');
  expect(noDistrict).not.toHaveTextContent('อำเภอ');
  expect(unknown).toHaveTextContent('Pua');
});

test('รายการของฉัน: ต้องยืนยันก่อนลบ และเปลี่ยนใจได้', async () => {
  show({ records: [{ ...RECORD, mine: true }] });
  expect(screen.getByText('ของฉัน')).toBeInTheDocument();
  fireEvent.click(deleteButton());
  expect(screen.getByText('ลบรายการนี้หรือไม่ ลบแล้วกู้คืนไม่ได้')).toBeInTheDocument();
  expect(deleteButton()).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole('button', { name: 'ยกเลิก' }));
  expect(onRemove).not.toHaveBeenCalled();
  expect(deleteButton()).toHaveFocus();   // ไม่ต้องไล่แป้นพิมพ์จากบนสุดใหม่
  fireEvent.click(deleteButton());
  let finish;
  onRemove.mockImplementation(() => new Promise(resolve => { finish = resolve; }));
  fireEvent.click(screen.getByRole('button', { name: 'ยืนยันลบ' }));
  expect(onRemove).toHaveBeenCalledWith(7);
  expect(screen.getByRole('button', { name: 'กำลังลบ…' })).toBeDisabled();
  await act(async () => { finish(false); });
  expect(deleteButton()).toHaveFocus();  // ลบไม่ได้ แถวยังอยู่ กดใหม่ได้
});

test('ลบสำเร็จ → โฟกัสไปที่หัวข้อประวัติ เพราะแถวที่กดหายไปแล้ว', async () => {
  const { rerender } = show({ records: [{ ...RECORD, mine: true }] });
  onRemove.mockImplementation(async () => { rerender(element({ records: [], total: 0 })); return true; });
  fireEvent.click(deleteButton());
  await act(async () => { fireEvent.click(screen.getByRole('button', { name: 'ยืนยันลบ' })); });
  expect(screen.getByRole('region', { name: 'ประวัติการปลูก' })).toHaveFocus();
});

test('โหลดขึ้นจอครั้งแรก → ไม่ดึงโฟกัส', () => {
  show({ records: [{ ...RECORD, mine: true }] });
  expect(document.body).toHaveFocus();
});

test('ผู้ดูแลระบบลบของคนอื่นได้ และรู้ว่าเป็นของคนอื่น', () => {
  show({ isAdmin: true });
  fireEvent.click(deleteButton());
  expect(screen.getByText(/^รายการนี้เป็นของผู้ใช้คนอื่น/)).toBeInTheDocument();
});

test('ยังไม่มีรายการ → บอกวิธีเพิ่ม · ยังไม่รู้ → บอกว่ากำลังโหลด ไม่ใช่ว่าไม่มี', () => {
  const { rerender } = show({ records: [], total: 0 });
  expect(screen.getByText('ยังไม่มีบันทึกการปลูกในจังหวัดนี้')).toBeInTheDocument();
  expect(screen.getByText(/กด “บันทึกการปลูก” ใต้จุดที่ปลูก/)).toBeInTheDocument();
  rerender(element({ records: null, total: 0, loading: true }));
  expect(screen.queryByText(/ยังไม่มีบันทึกการปลูก/)).not.toBeInTheDocument();
  expect(screen.getByText('กำลังโหลดประวัติการปลูก…')).toBeInTheDocument();
});

test('โหลดไม่สำเร็จ → เห็นเหตุผลและลองใหม่ได้ ไม่ใช่รายการว่าง', () => {
  show({ records: null, total: 0, error: 'เชื่อมต่อระบบไม่ได้' });
  expect(screen.getByText('เชื่อมต่อระบบไม่ได้')).toBeInTheDocument();
  expect(screen.queryByText(/ยังไม่มีบันทึกการปลูก|กำลังโหลด/)).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole('button', { name: 'ลองอีกครั้ง' }));
  expect(onLoad).toHaveBeenCalledTimes(2);
});

test('มีมากกว่าที่ส่งมา → บอกว่าแสดงอะไรอยู่ และไม่บอกว่ายังไม่มีข้อมูล', () => {
  const { rerender } = show({ total: 350 });
  expect(screen.getByText('แสดงรายการล่าสุดกับรายการของคุณทั้งหมด รวม 1 จาก 350 รายการ')).toBeInTheDocument();
  rerender(element({ total: 1 }));
  expect(screen.queryByText(/แสดงรายการล่าสุด/)).not.toBeInTheDocument();
  // ลบที่เห็นอยู่จนหมดจอแล้ว แต่ในจังหวัดยังมีอีก
  rerender(element({ records: [], total: 3 }));
  expect(screen.queryByText(/ยังไม่มีบันทึกการปลูก/)).not.toBeInTheDocument();
});
