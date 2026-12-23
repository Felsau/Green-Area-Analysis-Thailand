import * as turf from '@turf/turf';

// แปลงข้อมูล LDD ฉบับที่เปิดใช้ ให้อยู่ในรูปเดียวกับผลของ Dynamic World
// (classes / source_label / total_km2) การ์ดและคำอธิบายสีจึงไม่ต้องรู้ว่ามาจากแหล่งไหน
const NUMERIC = ['', 'U', 'A', 'F', 'W', 'M'];

// ประเภทหลักของแปลง — ไฟล์รุ่นใหม่มี classification จากขั้นตรวจแล้ว รุ่นเดิมมีแค่ LUL1_CODE
export function mainClass(properties = {}) {
  const value = properties.classification ?? properties.LUL1_CODE;
  const main = typeof value === 'number' ? NUMERIC[value] : String(value ?? '').trim();
  return NUMERIC.includes(main) && main ? main : null;
}

const polygonsOf = (geometry) => (geometry.type === 'Polygon' ? [geometry.coordinates] : geometry.coordinates);

const overlaps = (a, b) => a[0] <= b[2] && a[2] >= b[0] && a[1] <= b[3] && a[3] >= b[1];

function edgesOf(geometry) {
  const edges = [];
  for (const polygon of polygonsOf(geometry)) for (const ring of polygon) {
    for (let i = 1; i < ring.length; i += 1) {
      const [ax, ay] = ring[i - 1], [bx, by] = ring[i];
      edges.push({ ax, ay, dx: bx - ax, dy: by - ay,
        box: [Math.min(ax, bx), Math.min(ay, by), Math.max(ax, bx), Math.max(ay, by)] });
    }
  }
  return edges;
}

// เส้นขอบเส้นนี้ผ่านกรอบสี่เหลี่ยมจริงหรือไม่ (มุมทั้งสี่ต้องไม่อยู่ฝั่งเดียวกันของเส้น)
function crosses({ ax, ay, dx, dy, box }, own) {
  if (!overlaps(own, box)) return false;
  const sides = [[own[0], own[1]], [own[2], own[1]], [own[2], own[3]], [own[0], own[3]]]
    .map(([x, y]) => dx * (y - ay) - dy * (x - ax));
  return !(sides.every(s => s > 0) || sides.every(s => s < 0));
}

// ย่อรูปให้เหลือเฉพาะในกรอบ (เผื่อขอบราว 1 ม.) · คืน null เมื่อไม่เหลืออะไรในกรอบ
const PAD = 1e-5;
function cropTo(feature, box) {
  const cropped = turf.bboxClip(feature, [box[0] - PAD, box[1] - PAD, box[2] + PAD, box[3] + PAD]);
  const polygons = polygonsOf(cropped.geometry).filter(polygon => polygon[0]?.length >= 4)
    .map(polygon => polygon.filter(ring => ring.length >= 4));
  return polygons.length ? turf.multiPolygon(polygons) : null;
}

// ตัดแปลงตามขอบอำเภอ · แปลงที่เส้นขอบไม่ผ่านกรอบเลยอยู่ในหรือนอกทั้งแปลงแน่นอน จึงดูจุดเดียวพอ
// แปลงที่เหลือย่อทั้งสองรูปก่อน เพราะแปลงถนนของกรุงเทพฯ ยาวทั้งจังหวัด ตัดตรง ๆ แปลงเดียวใช้เวลาเกินวินาที
export function clipToDistrict(features, district) {
  const box = turf.bbox(district), edges = edgesOf(district.geometry), kept = [];
  for (const feature of features) {
    const own = turf.bbox(feature);
    if (!overlaps(own, box)) continue;
    if (!edges.some(edge => crosses(edge, own))) {
      if (turf.booleanPointInPolygon(polygonsOf(feature.geometry)[0][0][0], district)) kept.push(feature);
      continue;
    }
    const near = cropTo(feature, box), border = near && cropTo(district, own);
    const part = border && turf.intersect(turf.featureCollection([near, border]));
    if (!part) continue;
    const whole = turf.area(feature);
    kept.push({ ...feature, geometry: part.geometry,
      properties: { ...feature.properties, kept_ratio: whole > 0 ? turf.area(part) / whole : 0 } });
  }
  return kept;
}

// พื้นที่ของแปลงใช้ค่าที่ผ่านการตรวจแล้วในไฟล์ (คูณสัดส่วนที่เหลือหลังตัด) ไม่คำนวณใหม่คนละวิธี
function areasOf(features) {
  const areas = {};
  for (const { properties, geometry } of features) {
    const main = mainClass(properties);
    if (!main) continue;
    const stored = properties.area_m2 ?? properties.Shape_Area;
    const area = Number.isFinite(stored) ? stored * (properties.kept_ratio ?? 1) : turf.area(geometry);
    areas[main] = (areas[main] || 0) + area;
  }
  return areas;
}

export const editionLabel = (year) => `พ.ศ. ${year + 543}`;

// district = Feature ของอำเภอที่เลือก หรือ null = ทั้งจังหวัด
export function activeLddView(bundle, district = null) {
  const year = bundle.source_identity.data_year;
  const features = district ? clipToDistrict(bundle.geometry.features, district) : bundle.geometry.features;
  const areas = (!district && bundle.summary.area_by_main_m2) || areasOf(features);
  const total = Object.values(areas).reduce((sum, value) => sum + value, 0);
  return {
    snapshot_id: bundle.snapshot_id, year, features, legend: bundle.legend,
    scope: district ? district.properties.name : null,
    summary: {
      source: 'ldd_active', source_label: 'กรมพัฒนาที่ดิน (LDD)', data_year: year + 543, data_year_ce: year,
      total_km2: Number((total / 1e6).toFixed(2)),
      classes: bundle.legend.map(({ code, name_th, color }) => ({ code, name_th, color,
        share_pct: total > 0 ? Number(((areas[code] || 0) * 100 / total).toFixed(1)) : 0,
        area_km2: Number(((areas[code] || 0) / 1e6).toFixed(2)) })),
    },
  };
}
