# C34 แผนเปลี่ยนการให้สิทธิ์เจ้าหน้าที่ GIS (16 ธ.ค. 2569 · ผู้ใช้ตรวจแล้ว ติด tag C34)

ความยาว: แผนยาวราว 2 หน้าครึ่ง เกินกรอบ 1–2 หน้า เพราะใบงานให้ระบุทุกจุดในหัวข้อ 1 พร้อมไฟล์และบรรทัด

อ่านจาก `origin/gis-unlock` = 44b7f82 (เขียนย่อว่า **U**) และ `origin/main` = e158fce (เขียนย่อว่า **M**) ด้วย `git grep` และ `git show` เท่านั้น ไม่ได้ checkout และไม่ได้แก้โค้ด
ทั้งสอง ref ตรงกับ `git ls-remote` วันที่ 16 ธ.ค. 2569 · merge-base คือ a2d9dbb · U นำ M อยู่ 97 commit · M นำ U อยู่ 3 commit (2f96884, 8499e98, e158fce ซึ่งแก้แค่แผนที่และข้อความ)
ป้าย: **[โค้ด]** อ่านจากโค้ดจริง · **[สันนิษฐาน]** ยังไม่ได้พิสูจน์ · **[ค่าเริ่มต้น]** โค้ดตอบไม่ได้ จึงเลือกเองพร้อมเหตุผล

## 1. สภาพตอนนี้ [โค้ด]

**1A. จุดที่อ่านหรือเขียน `gis.officers` บน U (26 จุด)**

