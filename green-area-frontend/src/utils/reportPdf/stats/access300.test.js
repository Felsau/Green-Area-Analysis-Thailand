import { access300Sections } from './access300';

// D10: ข้อความเกณฑ์ 300 ม. ในรายงาน PDF ต้องตรงกับเว็บหลัง D9
// (ระยะเส้นตรงถึงต้นไม้ ใช้แทนระยะถึงพื้นที่สีเขียวสาธารณะ) และหัวข้อส่วนต้องคงเดิม
const ctx = {
  access300Resp: {
    population_total: 1000, population_within: 800, pct_within: 80,
    distance_m: 300, worldpop_year: 2020,
  },
};

test('ส่วน Access300 ใช้ถ้อยคำระยะถึงต้นไม้ และคงหัวข้อเดิม', () => {
  const [sec] = access300Sections(ctx);
  expect(sec.html).toContain('การเข้าถึงพื้นที่สีเขียว (ระยะ 300 ม.)');
  expect(sec.html).toContain('ระยะเส้นตรง 300 ม.');
  expect(sec.html).toContain('ระบบใช้ระยะถึงต้นไม้แทนระยะถึงพื้นที่สีเขียวสาธารณะตามต้นฉบับ');
  expect(sec.html).toContain('ไม่ใช่ระยะทางเดินจริงบนถนน');
  // "มัก" เพราะสวนที่ไม่มีพิกเซลต้นไม้ในระยะ ให้ผลกลับกันได้
  expect(sec.html).toContain('จึงมักสูงกว่าการวัดระยะถึงสวนสาธารณะ');
  expect(sec.html).not.toMatch(/ระยะเดิน 300|ต้นไม้\/พื้นที่สีเขียว|upper bound|พืชพรรณ" ทุกชนิด/);
});

test('ไม่มีข้อมูลประชากร → ไม่มีส่วน Access300', () => {
  expect(access300Sections({ access300Resp: null })).toEqual([]);
});
