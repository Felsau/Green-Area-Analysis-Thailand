import sys, io; sys.path.insert(0, '.')
from edit_helper import edit
D = '<green-area-c17>/green-area-frontend/src/components/'
edit(D + 'GeoTiffPreparedPreview.test.js', [
("expect(screen.getByText(/ยังไม่ Publish/)).toBeInTheDocument();", "expect(screen.getByText(/ใช้ทดสอบในเครื่องเท่านั้น/)).toBeInTheDocument();"),
("await screen.findByText(/ต้องตรวจ Validation ก่อน/);", "await screen.findByText(/ต้องตรวจสอบไฟล์ก่อน/);"),
])
p = D + 'GeoTiffPublicationActions.test.js'
raw = io.open(p, 'rb').read(); n = raw.count('/มี Certificate/'.encode()); assert n == 3, n
io.open(p, 'wb').write(raw.replace('/มี Certificate/'.encode(), '/มีใบรับรองผลเตรียมข้อมูล/'.encode()))
edit(D + 'GisDevTools.test.js', [
("queryByRole('option', { name: 'ข้อมูลจำลอง (Offline Synthetic)' })).toBeNull();", "queryByRole('option', { name: 'ข้อมูลจำลอง' })).toBeNull();"),
("toHaveTextContent('Offline Synthetic เท่านั้น');", "toHaveTextContent('ข้อมูลจำลองเท่านั้น');"),
])
p = D + 'GisManagement.test.js'
raw = io.open(p, 'rb').read(); n = raw.count('/Backend ยืนยันบันทึก'.encode()); assert n == 4, n
io.open(p, 'wb').write(raw.replace('/Backend ยืนยันบันทึก'.encode(), '/ระบบหลังบ้านยืนยันบันทึก'.encode()))
edit(p, [
("findByLabelText('Scientific Profile')", "findByLabelText('ชนิดค่าในไฟล์')"),
("findByText('Candidate / Offline Synthetic')", "findByText('ผลประมวลผลจากข้อมูลจำลอง')"),
])
print('tests ok')
