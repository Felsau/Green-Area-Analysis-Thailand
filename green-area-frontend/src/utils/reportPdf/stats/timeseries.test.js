import { CURRENT_YEAR, LATEST_FULL_YEAR } from '../../../constants';
import { timeseriesSections } from './timeseries';

// กราฟย้อนหลังในรายงานจบที่ปีของรายงาน · เคยเตือนว่าเป็น "ปีบางส่วน" ทุกครั้ง
// แม้ปีนั้นจบไปแล้ว ซึ่งเป็นปีที่หน้าเว็บเปิดมาเป็นค่าเริ่มต้น
const htmlEndingIn = (year) => timeseriesSections({
  timeseriesResp: {
    start_year: year - 1, end_year: year, years_with_data: 2, years_in_range: 2,
    data: [year - 1, year].map((y) => ({ year: y, ndvi_mean: 0.4 })), summary: {},
  },
})[0].html;

test('จบที่ปีที่ครบแล้ว → ไม่เตือนว่าเป็นข้อมูลปีบางส่วน', () => {
  const html = htmlEndingIn(LATEST_FULL_YEAR);
  expect(html).toContain(`แนวโน้มย้อนหลัง ${LATEST_FULL_YEAR - 1}–${LATEST_FULL_YEAR}`);
  expect(html).not.toContain('บางส่วน');
});

test('จบที่ปีปัจจุบัน → ยังเตือนเหมือนเดิม', () => {
  expect(htmlEndingIn(CURRENT_YEAR)).toContain(`ใช้ปีปัจจุบัน (${CURRENT_YEAR}) เป็นข้อมูลปีบางส่วน`);
});
