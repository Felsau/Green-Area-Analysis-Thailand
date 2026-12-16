"""C31-2: rubber is Forest in FAO FRA (SRC-01 p.4 note 7), not "planted forest"; A3/A4 rows are on printed page 144."""
import sys
sys.path.insert(0, r'<gis-w7-work>\c32')
from edit_helper import edit

C = r'<green-area-w5>\docs\gis\evidence\07_11-chayakorn\c31'

edit(C + r'\c31-method.md', [
    ("   | FAO FRA 2020 (SRC-01/02) | นับเป็นป่าปลูก (planted forest) | ไม่นับเป็นป่า (Other land with tree cover) | – |",
     "   | FAO FRA 2020 (SRC-01/02) | นับเป็นป่า (Forest) ตาม SRC-01 หน้า 4 ข้อ 7 · ถ้าเรียกว่าป่าปลูก (planted forest) เป็นการตีความ เพราะหัวข้อ Planted forest (SRC-02 หน้า 5) ไม่ได้เอ่ยถึงสวนยาง | ไม่นับเป็นป่า (Other land with tree cover) | – |"),
])

edit(C + r'\c31-summary.md', [
    ("และ FAO FRA 2020 (SRC-01/02 นับสวนยางเป็นป่าปลูก แต่ไม่นับปาล์มและไม้ผล)",
     "และ FAO FRA 2020 (FAO นับสวนยางเป็นป่า (Forest) ตาม SRC-01 หน้า 4 ข้อ 7 แต่ไม่นับปาล์มและไม้ผล ตาม SRC-01 ข้อ 10 และ SRC-02 หน้า 8 ข้อ 2)"),
])

edit(C + r'\c31_crop_split.py', [
    ("FAO FRA counts rubber as planted forest, so a sensitivity variant",
     "FAO FRA counts rubber-wood plantations as Forest (SRC-01 p.4 note 7), so a sensitivity variant"),
])
edit(C + r'\c31_sensitivity.py', [
    ("parcels, because FAO FRA counts rubber as planted forest. Mixed codes",
     "parcels, because FAO FRA counts rubber-wood plantations as Forest (SRC-01 p.4 note 7). Mixed codes"),
])
print('ok')
