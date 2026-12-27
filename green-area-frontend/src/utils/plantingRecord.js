// ตรวจฟอร์มบันทึกการปลูก และจัดรูปวันที่ที่ใช้ทั้งในฟอร์มกับประวัติ
export const MAX_SPECIES_LENGTH = 100;
const MAX_QUANTITY = 1_000_000;
const MAX_TREE_AGE = 200;

// วันนี้ตามเวลาไทย (UTC+7) ให้ตรงกับที่ระบบใช้ตรวจ ไม่ขึ้นกับเวลาที่ตั้งในเครื่อง
export const todayInThailand = () => new Date(Date.now() + 7 * 3600e3).toISOString().slice(0, 10);

const thaiDate = (date, timeZone) => (Number.isNaN(date.getTime()) ? '' : date.toLocaleDateString(
  'th-TH', { day: 'numeric', month: 'long', year: 'numeric', timeZone }));

/** '2026-08-12' → '12 สิงหาคม 2569' · วันที่ล้วนไม่มีเวลา จึงต้องอ่านเป็น UTC ทั้งขาเข้าและขาออก */
export const formatPlantingDate = (day) => (day ? thaiDate(new Date(`${day}T00:00:00Z`), 'UTC') : '');
export const formatRecordedAt = (iso) => (iso ? thaiDate(new Date(iso), 'Asia/Bangkok') : '');

// แป้นพิมพ์ไทยพิมพ์เลขไทยได้ อย่าให้ผู้ใช้ติดเพราะเรื่องนี้
const clean = (text) => String(text ?? '').trim().replace(/[๐-๙]/g, d => '๐๑๒๓๔๕๖๗๘๙'.indexOf(d));
const toNumber = (text) => (/^-?(\d+\.?\d*|\.\d+)$/.test(text) ? Number(text) : NaN);
const between = (n, min, max) => n >= min && n <= max;  // NaN ได้ false

export const emptyPlantingForm = (spot) => ({
  species: '', quantity: '', plantingDate: '', treeAge: '', ...spotPosition(spot),
});

/** พิกัดของจุดเป็นข้อความสำหรับช่องกรอก · 6 ตำแหน่งละเอียดราว 10 ซม. ยาวกว่านั้นอ่านยากเปล่า ๆ */
export const spotPosition = ({ lat, lng }) => ({
  lat: String(Number(lat.toFixed(6))), lng: String(Number(lng.toFixed(6))),
});

/** พิกัดที่คัดลอกจาก Google Maps มาเป็นคู่ "18.1, 100.5" หรือ "(18.1, 100.5)" ในช่องเดียว */
export function splitCoordinatePair(text) {
  const pair = clean(text).replace(/^\(\s*|\s*\)$/g, '').split(/\s*,\s*|\s+/);
  return pair.length === 2 && pair.every(part => !Number.isNaN(toNumber(part)))
    ? { lat: pair[0], lng: pair[1] } : null;
}

function plantingDateError(day, incomplete) {
  if (incomplete) return 'วันที่ปลูกยังกรอกไม่ครบ ต้องมีทั้งวัน เดือน และปี';
  if (!day) return null;
  // บางเครื่องให้พิมพ์ปีเป็น ค.ศ. คนไทยพิมพ์ 2569 แล้วจะกลายเป็นอนาคตอีกห้าร้อยปี
  if (Number(day.split('-')[0]) >= 2400) return 'ปีของวันที่ปลูกต้องเป็น ค.ศ. เช่น 2026 ไม่ใช่ 2569';
  if (day > todayInThailand()) return 'วันที่ปลูกต้องไม่เลยวันนี้';
  if (day < '1900-01-01') return 'วันที่ปลูกต้องไม่ก่อน พ.ศ. 2443 (ค.ศ. 1900)';
  return null;
}

export const samePosition = (a, b) => a?.lat === b?.lat && a?.lng === b?.lng;

/** คืน errors ตามลำดับช่องบนจอ (ว่าง = ผ่าน) และ record ที่พร้อมส่ง
 *  dateIncomplete = ช่องวันที่กรอกค้างไว้ไม่ครบ ซึ่งเบราว์เซอร์ให้ค่าว่างเหมือนไม่ได้กรอก */
export function checkPlantingForm(values, { dateIncomplete = false } = {}) {
  const species = values.species.trim();
  const rawQuantity = clean(values.quantity);
  const quantity = /^(\d+|\d{1,3}(,\d{3})+)$/.test(rawQuantity) ? Number(rawQuantity.replace(/,/g, '')) : NaN;
  const rawAge = clean(values.treeAge);
  const treeAge = rawAge ? toNumber(rawAge) : null;
  const lat = toNumber(clean(values.lat));
  const lng = toNumber(clean(values.lng));

  const errors = {};
  if (!species) errors.species = 'กรอกพันธุ์ไม้ที่ปลูก';
  else if (species.length > MAX_SPECIES_LENGTH) errors.species = `ชื่อพันธุ์ไม้ต้องยาวไม่เกิน ${MAX_SPECIES_LENGTH} ตัวอักษร`;
  if (!rawQuantity) errors.quantity = 'กรอกจำนวนต้น';
  else if (!between(quantity, 1, MAX_QUANTITY)) errors.quantity = 'จำนวนต้นต้องเป็นเลขจำนวนเต็ม 1 ถึง 1,000,000';
  const dateError = plantingDateError(values.plantingDate, dateIncomplete);
  if (dateError) errors.plantingDate = dateError;
  else if (!values.plantingDate && !rawAge) errors.when = 'กรอกวันที่ปลูกหรืออายุต้นไม้อย่างน้อยหนึ่งช่อง';
  if (rawAge && !between(treeAge, 0, MAX_TREE_AGE)) errors.treeAge = 'อายุต้นไม้ต้องเป็นตัวเลข 0 ถึง 200 เช่น 2 หรือ 0.5';
  // ช่วงของประเทศไทย จับการสลับสองช่องและจุดทศนิยมหายได้ทันที · อยู่ในจังหวัดหรือไม่ ระบบตรวจตอนบันทึก
  if (!between(lat, 5, 21)) errors.lat = 'ละติจูดต้องเป็นตัวเลข 5 ถึง 21 เช่น 18.1234';
  if (!between(lng, 97, 106)) errors.lng = 'ลองจิจูดต้องเป็นตัวเลข 97 ถึง 106 เช่น 100.5678';

  return {
    errors,
    record: {
      location: { lat, lng }, species, quantity,
      planting_date: values.plantingDate || null, tree_age: treeAge,
    },
  };
}
