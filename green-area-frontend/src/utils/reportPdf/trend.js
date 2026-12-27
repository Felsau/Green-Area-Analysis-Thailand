// buildTrendReport — แนวโน้มของจังหวัดหรืออำเภอเดียว ตัวชี้วัดเดียว (ทั้งปีหรือเดือนเดียวกันของทุกปี)
import { ts, esc } from './helpers';
import { COLOR, cover, sectionTitle, table, calloutBox, note } from './components';
import { renderSegmentsToPdf } from './layout';
import {
  describeTrend, forecastRange, formatTrendValue, trendArea, trendGapText, trendMetricName, trendPeriod, trendTitle,
} from '../trendResult';

export const buildTrendReport = async (data) => {
  const { selectedProvinceEN, selectedDistrictEN, trendData, trendMetric, trendMonth, trendGaps = [] } = data;
  const { verdict, change, notes, forecast, forecastNotes, unfinished } = describeTrend(data);
  const docTitle = `Trend Report — ${[selectedDistrictEN, selectedProvinceEN].filter(Boolean).join(', ')}`;
  const value = (v) => formatTrendValue(trendMetric, v);

  const sections = [];
  sections.push({
    label: 'Cover',
    html: cover({
      kicker: trendMonth ? 'SAME-MONTH TREND' : 'YEARLY TREND',
      heading: trendArea(data),
      subheading: `แนวโน้ม ${trendMetricName(trendMetric)} ${trendMonth ? trendPeriod(trendMonth) : 'รายปี'}`,
    }),
  });

  let h = sectionTitle('สรุปแนวโน้ม');
  h += calloutBox([verdict, change].filter(Boolean).map(esc).join('<br/>'), COLOR.primary);
  notes.forEach(n => { h += note(esc(n)); });

  h += sectionTitle(trendMonth ? trendTitle(trendMonth) : 'ข้อมูลรายปี');
  // พื้นที่สีเขียวมากับ NDVI ในคำตอบเดียวกัน รายงานรายปีจึงแสดงคู่กันเหมือนเดิม
  const keys = trendMetric === 'lst_mean' ? ['lst_mean'] : trendMonth ? ['ndvi_mean'] : ['ndvi_mean', 'green_area_pct'];
  h += table(
    ['ปี', ...keys.map(trendMetricName)],
    [...trendData, ...trendGaps].sort((a, b) => a.year - b.year).map(d => [
      unfinished.includes(d.year) ? `${d.year} (ภาพยังไม่ครบ)` : String(d.year),
      ...keys.map(k => (d.reason ? trendGapText(d.reason) : formatTrendValue(k, d[k]))),
    ])
  );

  if (forecast) {
    h += sectionTitle(`ค่าที่คาดไว้ ${trendMetricName(trendMetric)}`);
    h += table(['ปี', 'ค่าที่คาดไว้', 'ช่วงที่น่าจะเป็น (95%)'],
      forecast.points.map(p => [String(p.x), value(p.value), forecastRange(trendMetric, p) ?? '—']));
    ['คิดจากแนวโน้มเส้นตรงในช่วงปีที่เลือก', ...forecastNotes].forEach(n => { h += note(esc(n)); });
  }
  sections.push({ label: 'Trend Data', html: h });

  const slug = [selectedProvinceEN || 'province', selectedDistrictEN, trendMonth && `month${trendMonth}`].filter(Boolean).join('_');
  await renderSegmentsToPdf(sections, `trend_report_${slug}_${ts()}.pdf`, { docTitle });
};
