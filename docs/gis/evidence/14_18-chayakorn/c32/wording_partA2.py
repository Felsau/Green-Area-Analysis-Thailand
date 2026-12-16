import sys; sys.path.insert(0, '.')
from edit_helper import edit
D = '<green-area-c17>/green-area-frontend/src/components/'
P = 'ชนิดค่าในไฟล์'
edit(D + 'GisManagement.js', [
("'ค่าพิกเซลไม่อยู่ในช่วงของ Profile', GEOTIFF_UNITS_MISMATCH: 'หน่วยในไฟล์ไม่ตรงกับ Profile',", f"'ค่าพิกเซลไม่อยู่ในช่วงของ{P}', GEOTIFF_UNITS_MISMATCH: 'หน่วยในไฟล์ไม่ตรงกับ{P}',"),
("'Tag GIS_PROFILE ไม่ตรงกับ Profile ที่เลือก'", f"'Tag GIS_PROFILE ไม่ตรงกับ{P}ที่เลือก'"),
("'จำนวนหรือชื่อแบนด์ในไฟล์ไม่ตรงกับ Profile ที่เลือก'", f"'จำนวนหรือชื่อแบนด์ในไฟล์ไม่ตรงกับ{P}ที่เลือก'"),
("'ชนิดข้อมูลของแบนด์ไม่ตรงกับ Profile ที่เลือก'", f"'ชนิดข้อมูลของแบนด์ไม่ตรงกับ{P}ที่เลือก'"),
("'ต้องระบุ NoData เป็นค่าจำกัดที่อยู่นอกช่วงค่าจริงของ Profile'", f"'ต้องระบุค่าที่หมายถึงไม่มีข้อมูล (NoData) เป็นค่าจำกัดที่อยู่นอกช่วงค่าจริงของ{P}'"),
("'จำนวนพิกเซลหรือความกว้าง/สูงเกินขีดจำกัด Local'", "'จำนวนพิกเซลหรือความกว้าง/สูงเกินขีดจำกัดของการทดสอบในเครื่อง'"),
("'Metadata ของไฟล์เกินขีดจำกัด'", "'ข้อมูลกำกับของไฟล์เกินขีดจำกัด'"),
("<p>Profile: {m.profile || 'ยังอ่านไม่ได้'} · CRS: {m.crs || 'ยังอ่านไม่ได้'}</p>\n    <p>Bands: {(m.bands || []).join(', ')} · Resolution: {(m.resolution || []).join(' × ')} · Data Type: {m.dtype || '—'}</p>\n    <p>NoData: {Number.isFinite(m.nodata) ? m.nodata : 'ยังไม่ระบุ'} · Units: {m.units || '—'} · Output Units: {m.output_units || '—'}</p>",
 f"<p>{P}: {{m.profile || 'ยังอ่านไม่ได้'}} · ระบบพิกัด: {{m.crs || 'ยังอ่านไม่ได้'}}</p>\n    <p>แบนด์: {{(m.bands || []).join(', ')}} · ความละเอียด: {{(m.resolution || []).join(' × ')}} · ชนิดข้อมูล: {{m.dtype || '—'}}</p>\n    <p>ค่าที่หมายถึงไม่มีข้อมูล: {{Number.isFinite(m.nodata) ? m.nodata : 'ยังไม่ระบุ'}} · หน่วย: {{m.units || '—'}} · หน่วยผลลัพธ์: {{m.output_units || '—'}}</p>"),
("<p>File ID: {report.upload_id}</p>", "<p>รหัสไฟล์: {report.upload_id}</p>"),
])
print('ok')
