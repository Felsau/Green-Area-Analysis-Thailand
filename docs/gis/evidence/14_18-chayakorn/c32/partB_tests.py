import sys; sys.path.insert(0, '.')
from edit_helper import edit
D = '<green-area-c17>/green-area-frontend/src/components/'
edit(D + 'GisManagement.test.js', [
("  expect(within(detail).getByRole('list', { name: 'ขั้นตอนจัดการชุดข้อมูล' })).toBeInTheDocument();",
 "  expect(within(screen.getByRole('tabpanel', { name: 'ชุดข้อมูล' })).getByRole('list', { name: 'ขั้นตอนจัดการชุดข้อมูล' })).toBeInTheDocument();"),
])
edit(D + 'GisWording.test.js', [
("""  const warning = screen.getByText(WARNING);
  expect(warning.closest('section')).toContainElement(screen.getByRole('button', { name: 'เปิดใช้ LDD (Local)' }));""",
"""  const warning = screen.getByText(WARNING);
  expect(warning.closest('section')).toContainElement(screen.getByRole('button', { name: 'เปิดใช้ LDD (Local)' }));
  expect(warning.closest('section')).toContainElement(screen.getByText('ขั้นที่ 4 · เปิดใช้ฉบับที่ตรวจผ่าน'));"""),
])
tests = r'''
const STEPS = ['เลือกจังหวัดและปีของข้อมูล', 'อัปโหลดไฟล์ เดี่ยวหรือเป็นส่วนของชุด', 'ดูรายงานผลตรวจ', 'เปิดใช้ฉบับที่ตรวจผ่าน'];
const before = (a, b) => expect(a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();

test('C32-3 the page shows the four numbered steps in order, and each step labels its part of the page', async () => {
  show();
  await screen.findByRole('button', { name: ds.title });
  const guide = within(screen.getByRole('tabpanel', { name: 'ชุดข้อมูล' })).getByRole('list', { name: 'ขั้นตอนจัดการชุดข้อมูล' });
  expect(within(guide).getAllByRole('listitem').map(li => li.textContent)).toEqual(STEPS.map((name, i) => `ขั้นที่ ${i + 1} ${name}`));

  await openDataset();
  const labels = STEPS.slice(0, 3).map((name, i) => screen.getByText(`ขั้นที่ ${i + 1} · ${name}`));
  labels.push(await screen.findByText(`ขั้นที่ 4 · ${STEPS[3]}`));
  before(guide, labels[0]);
  for (let i = 1; i < labels.length; i += 1) before(labels[i - 1], labels[i]);
  expect(within(screen.getByRole('region', { name: 'ชุดข้อมูลที่เลือก' })).getByRole('button', { name: 'อัปโหลด LDD ZIP' })).toBeInTheDocument();
  before(labels[1], screen.getByRole('button', { name: 'อัปโหลด LDD ZIP' }));
  before(screen.getByRole('button', { name: 'อัปโหลด LDD ZIP' }), labels[2]);
  expect(labels[3].closest('section')).toContainElement(screen.getByRole('button', { name: 'เปิดใช้ LDD (Local)' }));

  fireEvent.click(screen.getByRole('tab', { name: 'งานและรายงาน' }));
  expect(within(screen.getByRole('tabpanel', { name: 'งานและรายงาน' })).getByText(`ขั้นที่ 3 · ${STEPS[2]}`)).toBeInTheDocument();
  // GIS officer and NDVI/LST processing stay separate tabs after the dataset and report steps.
  expect(screen.getAllByRole('tab').map(t => t.textContent)).toEqual(['ชุดข้อมูล', 'งานและรายงาน', 'ประมวลผล NDVI/LST', 'เจ้าหน้าที่ GIS']);
});

test('C32-3 (d) the create-dataset form hides the month for the yearly LDD profile and keeps it for GeoTIFF', async () => {
  show();
  await screen.findByRole('button', { name: ds.title });
  fireEvent.click(screen.getByRole('button', { name: 'สร้างชุดข้อมูล' }));
  const form = await screen.findByRole('dialog');
  const profile = within(form).getByLabelText('ประเภทข้อมูล');
  expect(profile).toHaveValue('ldd_shapefile:landuse');
  expect(within(form).queryByLabelText(/เดือน/)).toBeNull();
  for (const value of ['geotiff:ndvi', 'geotiff:lst']) {
    fireEvent.change(profile, { target: { value } });
    expect(within(form).getByLabelText('เดือน GeoTIFF (0 = รายปี)')).toHaveValue(0);
  }
  fireEvent.change(within(form).getByLabelText('เดือน GeoTIFF (0 = รายปี)'), { target: { value: '3' } });
  fireEvent.change(within(form).getByLabelText('ชื่อชุดข้อมูล'), { target: { value: 'ชุด GeoTIFF' } });
  fireEvent.change(within(form).getByLabelText('จังหวัด'), { target: { value: ds.province } });
  fireEvent.click(within(form).getByText('ตรวจทานคำสั่ง'));
  fireEvent.click(await screen.findByRole('button', { name: 'ยืนยันดำเนินการ' }));
  await waitFor(() => expect(gisRequest).toHaveBeenCalledWith('/datasets', expect.objectContaining({ method: 'POST',
    body: expect.objectContaining({ kind: 'geotiff', purpose: 'lst', month: 3 }) })));

  fireEvent.click(screen.getByRole('button', { name: 'สร้างชุดข้อมูล' }));
  const again = await screen.findByRole('dialog');
  fireEvent.change(within(again).getByLabelText('ประเภทข้อมูล'), { target: { value: 'geotiff:ndvi' } });
  expect(within(again).getByLabelText('เดือน GeoTIFF (0 = รายปี)')).toBeInTheDocument();
  fireEvent.change(within(again).getByLabelText('ประเภทข้อมูล'), { target: { value: 'ldd_shapefile:landuse' } });
  expect(within(again).queryByLabelText(/เดือน/)).toBeNull();
  fireEvent.change(within(again).getByLabelText('ชื่อชุดข้อมูล'), { target: { value: 'ชุด LDD' } });
  fireEvent.change(within(again).getByLabelText('จังหวัด'), { target: { value: ds.province } });
  fireEvent.click(within(again).getByText('ตรวจทานคำสั่ง'));
  fireEvent.click(await screen.findByRole('button', { name: 'ยืนยันดำเนินการ' }));
  await waitFor(() => expect(gisRequest).toHaveBeenCalledWith('/datasets', expect.objectContaining({ method: 'POST',
    body: expect.objectContaining({ kind: 'ldd_shapefile', purpose: 'landuse', month: 0 }) })));
});
'''
p = D + 'GisWording.test.js'
import io
raw = io.open(p, 'rb').read().decode('utf-8')
nl = '\r\n' if '\r\n' in raw else '\n'
io.open(p, 'wb').write((raw.rstrip() + nl + tests.replace('\n', nl)).encode('utf-8'))
print('ok')
