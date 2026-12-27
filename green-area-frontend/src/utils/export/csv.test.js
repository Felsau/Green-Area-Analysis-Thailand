import { downloadCsv } from './shared';
import { exportRankingCsv, exportCompareCsv, exportRecommendCsv, exportStatsCsv, exportTrendCsv } from './csv';

// mock low-level shared เพื่อจับ rows ที่ส่งเข้า downloadCsv (ไม่แตะ DOM/Blob จริง)
// jest hoist vi.mock ขึ้นเหนือ import อัตโนมัติ → downloadCsv ที่ import มาเป็น mock
vi.mock('./shared', () => ({
  ts: () => '20260101_0000',
  downloadCsv: vi.fn(),
}));

const lastCall = () => downloadCsv.mock.calls[downloadCsv.mock.calls.length - 1];
const flat = (rows) => rows.flat();

beforeEach(() => downloadCsv.mockClear());

describe('exportRankingCsv', () => {
  it('map ชื่อจังหวัด EN → TH + ใส่ rank stats + ตั้งชื่อไฟล์ตามปี', () => {
    exportRankingCsv({
      rankingYear: 2023,
      rankingStats: { total: 77, whoPass: 10, whoFail: 67 },
      rankingData: [
        { rank: 1, province: 'Bangkok Metropolis', m2_per_person_urban: 31.5,
          ndvi_mean_urban: 0.27, green_share_in_urban_pct: 18 },
      ],
    });
    const [rows, filename] = lastCall();
    const cells = flat(rows);
    expect(cells).toContain('Bangkok Metropolis');
    expect(cells).toContain('กรุงเทพมหานคร');     // PROVINCE_TH mapping
    expect(cells).toContain(67);                   // whoFail stat
    expect(filename).toBe('ranking_2023_20260101_0000.csv');
  });
});

describe('exportCompareCsv', () => {
  it('จังหวัดที่ไม่มีใน PROVINCE_TH ใช้ชื่อเดิมเป็น fallback', () => {
    exportCompareCsv({
      compareYear: 2023,
      compareMetric: 'ndvi_mean',
      compareData: [
        { province: 'Chiang Mai', ndvi_mean: 0.6, green_area_pct: 70, green_area_km2: 100 },
        { province: 'Atlantis', ndvi_mean: 0.1, green_area_pct: 5, green_area_km2: 1 },
      ],
    });
    const cells = flat(lastCall()[0]);
    expect(cells).toContain('เชียงใหม่');          // mapped
    expect(cells.filter((c) => c === 'Atlantis').length).toBeGreaterThanOrEqual(2); // EN + fallback TH
  });
});

describe('exportRecommendCsv', () => {
  it('ไม่ทำอะไรถ้าไม่มี recommendData', () => {
    exportRecommendCsv({ recommendData: null });
    expect(downloadCsv).not.toHaveBeenCalled();
  });

  it('ใส่ top_locations + พันธุ์ไม้ลง CSV', () => {
    exportRecommendCsv({
      selectedProvinceEN: 'Tak',
      recommendData: {
        weights: { ndvi: 0.4, lst: 0.3, population: 0.3 },
        top_locations: [{ lat: 16.5, lng: 99.1, score: 0.8 }],
        recommended_species: {
          region: 'ตะวันตก',
          species: [{ name_th: 'ประดู่ป่า', scientific: 'Pterocarpus macrocarpus',
                      height_m: '15–25', purpose: 'ฟื้นฟูป่า', traits: ['ทนแล้ง'], reason: 'x' }],
        },
      },
    });
    const cells = flat(lastCall()[0]);
    expect(cells).toContain('ประดู่ป่า');
    expect(cells).toContain(16.5);                  // top location lat
    expect(lastCall()[1]).toBe('recommend_Tak_20260101_0000.csv');
  });

  // D6: หัวไฟล์ต้องไม่เรียกฟีเจอร์นี้ว่า AI (เป็นสูตรถ่วงน้ำหนัก)
  it('หัวไฟล์เป็น "Planting recommendation" ไม่มีคำว่า AI', () => {
    exportRecommendCsv({
      selectedProvinceEN: 'Tak',
      recommendData: { weights: { ndvi: 0.35, lst: 0.25, population: 0.25 }, top_locations: [] },
    });
    expect(lastCall()[0][0]).toEqual(['Planting recommendation', 'Tak', '']);
    expect(flat(lastCall()[0]).join(' ')).not.toMatch(/\bAI\b/);
  });
});