| # | ไฟล์:บรรทัด | ทำอะไร |
|---|---|---|
| 1 | migrations/027_gis_foundation.sql:99-102 | สร้างตาราง: `user_id` PK อ้าง profiles (ON DELETE CASCADE), `granted_by`, `created_at` |
| 2 | 027:185-195 | `gis.authorize`: ผ่านถ้า `profiles.role='admin'` หรือมีแถวใน officers; ถ้า `p_admin` ต้องเป็น admin เท่านั้น; ไม่ผ่านจะได้ `GIS_FORBIDDEN` (42501) · ฟังก์ชันอื่นเรียก `gis.authorize(` **71 ครั้งใน 18 ไฟล์ (027-052, ไม่นับบรรทัดนิยาม)** จึงพึ่งตารางนี้ทั้งหมดผ่านฟังก์ชันนี้ |
| 3 | 027:239-250 | RLS: ENABLE+FORCE, policy `owner_access` ให้ `gis_owner` เท่านั้น และ REVOKE ทุกตารางจาก anon/authenticated/service_role/gis_worker (นี่คือ RLS ทั้งหมดที่มีกับตารางนี้) |
| 4 | 029_gis_transactions.sql:149,151,168-169,175,187 | `gis.command`: `grant_officer` และ `revoke_officer` อยู่ในรายการคำสั่งที่ต้องเป็น admin ต้องมีเหตุผล และใช้ idempotency |
| 5 | 029:269-276 | INSERT (grant) / DELETE (revoke) ใน officers ภายใต้ advisory lock `gis-auth:` |
| 6 | 029:336-341 | `gis.read('me')` รุ่นแรก คืนค่า `officer` = มีแถวใน officers หรือไม่ |
| 7 | 029:343,351-353 | `gis.read('officers')` ให้ admin เท่านั้น |
| 8 | 030_gis_api_reads.sql:77-85 | `gis.read('me')` รุ่นที่ใช้อยู่: caps ของ officer และ admin = `read_catalog, create_dataset, edit_draft, clone_edition, enqueue_validation, eligible_retry`; admin ได้เพิ่ม `grant_officer, revoke_officer, sandbox_*` |
| 9 | 030:87,95 / 193-194 / 215 | อ่าน officers แบบแบ่งหน้า (admin) และ index `gis_officers_page` |
| 10 | 030:38 · 031:274 · 034:482 | `api_read_row('officers')` ส่งแค่ `id,user_id,created_at` ออกไป (ไม่มีอีเมล ไม่มีผู้ให้สิทธิ์) · 048:210 และ 049:99 ห่อฟังก์ชันนี้ต่อ |
| 11 | 034_ldd_upload.sql:271-316 | `gis.phase1_command`: รายการคำสั่งชุดเดิม และ lock actor กับ subject ตามลำดับ |
| 12 | 034:398-405 | INSERT/DELETE officers (โค้ดชุดเดิมที่ย้ายมา) · 034:672, 035:544, 036:542 แทน `gis.command` ด้วยตัวห่อ และ grep ไม่พบ "officers" ในตัวห่อ |
| 13 | routers/gis.py:57 | `Actor = Depends(require_gis_user)` (gis_runtime.py:227-237) ตรวจแค่ token ส่วนสิทธิ์ไปตรวจใน SQL |
| 14 | routers/gis.py:70 | `GET /gis/me` คืนค่า admin, officer และ capabilities |
| 15 | routers/gis.py:190-192 | `GET /gis/officers` |
| 16 | routers/gis.py:195-197 | `POST /gis/officers` เรียกคำสั่ง `grant_officer` |
| 17 | routers/gis.py:200-202 | `POST /gis/officers/{user_id}/revocation` เรียกคำสั่ง `revoke_officer` |
| 18 | gis_schemas.py:155-161 | `OfficerGrant(user_id, reason)`, `OfficerRevoke(reason)` |
| 19 | gis_service.py:68-69 | แปลง `GIS_FORBIDDEN`/42501 เป็น **403** `{code:"GIS_FORBIDDEN", message:"ไม่มีสิทธิ์ดำเนินการนี้"}` |
| 20 | routers/ldd_prepare.py:34 · geotiff_prepare.py:22 | ตรวจ `enqueue_validation` จาก `read(actor,'me')` |
| 21 | frontend hooks/useGisAccess.js:13,25 | เรียก `/me` แล้วตั้ง `allowed = capabilities.includes('read_catalog')` |
| 22 | App.js:45 | `useGisAccess(auth.user?.id)` ใช้ซ่อนหรือแสดงเมนู GIS |
| 23 | components/GisManagement.js:641 | แท็บ "เจ้าหน้าที่ GIS" แสดงเมื่อมี `grant_officer` |
| 24 | GisManagement.js:542-550 | `Officers`: แสดงรายการ UUID, ปุ่ม "เพิ่มเจ้าหน้าที่" และ "ถอนสิทธิ์" พร้อมข้อความ "ใช้ UUID ของบัญชี Local…" |
| 25 | GisManagement.js:689 | panel ของแท็บ officers |
| 26 | utils/gisClient.js:47 | regex รายการ path ที่อนุญาต ซึ่งมี `officers` |

ที่ไม่นับในตาราง: สคริปต์ dev ที่ INSERT ลง officers ตรง ๆ เพื่อเตรียมข้อมูลทดสอบ (`dev/gis_local/*`, `dev/gis_worker/remediation_e2e.py:41`, `dev/gis_local/publication_checks.py:51`) 16 ไฟล์ และสคริปต์ที่เตรียมผ่าน `POST /gis/officers` อีก 4 ไฟล์ (`dev/gis_ui/phase2/3/4_checks.py`, `phase5_demo.py`) รวมถึงเอกสาร (`docs/gis/phase1-contracts.md:115`, `t1/t2/t4-handoff.md`, `t2-sql-contract.md:36`)

**1B. จุดที่ใช้ `profiles.role` บน M (12 จุด)**
ไฟล์ทุกไฟล์ในตารางนี้มี blob id เดียวกันบน U, M และ merge-base จึงมีอยู่บน U ด้วย

