export const PROVINCE_TH = {
  "Amnat Charoen": "อำนาจเจริญ", "Ang Thong": "อ่างทอง",
  "Bangkok Metropolis": "กรุงเทพมหานคร", "Bueng Kan": "บึงกาฬ",
  "Buri Ram": "บุรีรัมย์", "Chachoengsao": "ฉะเชิงเทรา",
  "Chai Nat": "ชัยนาท", "Chaiyaphum": "ชัยภูมิ",
  "Chanthaburi": "จันทบุรี", "Chiang Mai": "เชียงใหม่",
  "Chiang Rai": "เชียงราย", "Chon Buri": "ชลบุรี",
  "Chumphon": "ชุมพร", "Kalasin": "กาฬสินธุ์",
  "Kamphaeng Phet": "กำแพงเพชร", "Kanchanaburi": "กาญจนบุรี",
  "Khon Kaen": "ขอนแก่น", "Krabi": "กระบี่",
  "Lampang": "ลำปาง", "Lamphun": "ลำพูน",
  "Loei": "เลย", "Lop Buri": "ลพบุรี",
  "Mae Hong Son": "แม่ฮ่องสอน", "Maha Sarakham": "มหาสารคาม",
  "Mukdahan": "มุกดาหาร", "Nakhon Nayok": "นครนายก",
  "Nakhon Pathom": "นครปฐม", "Nakhon Phanom": "นครพนม",
  "Nakhon Ratchasima": "นครราชสีมา", "Nakhon Sawan": "นครสวรรค์",
  "Nakhon Si Thammarat": "นครศรีธรรมราช", "Nan": "น่าน",
  "Narathiwat": "นราธิวาส", "Nong Bua Lam Phu": "หนองบัวลำภู",
  "Nong Khai": "หนองคาย", "Nonthaburi": "นนทบุรี",
  "Pathum Thani": "ปทุมธานี", "Pattani": "ปัตตานี",
  "Phangnga": "พังงา", "Phatthalung": "พัทลุง",
  "Phayao": "พะเยา", "Phetchabun": "เพชรบูรณ์",
  "Phetchaburi": "เพชรบุรี", "Phichit": "พิจิตร",
  "Phitsanulok": "พิษณุโลก", "Phra Nakhon Si Ayutthaya": "พระนครศรีอยุธยา",
  "Phrae": "แพร่", "Phuket": "ภูเก็ต",
  "Prachin Buri": "ปราจีนบุรี", "Prachuap Khiri Khan": "ประจวบคีรีขันธ์",
  "Ranong": "ระนอง", "Ratchaburi": "ราชบุรี",
  "Rayong": "ระยอง", "Roi Et": "ร้อยเอ็ด",
  "Sa Kaeo": "สระแก้ว", "Sakon Nakhon": "สกลนคร",
  "Samut Prakan": "สมุทรปราการ", "Samut Sakhon": "สมุทรสาคร",
  "Samut Songkhram": "สมุทรสงคราม", "Saraburi": "สระบุรี",
  "Satun": "สตูล", "Si Sa Ket": "ศรีสะเกษ",
  "Sing Buri": "สิงห์บุรี", "Songkhla": "สงขลา",
  "Sukhothai": "สุโขทัย", "Suphan Buri": "สุพรรณบุรี",
  "Surat Thani": "สุราษฎร์ธานี", "Surin": "สุรินทร์",
  "Tak": "ตาก", "Trang": "ตรัง",
  "Trat": "ตราด", "Ubon Ratchathani": "อุบลราชธานี",
  "Udon Thani": "อุดรธานี", "Uthai Thani": "อุทัยธานี",
  "Uttaradit": "อุตรดิตถ์", "Yala": "ยะลา",
  "Yasothon": "ยโสธร",
};

export const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000';

