// FR-18 (เกณฑ์ "300" ของ 3-30-300) — % ประชากรในระยะเส้นตรง 300 ม. จากต้นไม้ (ใช้แทนระยะถึงพื้นที่สีเขียวสาธารณะ)
import { fmt, fmtInt } from '../helpers';
import { COLOR, sectionTitle, table, note } from '../components';

export const access300Sections = (ctx) => {
  const { access300Resp } = ctx;
  if (!(access300Resp && access300Resp.population_total != null
        && access300Resp.population_total > 0)) return [];

  const a = access300Resp;
  let html = '<div class="no-split" style="page-break-inside:avoid;break-inside:avoid;">';
  html += sectionTitle(
    `การเข้าถึงพื้นที่สีเขียว (ระยะ ${fmt(a.distance_m, 0)} ม.)`,
    { color: COLOR.greenDeep }
  );
  html += note(
    `เกณฑ์ "300" ของมาตรฐาน 3-30-300 — สัดส่วนประชากรที่อยู่ในระยะเส้นตรง ${fmt(a.distance_m, 0)} ม. ` +
    `จากต้นไม้ที่ใกล้ที่สุด (ESA WorldCover class 10 = Tree cover) ` +
    `ระบบใช้ระยะถึงต้นไม้แทนระยะถึงพื้นที่สีเขียวสาธารณะตามต้นฉบับ ` +
    `คำนวณจากระยะทางตรง (straight-line) ไม่ใช่ระยะทางเดินจริงบนถนน ` +
    `— ยังไม่แยกว่าเป็นพื้นที่สาธารณะที่เข้าถึงได้หรือไม่ (ดูข้อจำกัดด้านล่าง)`
  );

  const rows = [
    ['ประชากรทั้งหมด', fmtInt(a.population_total), `WorldPop ${a.worldpop_year}`],
    [`ประชากรในระยะ ${fmt(a.distance_m, 0)} ม.`, fmtInt(a.population_within),
     a.pct_within != null ? `${fmt(a.pct_within, 1)}% ของทั้งหมด` : '—'],
  ];
  html += table(['ตัวชี้วัด', 'ค่า', 'หมายเหตุ'], rows,
    { firstColWidth: 200, keepTogether: true });

  html += note(
    `* วัดระยะถึงต้นไม้ (ESA WorldCover class 10) ไม่ใช่พืชพรรณทุกชนิด ` +
    `และไม่ใช่เฉพาะสวนสาธารณะที่คนทั่วไปเข้าใช้ได้ ` +
    `— สัดส่วนนี้จึงมักสูงกว่าการวัดระยะถึงสวนสาธารณะ ` +
    `การวิเคราะห์ที่แม่นยำกว่านี้ต้องใช้ระยะทางบนโครงข่ายถนนและข้อมูลพื้นที่สาธารณะจริง ซึ่งระบบรุ่นนี้ยังไม่มี`
  );
  html += '</div>';

  return [{ label: 'Access300', html }];
};