| # | ไฟล์:บรรทัด | ทำอะไร |
|---|---|---|
| 1 | migrations/010_create_profiles.sql:18 | `role TEXT NOT NULL DEFAULT 'user' CHECK (role IN ('user','admin'))` |
| 2 | 010:31-39 · 011:20-26 | trigger `handle_new_user` ไม่ตั้ง role จึง **ทุกคนที่สมัครเองได้ `user`** |
| 3 | 010:24-26 | RLS `profiles_select_own` อ่านได้เฉพาะแถวตัวเอง; การเขียนผ่าน backend (service-role) เท่านั้น (010:12-13) |
| 4 | dependencies.py:200-218 | `current_admin`: ผ่านด้วย X-Admin-Token หรือ `role=='admin'` ถ้าไม่ผ่านได้ **401 "Unauthorized"** · 221-224 `require_admin` |
| 5 | routers/account.py:27,41 | `GET /account` ส่ง role กลับไปให้หน้าเว็บ |
| 6 | routers/admin.py:28-29 | `ROLES=("user","admin")`, `ROLE_LABELS={"user":"เจ้าหน้าที่ GIS","admin":"ผู้ดูแลระบบ"}` |
| 7 | admin.py:70-83 | `GET /admin/users` อ่าน profiles และอีเมลจาก auth (สูงสุด 500 แถว) |
| 8 | admin.py:86-131 | `PATCH /admin/users/{user_id}/role` ตอบ 400 ถ้า role ไม่รู้จัก · 404 ถ้าไม่พบผู้ใช้ · **105-107 ห้าม admin ลดสิทธิ์ตัวเอง** · 110-116 ห้ามลด admin คนสุดท้าย · แล้ว update และ log |
| 9 | frontend components/AdminModal.js:5-8,41-44,111-121 | dropdown `user`="เจ้าหน้าที่ GIS" / `admin`="ผู้ดูแลระบบ" |
| 10 | hooks/useAdmin.js:35-40 | `PATCH …/role` |
| 11 | AccountModal.js:55,120 · AppHeader.js:46 · UserMenu.js:27 | `role==='admin'` แสดงป้าย ADMIN หรือ USER |
| 12 | hooks/useAuth.js:38-39 | อ่าน profile (รวม role) ผ่าน backend |

ข้อสังเกต [โค้ด]: ตอนนี้ระบบใช้คำว่า "เจ้าหน้าที่ GIS" กับสองเรื่องที่ไม่ตรงกัน
- หน้า admin เรียก role `user` ซึ่งทุกคนที่สมัครเองได้ว่า "เจ้าหน้าที่ GIS"
- สิทธิ์ GIS จริงมาจากการมีแถวใน `gis.officers`

**ยอดรวมหัวข้อ 1: 38 จุด** (gis.officers 26 + profiles.role 12) ไม่นับสคริปต์ dev, เอกสาร และเทสต์

## 2. ทางเลือก

| | A. ใช้ role `user` เดิมเป็นเจ้าหน้าที่ แล้วเลิกใช้ officers | **B. เพิ่ม role `gis_officer` แล้วเลิกใช้ officers (แนะนำ)** | C. เก็บ officers ไว้ ย้ายปุ่มไปหน้า admin |
|---|---|---|---|
| คนที่สมัครเองได้สิทธิ์อัปโหลดไหม | **ได้ทันที** เพราะค่าเริ่มต้นคือ `user` [โค้ด 010:18] | ไม่ได้ จนกว่า admin จะเปลี่ยน role | ไม่ได้ |
| แหล่งความจริงของสิทธิ์ | 1 แหล่ง | 1 แหล่ง | 2 แหล่ง (ยังสับสนเหมือนเดิม) |
| ขนาดงาน | เล็ก | กลาง | กลาง แต่ต้องรวมสองตารางในหน้าเดียว |

**แนะนำ B**
- ทาง A ทำให้ใครก็ได้ที่สมัครเองเข้าอัปโหลด LDD/GeoTIFF และสั่งประมวลผลได้ ซึ่งขัดกับเหตุผลที่สร้าง officers ขึ้นมา
- ทาง C ยังมีสองที่ที่ต้องดูแล
- ทาง B ใช้ dropdown และตัวกันลดสิทธิ์ตัวเองที่มีอยู่แล้ว (admin.py:105-116) และ `gis.authorize` อ่าน `profiles.role` ได้อยู่แล้ว (027:69 `GRANT SELECT(id,role)` ให้ gis_owner)
- เปลี่ยนป้ายของ `user` เป็น "ผู้ใช้ทั่วไป" [ค่าเริ่มต้น]

## 3. ตารางและ migration

