"""Item 9, step 5: add the pull request and the CI result to c35-summary.md. Run once from the folder above c35."""
from pathlib import Path
p=Path('c35/c35-summary.md'); raw=p.read_bytes().decode('utf-8'); nl='\r\n' if '\r\n' in raw else '\n'; t=raw.replace('\r\n','\n')
def sub(a,b):
    global t
    assert t.count(a)==1,(t.count(a),a); t=t.replace(a,b)
sub('รอผล: จะเติมลิงก์ PR และภาพ CI หลัง CI รันเสร็จ\n','''- **Draft PR**: https://github.com/Felsau/Green-Area-Analysis-Thailand/pull/30 (base `main`, head `21_25-chayakorn-merge` ที่ `9837984`) · ยังเป็น Draft รอหัวหน้าตรวจ
- **CI ผ่านทั้งสองงาน**: https://github.com/Felsau/Green-Area-Analysis-Thailand/actions/runs/50828632256 (ภาพ `c35-9-ci.png`, รายละเอียด `logs/c35-9-ci.txt`)

| CI | ผล |
|---|---|
| Backend | ruff ผ่าน · pytest 2,431 ผ่าน ข้าม 10 · ชุด native runtime ที่ตรึงรุ่น 218 ผ่าน |
| Frontend | eslint ผ่าน · vitest 526 ผ่าน (68 ไฟล์) · build ผ่าน |

- **"1 error" ในภาพ**: มาจากขั้น `pip-audit` (และ `npm audit` ในงาน frontend) ที่พบช่องโหว่ของ dependency แล้วจบด้วย exit code 1 · CI ตั้ง `continue-on-error` ไว้จึงไม่ทำให้ล้ม · รายการตรงกับ CI ล่าสุดของ main ทุกตัว (pip 107 รายการ, npm 15 รายการ) งานนี้ไม่ได้เพิ่ม แต่ยังไม่มีใครแก้
- **Vercel**: push บรานช์แล้ว Vercel สร้าง Preview เองตามที่ repo ผูกไว้ ไม่ใช่ Production · บันทึก deployment ของ GitHub แสดงว่า commit บน main ขึ้น Production เอง การกด merge จึงน่าจะทำให้หน้าเว็บจริงเปลี่ยนทันที
- **tag `C35`**: ติดหลัง commit หลักฐานนี้ ที่ปลายบรานช์ merge (`9837984`) ถ้า main ยังเป็น `6fda73c`
''')
sub('| `c35-8-2-gis-on-upload-step1.png` | merge, GIS เปิด: ขั้นที่ 1 เลือกจังหวัดและปีของข้อมูล |','| `c35-8-2-gis-on-upload-step1.png` | merge, GIS เปิด: ขั้นที่ 1 เลือกจังหวัดและปีของข้อมูล |\n| `c35-9-ci.png` | ผล CI ของ Draft PR: ทั้งสองงานผ่าน |')
sub('ขั้น "Verify the pinned native runtime" (Docker) ของ CI\n','หน้าเว็บ Preview ที่ Vercel สร้างจากบรานช์ merge\n')
sub('การตั้งค่าบน Render และ Vercel รวมถึงว่า push เข้า main แล้ว deploy อัตโนมัติหรือไม่','การตั้งค่าบน Render และ Vercel รวมถึงว่า Render deploy อัตโนมัติเมื่อ main เปลี่ยนหรือไม่')
p.write_bytes(t.replace('\n',nl).encode('utf-8'))
