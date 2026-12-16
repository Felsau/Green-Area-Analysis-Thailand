import sys; sys.path.insert(0, '.')
from edit_helper import edit
D = '<green-area-c17>/green-area-frontend/src/components/'
T = D + 'GisManagement.test.js'
edit(T, [
("  [[], [], true, 'ผ่าน (Accepted)'],", "  [[], [], true, 'ผ่าน'],"),
("true, 'ผ่านพร้อมข้อสังเกต (Accepted with Warnings)'],", "true, 'ผ่านพร้อมข้อสังเกต'],"),
("[], false, 'ต้องตรวจสอบก่อนใช้ (Review Required)'],", "[], false, 'ต้องตรวจสอบก่อนใช้'],"),
("[], false, 'ไม่ผ่าน (Rejected)'],", "[], false, 'ไม่ผ่าน'],"),
("""  expect(await screen.findByText('จำแนกผล: ผ่านพร้อมข้อสังเกต (Accepted with Warnings)')).toBeInTheDocument();
  expect(screen.getByText(/รหัสผสมที่คั่นด้วย""", """  expect(await screen.findByText('จำแนกผล: ผ่านพร้อมข้อสังเกต')).toBeInTheDocument();
  expect(screen.getByText(/รหัสผสมที่คั่นด้วย"""),
("""  expect(await screen.findByText('จำแนกผล: ผ่านพร้อมข้อสังเกต (Accepted with Warnings)')).toBeInTheDocument();
  expect(screen.getByText(/ระบุ encoding""", """  expect(await screen.findByText('จำแนกผล: ผ่านพร้อมข้อสังเกต')).toBeInTheDocument();
  expect(screen.getByText(/ระบุ encoding"""),
("""  expect(await screen.findByText('รายงาน GeoTIFF — Local/Test')).toBeInTheDocument();
  expect(screen.getByText(/ผล Validation: ผ่าน/)).toHaveTextContent('ไม่เปลี่ยน Cache');""",
 """  expect(await screen.findByText('รายงาน GeoTIFF — ใช้ทดสอบในเครื่องเท่านั้น')).toBeInTheDocument();
  expect(screen.getByText(/ผลตรวจสอบ: ผ่าน/)).toHaveTextContent('ไม่เปลี่ยนข้อมูลที่ระบบใช้อยู่');"""),
("show(); await openDataset(); expect(screen.getByText(/Datasets: 1/)).toBeInTheDocument();", "show(); await openDataset(); expect(screen.getByText(/ชุดข้อมูล: 1 ·/)).toBeInTheDocument();"),
("expect(screen.getByText(/Datasets: —/)).toBeInTheDocument(); expect(screen.getByText(/Datasets: —/)).toBeInTheDocument();",
 "expect(screen.getByText(/ชุดข้อมูล: — ·/)).toBeInTheDocument(); expect(screen.getByText(/ชุดข้อมูล: — ·/)).toBeInTheDocument();"),
("expect(screen.getByText('Lease หมดอายุ')).toBeInTheDocument();", "expect(screen.getByText('ระบบขาดการติดต่อระหว่างตรวจ กรุณาลองใหม่')).toBeInTheDocument();"),
("fireEvent.change(await screen.findByLabelText('UUID ผู้ใช้ Local'),", "fireEvent.change(await screen.findByLabelText('UUID ผู้ใช้ในระบบ'),"),
("fireEvent.click(screen.getByText('ตัวเลือกเพิ่มเติมและข้อมูลทางเทคนิค')); fireEvent.click(screen.getByRole('button', { name: 'สร้าง Edition' }));",
 "fireEvent.click(within(screen.getByRole('region', { name: 'ชุดข้อมูลที่เลือก' })).getAllByText('รายละเอียดทางเทคนิค')[0]); fireEvent.click(screen.getByRole('button', { name: 'สร้าง Edition' }));"),
("  expect(screen.getByText('ข้อมูลทางเทคนิคของฉบับ')).toBeInTheDocument();",
 "  expect(within(detail.querySelector('article.gis-edition')).getByText('รายละเอียดทางเทคนิค')).toBeInTheDocument();"),
("expect(screen.queryByLabelText('ชื่อส่วน (set_part)')).not.toBeInTheDocument();", "expect(screen.queryByLabelText('ชื่อส่วนของชุด')).not.toBeInTheDocument();"),
("const setPartInput = await screen.findByLabelText('ชื่อส่วน (set_part)');", "const setPartInput = await screen.findByLabelText('ชื่อส่วนของชุด');"),
])
edit(D + 'LddPreparedPreview.test.js', [
("expect(screen.getByText(/Local Preview เท่านั้น/)).toBeInTheDocument();", "expect(screen.getByText(/ใช้ตรวจทานในเครื่องเท่านั้น/)).toBeInTheDocument();"),
])
edit(D + 'LddPublicationActions.test.js', [
("expect(screen.getByText('ยังไม่ได้เปิดใช้ฉบับนี้ · ไม่เปลี่ยน NDVI/LST')).toBeInTheDocument();",
 "expect(screen.getByText('ตรวจผ่านแล้วแต่ยังไม่ได้เปิดใช้')).toBeInTheDocument(); expect(screen.getByText(/ไม่เปลี่ยน NDVI\\/LST/)).toBeInTheDocument();"),
("expect(screen.getByText('กำลังเปิดใช้ฉบับนี้ · ไม่เปลี่ยน NDVI/LST')).toBeInTheDocument();",
 "expect(screen.getByText('ฉบับนี้ใช้งานอยู่')).toBeInTheDocument(); expect(screen.getByText(/ไม่เปลี่ยน NDVI\\/LST/)).toBeInTheDocument();"),
])
print('tests ok')