**เลข migration [โค้ด + ค่าเริ่มต้น]**
- migration สุดท้ายบน U คือ 054, บน M คือ 026
- 055-057 ของเรา (boundary v2/v3 และ outside set) **อยู่บน `07_11-chayakorn-c25` ยังไม่เข้า gis-unlock** ถ้าใช้ 055 จะชนกัน
- [ค่าเริ่มต้น] ใช้ **058_gis_officer_role.sql** และให้หัวหน้ายืนยันเลขก่อน merge ถ้า 055-057 ไม่เข้า gis-unlock ก็ต้องเปลี่ยนเลข
- ไม่แก้ไฟล์ migration เดิมใด ๆ (รวม 053 และ 054)

**058 ต้องทำ**
1. เปลี่ยน CHECK ของ `profiles.role` เป็น `('user','gis_officer','admin')`
2. ย้ายข้อมูล: `UPDATE profiles SET role='gis_officer' WHERE role='user' AND id IN (SELECT user_id FROM gis.officers)` · แถวที่เป็น admin อยู่แล้วไม่เปลี่ยน (admin ได้ทุกสิทธิ์อยู่แล้ว)
3. `CREATE OR REPLACE gis.authorize` ให้ผ่านเมื่อ `role IN ('gis_officer','admin')` และ `p_admin` ยังต้องเป็น admin · ใช้ lock เดิม
4. ห่อ `gis.read('me')` ให้ `officer` = role เป็น gis_officer หรือ admin และเอา `grant_officer`/`revoke_officer` ออกจาก caps
5. ให้คำสั่ง `grant_officer`/`revoke_officer` และ `read('officers')` ตอบ `GIS_UNKNOWN_OPERATION`/`GIS_UNKNOWN_READ`
6. [ค่าเริ่มต้น] **ไม่ลบ `gis.officers` ใน 058** เปลี่ยนเป็นอ่านอย่างเดียว (REVOKE INSERT/DELETE จาก gis_owner) เพื่อใช้ย้อนกลับ แล้วลบใน migration ถัดไปหลังใช้งานจริงหนึ่งรอบ
7. บันทึกการย้ายลง `gis.audit` ทีละคน (operation `officer.migrated_to_role`)

**ย้อนกลับ (058_down)**
- INSERT กลับเข้า officers จาก `role='gis_officer'`
- SET role='user'
- คืน CHECK เดิม
- คืน authorize/read จากนิยามเดิมใน 030/034

ข้อจำกัด: คนที่ admin เปลี่ยน role หลังจาก 058 ถูกนำไปใช้แล้วจะถูกย้อนตามสถานะล่าสุด [สันนิษฐาน: ยังไม่ได้ทดลองบน T0]

## 4. endpoint

| endpoint | ทำอะไร |
|---|---|
| `GET/POST /gis/officers`, `POST /gis/officers/{id}/revocation` | **ลบ** (gis.py:190-202, schema 155-161, ลบ `officers` ออกจาก regex ใน gisClient.js:47) หลังลบจะตอบ 404 [ค่าเริ่มต้น: ไม่ทำ 410 เพราะยังไม่มีผู้ใช้จริงนอก Local] |
| `PATCH /admin/users/{id}/role` | **แก้** `ROLES`/`ROLE_LABELS` ให้มี `gis_officer` · ตัวกันข้อ 105 และ 110 ใช้ได้เหมือนเดิม · เพิ่ม audit ให้ตรงกับ gis.audit (ปัจจุบันมีแค่ logger.warning ที่ admin.py:125) |
| `GET /admin/users` | คงไว้ |
| `GET /gis/me` | คงรูปเดิม แต่ caps มาจาก role |

**ไม่มีสิทธิ์:** endpoint GIS ตอบ 403 `GIS_FORBIDDEN` "ไม่มีสิทธิ์ดำเนินการนี้" เหมือนเดิม (gis_service.py:68-69)
- ข้อเท็จจริง [โค้ด]: endpoint admin ตอบ **401** "Unauthorized" ทั้งกับคนที่ไม่ได้ล็อกอินและคนที่ล็อกอินแต่ไม่ใช่ admin (dependencies.py:218)
- [ค่าเริ่มต้น] คงไว้ในงานนี้ เพราะผูกกับเทสต์ `test_authenticated_non_admin_raises_401` · เสนอแยกเป็นงานต่อไปให้เปลี่ยนเป็น 403

