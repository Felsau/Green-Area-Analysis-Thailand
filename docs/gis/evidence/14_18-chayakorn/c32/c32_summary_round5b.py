import sys
sys.path.insert(0, r'<gis-w7-work>\c32')
from edit_helper import edit
P = r'<gis-w7-work>\c32\c32-summary.md'
edit(P, [
 ("· ปุ่ม \"เปิดใช้ GeoTIFF (Local)\" และ \"ตรวจไฟล์จริงและเปิด Preview GeoTIFF\" คงชื่อเดิมเหมือนปุ่มของ LDD ·",
  "· ปุ่ม \"ตรวจไฟล์จริงและเปิด Preview GeoTIFF\" คงชื่อเดิมเหมือนปุ่มของ LDD (ปุ่ม \"เปิดใช้ GeoTIFF (Local)\" เปลี่ยนแล้วในรอบ 5) ·"),
 ("ชื่อคีย์สถิติ (`mean:` ฯลฯ) และ Local Sandbox ยังเป็นภาษาอังกฤษ",
  "ชื่อคีย์สถิติ (`mean:` ฯลฯ) และ \"Sandbox Gate\" ยังเป็นภาษาอังกฤษ (\"Local Sandbox\" เปลี่ยนแล้วในรอบ 5)"),
 ("· ปุ่ม \"ตรวจไฟล์จริงและเปิด Preview\" และ \"เปิดใช้ LDD (Local)\" คงชื่อเดิมเพราะไม่อยู่ในตาราง",
  "· ปุ่ม \"ตรวจไฟล์จริงและเปิด Preview\" คงชื่อเดิมเพราะไม่อยู่ในตาราง (\"เปิดใช้ LDD (Local)\" เปลี่ยนแล้วในรอบ 5)"),
])
print('ok')