// ── เวลาของการเรียก API ─────────────────────────────────────────────────────
// ระบบนี้ "คำนวณสดจาก Google Earth Engine เมื่อไม่มีในแคช" เป็นพฤติกรรมปกติ ไม่ใช่
// ความผิดปกติ เวลาที่วัดได้จริง 13 ก.ย. 2569 จึงกระจายกว้างมาก:
//   · อ่านจากแคช                      0.06–0.5 วินาที
//   · ปลุกเครื่อง (Render free)       42–47 วินาที
//   · NDVI ระดับจังหวัดคำนวณใหม่      26–92 วินาที
//   · /recommend เชียงใหม่            **242 วินาที**
//
// ⚠️ บทเรียน: timeout เดิมที่ตั้งไว้ 90 วินาทีสั้นเกินไปจนทำให้หน้า "AI แนะนำ" ของ
// จังหวัดใหญ่พังทั้งฟีเจอร์ — ค่าพวกนี้ต้องเผื่อการคำนวณจริง ไม่ใช่เผื่อแค่ cold start
//
// API_TIMEOUT_MS          เพดานของคำขอทั่วไป (อ่านแคช / คำนวณระดับจังหวัด)
// API_COMPUTE_TIMEOUT_MS  เพดานของงานที่คำนวณหนักจาก GEE แน่ ๆ — recommend,
//                         custom-area, urban-subset, landuse, timelapse, tile
// API_RETRY_HEADROOM_MS   เวลาที่เผื่อไว้ให้ retry ของความล้มเหลวแบบเร็ว
//                         (network error / 5xx) งบรวม = timeout + ค่านี้
// API_MIN_ATTEMPT_MS      เหลือเวลาน้อยกว่านี้ก็ไม่ต้องเริ่มครั้งใหม่
export const API_TIMEOUT_MS = 180_000;
export const API_COMPUTE_TIMEOUT_MS = 480_000;
export const API_RETRY_HEADROOM_MS = 30_000;
export const API_MIN_ATTEMPT_MS = 5_000;

// ค้างเกินนี้ถือว่าช้าผิดปกติ → ขึ้นป้ายบอกสถานะ (คำขอที่เข้าแคชตอบใน < 2 วินาทีเสมอ)
export const API_COLD_START_HINT_MS = 4_000;

// เครื่องหลับแล้ว Render ปฏิเสธคำขอทันที: เว้นช่วงแล้วถามใหม่ทีละครั้ง ช่วงแรกสั้นเผื่อเป็นแค่เน็ตสะดุด
// ช่วงหลังยาวขึ้นเพราะถามถี่แล้วยิ่งไม่ปลุก ช่วงสุดท้ายใช้ซ้ำไปจนครบเพดาน (ดู utils/serverWake.js)
export const WAKE_PAUSES_MS = [3_000, 10_000, 20_000, 40_000, 90_000];
export const WAKE_PROBE_TIMEOUT_MS = 60_000;
export const WAKE_LIMIT_MS = 300_000;   // ต้องตรงกับที่ป้าย "กำลังเริ่มระบบ" บอก (3–5 นาที)

// ถ้าเพิ่งได้ response จาก backend ภายในเวลานี้ แปลว่าเซิร์ฟเวอร์ "ตื่นอยู่แน่นอน"
// คำขอที่ช้าหลังจากนั้นจึงไม่ใช่ cold start แต่เป็นการคำนวณจริง — ใช้แยกข้อความบนป้าย
// ไม่ให้ไปบอกผู้ใช้ว่า "กำลังปลุกเซิร์ฟเวอร์" ทั้งที่เครื่องตื่นอยู่แล้ว
export const API_SERVER_ALIVE_TTL_MS = 60_000;
export const MAP_STYLE = 'https://basemaps.cartocdn.com/gl/positron-gl-style/style.json';
export const MAP_STYLE_DARK = 'https://basemaps.cartocdn.com/gl/dark-matter-gl-style/style.json';

// แผนที่ฐานแบบภาพถ่ายดาวเทียม (Esri World Imagery) — เป็น style ของ MapLibre ที่เขียนเอง
// ทั้งก้อน เพราะ Esri ให้บริการเป็น XYZ raster ไม่ใช่ vector style เหมือน CARTO
//   · ไม่ต้องใช้ API key และ CSP ปัจจุบันอนุญาต img/connect https: อยู่แล้ว
//   · Esri เรียงไทล์เป็น /tile/{z}/{row}/{col} จึงต้องสลับเป็น {z}/{y}/{x}
//   · ซ้อนชั้น reference (ขอบเขต+ชื่อสถานที่) ทับไว้ ไม่งั้นภาพถ่ายล้วนจะหาจังหวัด/อำเภอ
//     ไม่เจอเลย — ชั้นนี้เป็น PNG โปร่งใส วางบนภาพถ่ายได้ตรง ๆ
// ประกาศเป็นค่าคงที่ระดับโมดูล → identity คงที่ ไม่ทำให้ maplibre reload style ทุก render
export const MAP_STYLE_SATELLITE = {
  version: 8,
  sources: {
    'esri-imagery': {
      type: 'raster',
      tiles: ['https://services.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}'],
      tileSize: 256,
      maxzoom: 19,
      attribution: 'Imagery © Esri, Maxar, Earthstar Geographics, GIS User Community',
    },
    'esri-reference': {
      type: 'raster',
      tiles: ['https://services.arcgisonline.com/ArcGIS/rest/services/Reference/World_Boundaries_and_Places/MapServer/tile/{z}/{y}/{x}'],
      tileSize: 256,
      maxzoom: 19,
      attribution: 'Esri, Garmin, GeoTechnologies, Inc.',
    },
  },
  layers: [
    { id: 'esri-imagery', type: 'raster', source: 'esri-imagery' },
    { id: 'esri-reference', type: 'raster', source: 'esri-reference' },
  ],
};

