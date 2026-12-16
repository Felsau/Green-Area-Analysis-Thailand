import sys; sys.path.insert(0, '.')
from edit_helper import edit
D = '<green-area-c17>/green-area-frontend/src/components/'
TECH = 'รายละเอียดทางเทคนิค'
edit(D + 'LddPreparedPreview.js', [
("if (!points.length) return <p>Geometry เกินขอบเขต Preview หรือไม่มีส่วนที่แสดงได้</p>;", "if (!points.length) return <p>รูปแปลงเกินขอบเขตตัวอย่าง หรือไม่มีส่วนที่แสดงได้</p>;"),
("<p><strong>Local Preview เท่านั้น — ยังไม่เปิดใช้บน Dashboard</strong></p>", "<p><strong>ตัวอย่างข้อมูลที่เตรียมไว้ ใช้ตรวจทานในเครื่องเท่านั้น</strong></p>"),
("<p>ครบตาม Feature ของไฟล์ต้นฉบับ ไม่ใช่การรับรองว่าครบทั้งจังหวัด", "<p>ครบตามแปลงในไฟล์ต้นฉบับ ไม่ใช่การรับรองว่าครบทั้งจังหวัด"),
("onAction({ title: 'เตรียม Geometry และ Summary ของ LDD',", "onAction({ title: 'เตรียมรูปแปลงและสรุปพื้นที่ของ LDD',"),
("queued: 'รอ Worker',", "queued: 'รอระบบเตรียมข้อมูล',"),
("<p>ความคืบหน้า: {data.job.progress || 0}% · Attempts: {data.attempts?.length || 0}</p>", "<p>ความคืบหน้า: {data.job.progress || 0}% · จำนวนครั้งที่ลอง: {data.attempts?.length || 0}</p>"),
("onAction({ title: 'ตรวจไฟล์ผลลัพธ์จริงด้วย Trusted Verifier',", "onAction({ title: 'ตรวจไฟล์ผลลัพธ์จริง',"),
("<p>Method: <code>{data.method_version}</code> · {data.summary.feature_count} Features · พื้นที่รวม {data.summary.total_area_m2.toLocaleString()} m²</p>",
 "<p>{data.summary.feature_count} แปลง · พื้นที่รวม {data.summary.total_area_m2.toLocaleString()} m²</p>"),
("{data.preview_truncated && <p>Preview แสดงบาง Feature ตามขีดจำกัดการแสดงผล ไฟล์ที่จัดเก็บและตรวจสอบยังคงครบ</p>}",
 "{data.preview_truncated && <p>ตัวอย่างแสดงบางแปลงตามขีดจำกัดการแสดงผล ไฟล์ที่จัดเก็บและตรวจสอบยังคงครบ</p>}"),
("<details><summary>ข้อมูลอ้างอิงผลที่เตรียมไว้</summary><pre>", f"<details className=\"gis-technical\"><summary>{TECH}</summary><p>วิธีคำนวณ: <code>{{data.method_version}}</code></p><pre>"),
])
edit(D + 'LddSetStatus.js', [
("""                <th>ชื่อส่วน (set_part)</th>
                <th>สถานะ</th>
                <th>ฉบับข้อมูล</th>
                <th>อัปโหลดเมื่อ</th>""",
"""                <th>ส่วนของชุด</th>
                <th>สถานะ</th>
                <th>อัปโหลดเมื่อ</th>"""),
("""                  <td>{PART_STATUS_LABELS[part.status] || part.status}</td>
                  <td>{part.edition_id || '—'}</td>
                  <td>{part.uploaded_at || '—'}</td>""",
"""                  <td>{PART_STATUS_LABELS[part.status] || part.status}</td>
                  <td>{part.uploaded_at || '—'}</td>"""),
("""                <tr>
                  <th>ชื่อส่วน (set_part)</th>
                  <th>รหัสข้อผิดพลาด</th>
                  <th>ผลต่อชุด</th>
                  <th>ฉบับข้อมูล</th>
                </tr>""",
"""                <tr>
                  <th>ส่วนของชุด</th>
                  <th>รหัสข้อผิดพลาด</th>
                  <th>ผลต่อชุด</th>
                </tr>"""),
("""                    <td>{file.blocking ? 'บล็อกชุด จนกว่าจะถอนไฟล์นี้' : 'ไม่บล็อก มีไฟล์ที่ผ่านแล้วในส่วนนี้'}</td>
                    <td>{file.edition_id || '—'}</td>""",
"""                    <td>{file.blocking ? 'บล็อกชุด จนกว่าจะถอนไฟล์นี้' : 'ไม่บล็อก มีไฟล์ที่ผ่านแล้วในส่วนนี้'}</td>"""),
("""      {withdrawnParts.length > 0 && (
        <p>ส่วนที่ถูกถอน: {withdrawnParts.join(', ')}</p>
      )}""",
f"""      {{withdrawnParts.length > 0 && (
        <p>ส่วนที่ถูกถอน: {{withdrawnParts.join(', ')}}</p>
      )}}

      {{(partStatus.some(part => part.edition_id) || failedFiles.some(file => file.edition_id)) && (
        <details className="gis-technical">
          <summary>{TECH}</summary>
          <ul>
            {{partStatus.filter(part => part.edition_id).map((part, index) => (
              <li key={{`part-${{part.edition_id}}-${{index}}`}}>{{part.set_part}} · รหัสฉบับ: {{part.edition_id}}</li>
            ))}}
            {{failedFiles.filter(file => file.edition_id).map((file, index) => (
              <li key={{`failed-${{file.edition_id}}-${{index}}`}}>{{file.set_part}} (ไฟล์ที่ล้มเหลว) · รหัสฉบับ: {{file.edition_id}}</li>
            ))}}
          </ul>
        </details>
      )}}"""),
])
edit(D + 'LddPublicationActions.js', [
("""    <p>Admin · Local LDD เท่านั้น · ตรวจไฟล์จริงใหม่ก่อนเปลี่ยนฉบับ · ไม่รับรองว่าครบทั้งจังหวัด</p>
    <p>{active?'กำลังเปิดใช้ฉบับนี้':'ยังไม่ได้เปิดใช้ฉบับนี้'} · ไม่เปลี่ยน NDVI/LST</p>
    {!active && <>""",
"""    <p>ผู้ดูแลระบบ · LDD ในเครื่องเท่านั้น · ตรวจไฟล์จริงใหม่ก่อนเปลี่ยนฉบับ · ไม่รับรองว่าครบทั้งจังหวัด · ไม่เปลี่ยน NDVI/LST</p>
    {active && <p>ฉบับนี้ใช้งานอยู่</p>}
    {!active && <>
      {/* C32 item 7: the only "validated but not activated" warning, next to the activation button. */}
      <p>ตรวจผ่านแล้วแต่ยังไม่ได้เปิดใช้</p>"""),
("<p>Withdrawn เป็นสถานะปลายทาง เก็บไฟล์เดิมไว้ และไม่สามารถ Rollback มาฉบับที่ถอนแล้ว</p>",
 "<p>ฉบับที่ถอนแล้วจะกลับมาใช้อีกไม่ได้ ระบบเก็บไฟล์เดิมไว้ และย้อนกลับมาฉบับที่ถอนแล้วไม่ได้</p>"),
])
edit(D + 'PublishedLddSummary.js', [
("· Edition <code>{source.edition_id}</code></p>", "· ฉบับ <code>{source.edition_id}</code></p>"),
("{v2&&outcome&&<p>ผลตรวจไฟล์: {outcome} ({meta.validation_outcome})</p>}", "{v2&&outcome&&<p>ผลตรวจไฟล์: {outcome}</p>}"),
])
print('ldd files ok')
