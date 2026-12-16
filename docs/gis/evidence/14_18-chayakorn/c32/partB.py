import sys; sys.path.insert(0, '.')
from edit_helper import edit
D = '<green-area-c17>/green-area-frontend/src/'
S1, S2, S3, S4 = 'เลือกจังหวัดและปีของข้อมูล', 'อัปโหลดไฟล์ เดี่ยวหรือเป็นส่วนของชุด', 'ดูรายงานผลตรวจ', 'เปิดใช้ฉบับที่ตรวจผ่าน'
edit(D + 'components/GisManagement.js', [
# month field: hidden for the yearly LDD profile (the submit already sends month 0 for LDD)
("""        <Field label="ประเภทข้อมูล"><select name="profile"><option value="ldd_shapefile:landuse">Shapefile LDD รายปี</option><option value="geotiff:ndvi">GeoTIFF NDVI</option><option value="geotiff:lst">GeoTIFF LST</option></select></Field>
        <Field label="เดือน GeoTIFF (0 = รายปี / LDD ใช้ 0 เสมอ)" name="month" type="number" min="0" max="12" required defaultValue="0" />
      </>}""",
"""        <DatasetProfileFields />
      </>}"""),
("function FormDialog({ form, prepare, close, provinces }) {",
"""// C32-3: the yearly LDD profile has no month; the submit sends month 0 for LDD, so the field shows only for GeoTIFF.
function DatasetProfileFields() {
  const [profile, setProfile] = useState('ldd_shapefile:landuse');
  return <>
    <Field label="ประเภทข้อมูล"><select name="profile" value={profile} onChange={event => setProfile(event.target.value)}><option value="ldd_shapefile:landuse">Shapefile LDD รายปี</option><option value="geotiff:ndvi">GeoTIFF NDVI</option><option value="geotiff:lst">GeoTIFF LST</option></select></Field>
    {!profile.startsWith('ldd_shapefile:') && <Field label="เดือน GeoTIFF (0 = รายปี)" name="month" type="number" min="0" max="12" required defaultValue="0" />}
  </>;
}

function FormDialog({ form, prepare, close, provinces }) {"""),
# step 2 and 3 in the dataset detail; the old 4-item list moves to the page guide
("""      <ol className="gis-workflow" aria-label="ขั้นตอนจัดการชุดข้อมูล"><li>สร้างชุดข้อมูล</li><li>อัปโหลดไฟล์</li><li>ส่งตรวจสอบ</li><li>ดูรายงาน</li></ol>
      <p className="gis-help">เริ่มจากอัปโหลดไฟล์เป็นฉบับใหม่ แล้วส่งตรวจสอบแต่ละฉบับ</p>""",
f"""      <p className="gis-kicker gis-step-label">ขั้นที่ 2 · {S2}</p>
      <p className="gis-help">เริ่มจากอัปโหลดไฟล์เป็นฉบับใหม่ แล้วส่งตรวจสอบแต่ละฉบับ</p>"""),
("""      {dataset.kind === 'ldd_shapefile' && <LddSetStatus dataset={dataset} version={version} />}
      <h3>ฉบับข้อมูล (หน้านี้)</h3>""",
f"""      <p className="gis-kicker gis-step-label">ขั้นที่ 3 · {S3}</p>
      {{dataset.kind === 'ldd_shapefile' && <LddSetStatus dataset={{dataset}} version={{version}} />}}
      <h3>ฉบับข้อมูล (หน้านี้)</h3>"""),
# page guide and step 1 on the datasets tab
("""    <div role="tabpanel" id="gis-panel-datasets" aria-labelledby="gis-tab-datasets" hidden={view !== 'datasets'}>
    <div className={`gis-master-detail${selectedDataset ? ' has-selection' : ''}`}>
    <section className="gis-card gis-catalog"><h2>ชุดข้อมูล</h2>""",
f"""    <div role="tabpanel" id="gis-panel-datasets" aria-labelledby="gis-tab-datasets" hidden={{view !== 'datasets'}}>
    <ol className="gis-workflow" aria-label="ขั้นตอนจัดการชุดข้อมูล">
      <li><strong>ขั้นที่ 1</strong> {S1}</li><li><strong>ขั้นที่ 2</strong> {S2}</li>
      <li><strong>ขั้นที่ 3</strong> {S3}</li><li><strong>ขั้นที่ 4</strong> {S4}</li>
    </ol>
    <div className={{`gis-master-detail${{selectedDataset ? ' has-selection' : ''}}`}}>
    <section className="gis-card gis-catalog"><p className="gis-kicker gis-step-label">ขั้นที่ 1 · {S1}</p><h2>ชุดข้อมูล</h2>"""),
# step 3 on the jobs tab (the reports live there)
("""    <section className="gis-card"><h2>งานตรวจสอบข้อมูล GIS</h2>""",
f"""    <section className="gis-card"><p className="gis-kicker gis-step-label">ขั้นที่ 3 · {S3}</p><h2>งานตรวจสอบข้อมูล GIS</h2>"""),
])
edit(D + 'components/LddPublicationActions.js', [
("""  return <section aria-label="เปิดใช้ LDD ใน Local Dashboard" className="gis-banner">
""", f"""  return <section aria-label="เปิดใช้ LDD ใน Local Dashboard" className="gis-banner">
    <p className="gis-kicker gis-step-label">ขั้นที่ 4 · {S4}</p>
"""),
])
edit(D + 'styles/gis.css', [
(""".gis-workflow { display:grid; grid-template-columns:repeat(4,1fr); gap:8px; padding:0; margin:24px 0 12px; counter-reset:gis-step; list-style:none; }
.gis-workflow li { border-top:2px solid var(--rule-2); padding-top:10px; font-size:var(--t-sm); }
.gis-workflow li::before { counter-increment:gis-step; content:counter(gis-step) ' · '; color:var(--accent); font-weight:600; }""",
""".gis-workflow { display:grid; grid-template-columns:repeat(4,1fr); gap:8px; padding:0; margin:24px 0 12px; list-style:none; }
.gis-workflow li { border-top:2px solid var(--rule-2); padding-top:10px; font-size:var(--t-sm); }
.gis-workflow li strong { display:block; color:var(--accent); font-weight:600; }
.gis-step-label { margin:0 0 4px; }"""),
])
print('ok')
