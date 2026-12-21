"""Item 9, step 1: correct the points for the leader in c35-summary.md. Run once from the folder above c35."""
from pathlib import Path
p=Path('c35/c35-summary.md'); raw=p.read_bytes().decode('utf-8'); nl='\r\n' if '\r\n' in raw else '\n'; L=raw.replace('\r\n','\n').split('\n')
def line(prefix, new):
    hit=[i for i,x in enumerate(L) if x.startswith(prefix)]
    assert len(hit)==1,(prefix,hit); L[hit[0]]=new
line('# C35 (ร่าง)', '# C35: รวมงาน GIS เข้ากับ main ระดับ 1 (GIS ปิด)')
line('ทำข้อ 1–8 ของใบงาน', 'ทำข้อ 1–8 ของใบงานสัปดาห์ที่ 8 เมื่อ 21 ธ.ค. 2569 · ข้อ 9 (push, Draft PR, tag) อยู่หัวข้อ 9 · **ยังไม่ merge เข้า main** · GIS ยังปิดบนเว็บจริง')
line('| `routers/ndvi/endpoints.py` | จังหวัด', '| `routers/ndvi/endpoints.py` | ค่า `validation` ที่เก็บลง `ndvi_annual` ไม่เป็นค่าว่างอีกต่อไป และ API ตอบ `available: false` แทน `null` **เป็นการแก้บั๊ก ไม่ใช่ของ GIS และไม่ได้ปิดตามสวิตช์** รายละเอียดในเรื่องที่รอหัวหน้าตัดสิน ข้อ 4 |')
line('**รหัส `GIS_DISABLED`**', '**รหัส `GIS_DISABLED`**: ไม่มี route ใดใต้ `/gis` ตอบรหัสนี้ตอน GIS ปิด ทั้ง 59 route ตอบ `GIS_NOT_READY` · เป็นแบบนี้ตั้งแต่ `a33612f` ไม่ได้เกิดจาก merge · สาเหตุและทางเลือกอยู่ในเรื่องที่รอหัวหน้าตัดสิน ข้อ 5 · ไม่ได้แก้โค้ด')
line('**backend จริงใช้ไม่ได้ตอนตรวจ**', '**backend จริงตอนเปิดเทียบ (ราว 21:35 น.)**: คำขอไป Render ได้ HTTP 429 จากหน้า "Just a moment..." ของ Cloudflare เบราว์เซอร์จึงขึ้นเป็นข้อผิดพลาด CORS · อ่าน log ที่มีอยู่แล้วของ workflow "Keep backend warm" บน GitHub พบ 429 เหมือนกันใน 3 รอบล่าสุดก่อนหน้านั้น · ไม่ได้ตรวจต่อ เพราะเป็นเว็บจริงและอยู่นอกงานนี้ · ไม่รู้สาเหตุ · บรานช์ merge ยังไม่ได้ push ในเวลานั้น')
line('4. การแก้ `routers/ndvi/endpoints.py`', '''4. **`routers/ndvi/endpoints.py` เปลี่ยนการทำงานของเว็บจริงแม้ GIS ปิด** · มาจาก `180862f` (Chayakorn05, 6 พ.ย. 2569) ที่อยู่ใน gis-unlock แล้ว แต่ยังไม่อยู่ใน main · มีผลกับ NDVI รายปีระดับจังหวัดเท่านั้น

   | กรณี | main ตอนนี้ | หลังรวม |
   |---|---|---|
   | แถวใหม่ ไม่มีค่าอ้างอิง WorldCover | เก็บ `validation` = ค่าว่าง | เก็บ `{available: false, …}` |
   | แถวใหม่ มีค่าอ้างอิงแต่ขาดผลรวมพื้นที่สำหรับแยกตามคลาส | เก็บค่าว่าง | เก็บผลเทียบ `available: true` โดยไม่มีรายละเอียดแยกคลาส |
   | แถวใหม่ ข้อมูลครบ | เก็บผลเทียบเต็ม | เหมือนเดิม |
   | แถวเดิมที่ `validation` เป็นค่าว่าง | ถือว่าเก่า: ลบแล้วคำนวณ GEE ใหม่ **ทุกครั้งที่เปิด** ถ้ายังไม่มีค่าอ้างอิง | ยังถือว่าเก่า: ลบแล้วคำนวณใหม่ **ครั้งแรกที่เปิด** จากนั้นอ่านจาก cache |

   - ผลอีกด้าน: แถวที่เก็บ `available: false` ไว้แล้วจะไม่ถูกคำนวณใหม่เอง แม้เติมค่าอ้างอิง WorldCover ภายหลัง (`backfill_worldcover_reference.py` ไม่ล้าง `ndvi_annual`) หรือค่าว่างนั้นเกิดจากอ่านค่าอ้างอิงพลาดชั่วคราว ต้องล้าง cache แถวนั้นเองจึงจะได้ผลเทียบ
   - ไม่ได้ดูฐานข้อมูลจริง จึงไม่รู้ว่ามีแถวแบบนี้กี่แถว หรือจังหวัดใดยังไม่มีค่าอ้างอิง
   - **ให้หัวหน้าตัดสิน**: รวมไปพร้อมงานนี้ หรือแยกออกเป็นอีกงาน''')