// B3: แท็บ "ข้อมูล" แสดงค่าต่อหัวเขตเมืองเป็นค่าหลัก + ค่าทั้งจังหวัดเป็นค่ากำกับ
// (StatsTab: toFixed(1)) — CSV ต้องมีทั้งสองค่า ติดป้ายขอบเขต และเป็นตัวเลขเดียวกับจอ
describe('exportStatsCsv — m²/คน ตรงกับหน้าจอ', () => {
  const ndviStats = { ndvi_mean: 0.31, green_area_pct: 30, green_area_km2: 470,
    green_area_m2_per_person: 87.83, population: 5350000 };
  const rowOf = (rows, label) => rows.find((r) => r[0] === label);

  it('เขียนทั้งค่าเขตเมืองและทั้งจังหวัด ทศนิยม 2 ตำแหน่ง ปัดแล้วเท่ากับที่จอแสดง', () => {
    const urbanStats = { m2_per_person_urban: 32.57 };
    exportStatsCsv({ selectedProvince: 'กรุงเทพมหานคร', selectedProvinceEN: 'Bangkok Metropolis',
      ndviStats, urbanStats });
    const rows = lastCall()[0];

    const urban = rowOf(rows, 'Green Area m²/คน (เขตเมือง)');
    const province = rowOf(rows, 'Green Area m²/คน (ทั้งจังหวัด)');
    expect(urban?.[1]).toBe(32.57);
    expect(province?.[1]).toBe(87.83);
    // ค่าที่จอแสดง: ต่อหัวประชากร (เขตเมือง) 32.6 m² · ทั้งจังหวัด 87.8 m²
    expect(urban[1].toFixed(1)).toBe(urbanStats.m2_per_person_urban.toFixed(1));
    expect(province[1].toFixed(1)).toBe(ndviStats.green_area_m2_per_person.toFixed(1));
    // ไม่เหลือแถวที่ไม่บอกขอบเขต
    expect(rowOf(rows, 'Green Area m²/คน')).toBeUndefined();
  });

  it('ไม่มีค่าเขตเมือง → ไม่มีแถวเขตเมือง แต่ยังมีค่าทั้งจังหวัด (เหมือนจอที่ถอยไปใช้ทั้งจังหวัด)', () => {
    exportStatsCsv({ selectedProvinceEN: 'Bangkok Metropolis', ndviStats,
      urbanStats: { m2_per_person_urban: null } });
    const rows = lastCall()[0];
    expect(rowOf(rows, 'Green Area m²/คน (เขตเมือง)')).toBeUndefined();
    expect(rowOf(rows, 'Green Area m²/คน (ทั้งจังหวัด)')?.[1]).toBe(87.83);
  });
});

describe('exportTrendCsv', () => {
  const base = {
    selectedProvince: 'ตาก', selectedProvinceEN: 'Tak', trendMetric: 'lst_mean', trendMonth: 9,
    selectedDistrict: 'แม่สอด', selectedDistrictEN: 'MaeSot',
    trendData: [33, 33.2, 33.5, 34, 34.4].map((lst_mean, i) => ({ year: 2018 + i, lst_mean })),
    trendTest: { results: { lst_mean: { trend: 'increasing', p_value: 0.0274, n: 5 } }, missing: {}, excluded: [] },
    trendForecast: { lst_mean: { r2: 1, points: [{ x: 2023, value: 34.7, lo: 34.1, hi: 35.3 }] } },
  };

  it('มีพื้นที่ ช่วงเวลา หน่วย ผลทดสอบ คอลัมน์อุณหภูมิ และค่าที่คาดไว้', () => {
    exportTrendCsv(base);
    const [rows, filename] = lastCall();
    expect(rows).toContainEqual(['อำเภอ', 'แม่สอด']);
    expect(rows).toContainEqual(['ช่วงเวลา', 'เฉพาะเดือนกันยายน']);
    expect(rows).toContainEqual(['Metric', 'อุณหภูมิผิวพื้น (°C)']);
    expect(rows).toContainEqual(['สรุปแนวโน้ม', expect.stringContaining('เพิ่มขึ้นชัดเจนทางสถิติ')]);
    expect(rows).toContainEqual(['ค่า p (Mann-Kendall)', 0.0274]);
    expect(rows).toContainEqual(['ปี', 'อุณหภูมิผิวพื้น °C', 'หมายเหตุ']);
    expect(rows).toContainEqual([2022, 34.4, '']);
    expect(rows).toContainEqual([2023, 34.7, 34.1, 35.3]);
    expect(rows).toContainEqual(['หมายเหตุ', 'คิดจากแนวโน้มเส้นตรงในช่วงปีที่เลือก']);
    expect(filename).toBe('trend_Tak_MaeSot_month9_20260101_0000.csv');
  });

  it('ข้อควรระวังของค่าที่คาดไว้ลงไฟล์ด้วย ไม่ใช่มีแค่บนจอ', () => {
    exportTrendCsv({ ...base, trendTest: { results: { lst_mean: { trend: 'no trend', p_value: 0.4, n: 5 } }, missing: {}, excluded: [] } });
    expect(lastCall()[0]).toContainEqual(['หมายเหตุ', 'ผลทดสอบยังไม่ชัดเจน ค่าที่คาดไว้จึงเป็นเพียงแนวทาง']);
  });

  it('รายปีของ NDVI ยังมีคอลัมน์เดิมครบ และปีที่ไม่มีค่าบอกเหตุผล', () => {
    exportTrendCsv({ selectedProvince: 'ตาก', selectedProvinceEN: 'Tak', trendMetric: 'ndvi_mean',
      trendData: [{ year: 2021, ndvi_mean: 0.4, green_area_pct: 50 }], trendGaps: [{ year: 2020, reason: 'empty' }] });
    const [rows, filename] = lastCall();
    expect(rows[0]).toEqual(['แนวโน้มรายปี', 'ตาก']);
    expect(rows).toContainEqual(['ปี', 'NDVI Mean', 'พื้นที่สีเขียว %', 'หมายเหตุ']);
    expect(rows).toContainEqual([2020, '', '', 'ไม่มีข้อมูล']);
    expect(rows).toContainEqual([2021, 0.4, 50, '']);
    expect(filename).toBe('trend_Tak_20260101_0000.csv');
  });
});