## 5. หน้าจอ

- **หน้าจัดการข้อมูล GIS:** ลบแท็บและ component "เจ้าหน้าที่ GIS" (GisManagement.js:542-550, 641, 689) และข้อความ "ใช้ UUID ของบัญชี Local…"
- **หน้า admin (AdminModal):** dropdown มี 3 ค่า
  - "ผู้ใช้ทั่วไป — ดูแผนที่ได้อย่างเดียว"
  - "เจ้าหน้าที่ GIS — อัปโหลดและประมวลผลข้อมูล GIS ได้"
  - "ผู้ดูแลระบบ"
- ป้ายใน UserMenu/AccountModal เพิ่มค่า GIS
- ก่อนเปลี่ยน role ให้ขึ้นข้อความยืนยัน "เปลี่ยน <ชื่อ> เป็น <บทบาท>? ผลจะมีทันทีเมื่อเขาโหลดหน้าใหม่" [ค่าเริ่มต้น]
- เมื่อถูกลดสิทธิ์ เมนู GIS จะหายในการเรียก `/me` ครั้งถัดไป (useGisAccess จะรีเฟรชเมื่อสถานะ auth เปลี่ยน) [สันนิษฐาน: ไม่มีการ push แบบ realtime จึงอาจเห็นเมนูค้างจนโหลดหน้าใหม่ แต่ backend จะตอบ 403 ทันที]

## 6. เทสต์

**แก้หรือลบ (ชื่อจริงจากโค้ด)**
- frontend GisManagement.test.js
  - **ลบ** `officer grant/revoke are admin-only, reasoned and confirmed` (:371)
  - **แก้** `section tabs support keyboard navigation and never expose admin controls to officers` (:459) และ fixture `admin` (:11 ที่มี grant_officer/revoke_officer)
- AdminModal.test.js:22 ป้าย `user` เปลี่ยนจาก 'เจ้าหน้าที่ GIS'
- backend
  - test_admin_users.py `test_adds_thai_role_label` (:88) ต้องแก้ป้าย
  - `test_rejects_unknown_role` (:105) ตรวจว่า `gis_officer` ผ่านแล้ว
  - test_gis_runtime_unit.py:210 (POST /gis/officers) ต้องแก้
- dev/gis_local/t2_integration.py: **ลบหรือแทน** 12 เคส
  - `metadata_admin_cannot_self_grant`, `legacy_header_cannot_upgrade_user`, `admin_grants_officer`, `officer_cannot_grant`, `officer_cannot_list_admin_grants`, `officer_cannot_revoke`
  - `admin_grant_second_officer_for_page`, `officer_cursor_first_page`, `officer_next_page_no_duplicate`, `officer_dto_no_email_or_grantor`, `admin_revoke_temporary_user_grant`, `admin_revokes_officer`
- t1_cases.py: `officer_user_directory_forbidden`, `admin_officer_list_allowed`
- browser smoke: `admin_officers_visible`, `admin_grant_real_api` (browser_smoke.cjs, phase2_browser.cjs) และ final_readiness.py:142-176
- ส่วนเตรียมข้อมูล 20 สคริปต์ (16 INSERT ตรง + 4 ผ่าน API): เปลี่ยนจาก `INSERT INTO gis.officers` เป็น `UPDATE profiles SET role='gis_officer'`

**เคสใหม่ (อย่างน้อย)**
1. `role_change_grants_and_removes_gis_rights`
   - ผู้ใช้ `user` เรียก `/gis/me` ได้ caps ว่าง และ `POST /gis/datasets` ได้ 403
   - admin PATCH เป็น `gis_officer` แล้ว `/gis/me` มี `enqueue_validation` และสร้าง dataset ได้
   - PATCH กลับเป็น `user` แล้วได้ 403 อีกครั้ง