export const INITIAL_VIEW_STATE = {
  longitude: 101.0,
  latitude: 13.0,
  zoom: 5.5,
  pitch: 0,
  bearing: 0,
};

export const CURRENT_YEAR = new Date().getFullYear();
// ปีที่หน้าจอเปิดมาเจอเป็นค่าเริ่มต้น = ปีล่าสุดที่มีภาพครบ 12 เดือน ไม่ใช่ปีปฏิทิน
// ต้นมกราคมปีปัจจุบันมีภาพแค่ไม่กี่วัน (ทดสอบผู้ใช้ 5-7 ม.ค. 2027 จะเปิดมาเจอปี 2027
// ที่ยังไม่มีอันดับเลย) · ปีปัจจุบันยังเลือกได้ แต่ติดป้ายว่ายังไม่ครบปี
// ตรงกับ latest_full_year() ฝั่ง backend
export const LATEST_FULL_YEAR = CURRENT_YEAR - 1;
export const yearLabel = (y) => (y === CURRENT_YEAR ? `${y} (ยังไม่ครบปี)` : String(y));
// ปีครบ 6 ปีล่าสุด + ปีปัจจุบัน · นับจากปีล่าสุดที่ครบปี ไม่ใช่ปีปฏิทิน ไม่งั้นพอขึ้นปีใหม่
// ปีเก่าสุดหลุดจากรายการทันที (ม.ค. 2027 จะเหลือ 2022-2027 แต่โจทย์ทดสอบผู้ใช้ใช้ 2021)
export const AVAILABLE_YEARS = Array.from({ length: 7 }, (_, i) => LATEST_FULL_YEAR - 5 + i);

// ปีแรกที่มีภาพ Sentinel-2 ใช้ได้ — จุดเริ่มของ time-lapse (FR-10) และฐานของ
// "ชุดข้อมูลรายปี" ที่โฆษณาบนหน้าแรก · ตัวเลขเดียวกันสองที่ ต้องไม่ hardcode แยก
export const DATA_START_YEAR = 2015;
export const DATA_YEAR_SPAN = CURRENT_YEAR - DATA_START_YEAR + 1;

// จำนวนอำเภอ/เขตที่ผู้ใช้เลือกดูได้จริง = รูปใน thailand_districts.json ไม่นับทะเลสาบสงขลา
// (GADM ใส่ทะเลสาบเป็นรูป 2 รูปของพัทลุงกับสงขลา) · ทางการมี 928 แต่ GADM รวมไว้ 2 คู่:
// บางไทร อยู่ในบางซ้าย (อยุธยา) และกัลยาณิวัฒนา อยู่ในแม่แจ่ม (เชียงใหม่) จึงเหลือ 926
// แยกอำเภอเพิ่มเมื่อไหร่ เลขนี้ต้องขยับตาม (constants.test.js นับจากไฟล์จริง)
export const TOTAL_DISTRICTS = 926;
export const TOTAL_PROVINCES = Object.keys(PROVINCE_TH).length;   // 77

// แหล่งข้อมูลการใช้ที่ดิน — ตรงกับ LANDUSE_SOURCES ฝั่ง backend (schema ผลลัพธ์เดียวกัน)
//   dynamic_world = ดาวเทียมจำแนกอัตโนมัติ รายปี ทั้งประเทศ
//   ldd           = ข้อมูลราชการ LDD 1:25,000 สำรวจภาคสนาม (มีรายละเอียด 96 ประเภท)
export const LANDUSE_SOURCES = [
  { id: 'dynamic_world', label: 'ภาพดาวเทียม', hint: 'Dynamic World 10m · รายปี · ทั้งประเทศ' },
  { id: 'ldd', label: 'กรมพัฒนาที่ดิน', hint: 'กรมพัฒนาที่ดิน 1:25,000 · ปี 2566' },
];
// จังหวัด (ชื่อ EN) ที่มีข้อมูล LDD ในระบบ — ตรงกับ LDD_COVERAGE_PROVINCES ฝั่ง backend
// ยังไม่ครอบคลุมจังหวัดนี้ → UI ไม่โชว์ตัวเลือก LDD (คงไว้ที่ Dynamic World)
export const LDD_PROVINCES = ['Bangkok Metropolis'];

// Green-space reference (m² per person) = the Green Bangkok 2030 target of 10 m²/person
// (C40 Cities 2020; ONEP press release 3 Nov 2023). The often-quoted "WHO 9 m²" is not
// in the WHO source documents, so it is no longer used. Single source of truth for
// deficit math + report copy. Mirrors WHO_STANDARD_M2 in the backend.
export const WHO_STANDARD_M2 = 10;