line('5. ใบงานคาดว่า GIS ปิด', '''5. **GIS ปิดตอบ `GIS_NOT_READY` ไม่ใช่ `GIS_DISABLED` ตามใบงาน**
   - endpoint ประกาศ `Actor` (`require_gis_user` ใน `gis_runtime.py:227`) ก่อน `Service` (`get_gis_service` ใน `routers/gis.py:40-44`) จึงตรวจผู้ใช้ก่อน และคืน `GIS_NOT_READY` ก่อนถึงจุดที่คืน `GIS_DISABLED`
   - มีสาเหตุอีกชั้น: `get_gis_service` คืน `GIS_DISABLED` เฉพาะเมื่อไม่มี service แต่ `mount_gis` สร้าง service ทุกครั้งแม้ GIS ปิด **สลับลำดับอย่างเดียวจึงยังได้ `GIS_NOT_READY`** (ลองกับ route จำลองแล้ว)
   - ตรวจทั้ง 59 route ใต้ `/gis`: ทุก route มี `Actor` ไม่มี route ใดตอบ `GIS_DISABLED` · หลักฐาน `logs/c35-gis-dependency-order.txt`
   - เป็นแบบนี้ตั้งแต่ `a33612f` ไม่ได้เกิดจาก merge
   - **ให้หัวหน้าตัดสิน**: คงไว้ หรือแก้ในงานถัดไป โดยสลับลำดับ และให้ `get_gis_service` ตอบ `GIS_DISABLED` เมื่อไม่ได้ตั้งค่า GIS''')
line('7. **ควรดูก่อน merge**', '7. ราว 21:35 น. ตอนเปิดเว็บจริงเพื่อเทียบภาพ backend บน Render ตอบ 429 · เห็นตอนเปิดเทียบเท่านั้น ไม่ได้ตรวจต่อ เพราะเป็นเว็บจริงและอยู่นอกงานนี้ (หัวข้อ 6)')
line('- ผลเทสต์ทั้งหมดเป็น local', '- ผลเทสต์ในหัวข้อ 4–5 เป็น local · ผล CI อยู่หัวข้อ 9')
line('- log ใน `logs/` ยังมีพาธ', '- ไฟล์ในโฟลเดอร์นี้แทนพาธในเครื่องด้วย placeholder เช่น `<gis-w8-work>` และแทนอีเมลสมมติในชื่อเทสต์ด้วย `<test-email>`')
i=[k for k,x in enumerate(L) if x=='## เรื่องที่รอหัวหน้าตัดสิน']; assert len(i)==1
L[i[0]:i[0]]=['## 9. ข้อ 9: Draft PR, CI และ tag','','รอผล: จะเติมลิงก์ PR และภาพ CI หลัง CI รันเสร็จ','']
p.write_bytes('\n'.join(L).replace('\n',nl).encode('utf-8'))
