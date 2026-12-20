// แยกตรรกะจัดอันดับที่หน้าแรก (Landing) กับแดชบอร์ด (OverviewPanel) ใช้ ออกมาเป็น
// ฟังก์ชันล้วน เพื่อทดสอบได้โดยไม่ต้องเรนเดอร์หน้าเว็บ
//
// /analysis/ranking ส่งข้อมูลเรียงจากน้อยไปมาก (rank 1 = m²/คน น้อยที่สุด)

/**
 * หัวตาราง (เขียวที่สุด) กับท้ายตาราง (น้อยที่สุด) ของดัชนีจังหวัด
 * อันดับใช้ทางเดียวกับ backend และแดชบอร์ด: 1 = น้อยที่สุด, total = มากที่สุด
 * (เดิมหน้าแรกนับกลับให้ 1 = มากที่สุด จังหวัดเดียวกันจึงได้คนละอันดับกับแดชบอร์ด)
 * top: มากที่สุดก่อน อันดับ total, total-1, ... · low: ต่อลงไปจนจบที่อันดับ 1 (น้อยที่สุดจริง)
 * ถ้ามีข้อมูลไม่ถึง 2k จังหวัด low จะไม่ซ้ำกับ top
 */
export function splitIndexRows(data, k = 4) {
  const n = data.length;
  const topCount = Math.min(k, n);
  const lowCount = Math.min(k, n - topCount);
  const top = data.slice(n - topCount).reverse()
    .map((d, i) => ({ d, rank: n - i }));
  const low = data.slice(0, lowCount).reverse()
    .map((d, i) => ({ d, rank: lowCount - i }));
  return { top, low };
}

/**
 * ค่าเฉลี่ย NDVI ในเขตเมืองของจังหวัดที่มีค่า (ไม่นับ null เป็น 0)
 * คืน null ถ้าไม่มีจังหวัดไหนมีค่า
 */
export function meanUrbanNdvi(data) {
  const vals = data.map((d) => d.ndvi_mean_urban).filter((v) => typeof v === 'number');
  if (!vals.length) return null;
  return vals.reduce((s, v) => s + v, 0) / vals.length;
}

/**
 * ห้าจังหวัดน้อยที่สุดกับมากที่สุดของแดชบอร์ด · ถ้ามีข้อมูลไม่ถึง 2k จังหวัด
 * รายการ "มากที่สุด" เอาเฉพาะจังหวัดที่ไม่อยู่ในรายการ "น้อยที่สุด"
 */
export function splitLeastMost(data, k = 5) {
  const least = data.slice(0, k);
  const mostCount = Math.max(0, Math.min(k, data.length - least.length));
  const most = mostCount ? data.slice(data.length - mostCount).reverse() : [];
  return { least, most };
}

/**
 * ตารางเต็มของแท็บภาพรวม: กรองด้วยชื่อจังหวัด (ไทยหรืออังกฤษ) แล้วเรียงตามคอลัมน์
 * ค่า null อยู่ท้ายเสมอไม่ว่าจะเรียงทางไหน เพื่อไม่ให้ช่องว่างขึ้นมาเป็นอันดับแรก
 * nameOf: province (อังกฤษ) -> ชื่อที่แสดง
 */
export function sortFilterRanking(data, { key = 'rank', dir = 'asc', query = '' } = {}, nameOf = (p) => p) {
  const q = query.trim().toLowerCase();
  const rows = q
    ? data.filter((r) => nameOf(r.province).toLowerCase().includes(q)
        || r.province.toLowerCase().includes(q))
    : data.slice();
  const sign = dir === 'desc' ? -1 : 1;
  const val = (r) => (key === 'province' ? nameOf(r.province) : r[key]);
  return rows.sort((a, b) => {
    const va = val(a);
    const vb = val(b);
    if (va == null && vb == null) return 0;
    if (va == null) return 1;
    if (vb == null) return -1;
    if (typeof va === 'string') return sign * va.localeCompare(vb, 'th');
    return sign * (va - vb);
  });
}