2. `admin_cannot_remove_own_rights`
   - admin PATCH ตัวเองเป็น `gis_officer` หรือ `user` ได้ 400 "ลดสิทธิ์ของตัวเองไม่ได้…"
   - role ในฐานไม่เปลี่ยน และ `/gis/me` ยังเป็น admin
   - (มี `test_admin_cannot_demote_self` อยู่แล้วที่ :123 แต่ทดสอบแค่ `user` และไม่ได้ตรวจฝั่ง GIS)
3. `migration_058_moves_existing_officers`
   - คนที่มีแถวใน officers ได้ `gis_officer`
   - admin ไม่เปลี่ยน
   - คนที่ไม่มีแถวยังเป็น `user`
   - down แล้วกลับมาเหมือนเดิม
4. `stale_officer_row_grants_nothing` แถวที่ค้างใน officers แต่ role เป็น `user` ได้ 403

## 7. ความเสี่ยง

- **คนที่มีสิทธิ์เดิมหลุด:** ถ้า 058 ย้ายไม่ครบ หรือ admin กดเปลี่ยน role ก่อน migration
  - ทางกัน: ข้อ 3.2 ทำใน transaction เดียวกับการแทน authorize
  - ก่อนและหลัง ให้นับ `count(officers)` เทียบ `count(role='gis_officer')` + admin ที่มีแถว แล้วบันทึกเป็นหลักฐาน
  - [สันนิษฐาน] ฐานจริงยังไม่มีเจ้าหน้าที่จริง เพราะทุกอย่างเป็น Local synthetic (029:340 `synthetic_only`)
- **งานประมวลผลค้างของคนที่ถูกลดสิทธิ์:**
  - [โค้ด] ใน 043-045 ตัว claim ของ worker ตรวจ session และ worker ที่ผูกไว้ ไม่ได้ตรวจสิทธิ์ของผู้สั่ง (`requested_by`)
  - grep หา `authorize(...requested_by` ไม่พบ จึงคาดว่างานที่เข้าคิวแล้วจะทำต่อจนจบ [ยังไม่ได้ทดสอบ]
  - [ค่าเริ่มต้น] ให้งานเดิมทำจนจบ เพราะการเผยแพร่ยังต้องให้ admin อนุมัติ แต่ retry ใหม่จะถูกปฏิเสธเพราะผ่าน authorize
  - บันทึกไว้ใน audit ว่าผู้สั่งถูกลดสิทธิ์แล้ว
- **merge กับ main:**
  - M ยังไม่มี 027-054, `routers/gis.py` และ `useGisAccess`
  - M นำ U อยู่ 3 commit ที่ไม่แตะไฟล์ใน C34 (diff a2d9dbb..e158fce มีแค่แผนที่และข้อความ) [โค้ด: ตรวจด้วย diff --stat]
  - ถ้าเปลี่ยน admin.py/AdminModal บน gis-unlock ก่อน แล้ว main แก้ไฟล์เดียวกันภายหลังจะชนกัน ควรให้หัวหน้าเลือกว่าจะทำบน gis-unlock แล้ว merge ทีเดียว
  - ป้าย "เจ้าหน้าที่ GIS" บน main ที่ผู้ใช้เห็นอยู่ตอนนี้จะเปลี่ยนความหมายเมื่อ merge
- **การเปลี่ยน role ชนกับคำสั่ง GIS:** PATCH ผ่าน Supabase REST ไม่ได้ถือ lock `gis-auth:` ของ authorize คำสั่งที่ผ่าน authorize ไปแล้วจะทำจนจบใน transaction นั้น [โค้ด 027:190 · ผลกระทบสันนิษฐานว่าต่ำ]

**ยังไม่ได้ตรวจ:** ไม่ได้รันเทสต์ ไม่ได้ลอง migration บน T0 ไม่ได้อ่านเนื้อในของทุกฟังก์ชันที่เรียก `gis.authorize` (71 ครั้ง) ทีละตัว และไม่ได้อ่านตัวห่อ `gis.command` ใน 035/036 ทั้งไฟล์ (อาศัยผล grep ว่าไม่มี "officers")
