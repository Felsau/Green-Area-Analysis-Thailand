import { expect, test } from 'vitest';
import { render, screen } from '@testing-library/react';
import RecommendTab from './RecommendTab';
import { DEFAULT_WEIGHTS } from '../../hooks/useRecommendData';

const handlers = {
  onFetchRecommend: () => {}, onToggleRecommend: () => {}, onClearRecommend: () => {},
  setRecommendYear: () => {}, setRecommendWeights: () => {},
};
const W = { ndvi: 0.4, lst: 0.3, population: 0.3 };
const pt = (extra) => ({ lat: 13.7, lng: 100.5, score: 0.8, ...extra });
const renderTab = (recommendData) => render(
  <RecommendTab
    data={{
      selectedProvince: 'กรุงเทพมหานคร', selectedProvinceEN: 'Bangkok Metropolis',
      recommendData: { weights: W, ...recommendData }, recommendLoading: false, recommendVisible: true,
      recommendYear: 2026, recommendWeights: DEFAULT_WEIGHTS,
    }}
    handlers={handlers}
  />,
);

test('says which spots were left out, from which map, and the land use of each spot', () => {
  renderTab({
    ldd_filter: { source: 'ldd', edition_year: 2566 },
    top_locations: [pt({ ldd: { code: 'A405', name_th: 'ไม้ยืนต้น', rule: 'neutral', edition_year: 2566 } })],
  });
  expect(screen.getByText('การใช้ที่ดิน: ไม้ยืนต้น')).toBeInTheDocument();
  expect(screen.getByText(/ตัดจุดที่ไม่เหมาะจะปลูกออกให้แล้ว.*กรมพัฒนาที่ดิน ปี 2566$/)).toBeInTheDocument();
});

test('a spot the official map says nothing about shows the satellite land use, and says so', () => {
  renderTab({
    ldd_filter: { source: 'ldd', edition_year: 2566 },
    top_locations: [pt({ landuse: { code: 'U', name_th: 'ชุมชน' }, ldd: { code: null, name_th: null, rule: 'neutral', edition_year: 2566 } })],
  });
  expect(screen.getByText('การใช้ที่ดิน: ชุมชน (ดูจากภาพดาวเทียม)')).toBeInTheDocument();
});

test('never shows a bare land-use code', () => {
  renderTab({ top_locations: [pt({ ldd: { code: 'A405/A411', name_th: null, rule: 'neutral', edition_year: 2566 } })] });
  expect(screen.queryByText(/A405/)).not.toBeInTheDocument();
});

test('adds the prefer tag', () => {
  renderTab({ top_locations: [pt({ ldd: { code: 'M1', name_th: 'ที่ว่าง', rule: 'prefer', edition_year: 2566 } })] });
  expect(screen.getByText('การใช้ที่ดิน: ที่ว่าง (ที่ว่างหรือที่ร้าง เหมาะจะปลูก)')).toBeInTheDocument();
});

test('keeps the satellite rendering when ldd is absent', () => {
  renderTab({ top_locations: [pt({ landuse: { code: 'F', name_th: 'ป่าไม้' } })] });
  expect(screen.getByText('การใช้ที่ดิน: ป่าไม้')).toBeInTheDocument();
  expect(screen.queryByText(/กรมพัฒนาที่ดิน/)).not.toBeInTheDocument();
});

test.each([[true, 1], [false, 0]])('says points outside the province were removed only when they were (%s)', (dropped, count) => {
  renderTab({ ldd_filter: { source: 'ldd', edition_year: 2566, outside_dropped: dropped }, top_locations: [pt({})] });
  expect(screen.queryAllByText(/รวมถึงจุดที่เลยเขตจังหวัดออกไป/)).toHaveLength(count);
});
