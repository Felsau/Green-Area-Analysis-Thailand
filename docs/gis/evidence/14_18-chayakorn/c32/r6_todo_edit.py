import sys
sys.path.insert(0, r'<gis-w7-work>\c32')
from edit_helper import edit
edit(r'<green-area-w5>\docs\gis\evidence\07_11-chayakorn\c31\c31-sources-todo.md', [
 ("- ลิงก์ Working Paper 188 มาจากใบงาน C31-2 ·", "- ลิงก์นี้ผู้ช่วยหาจากเว็บแล้วใส่ไว้ใน prompt ไม่ได้มาจากใบงาน ·")])
print('ok')
