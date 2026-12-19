import { render, screen, fireEvent, within } from '@testing-library/react';
import { vi } from 'vitest';
import FullRankingTable, { resetFullRankingMemory } from './FullRankingTable';
import { sortFilterRanking } from '../../../utils/rankingRows';

const data = [
  { province: 'Bangkok Metropolis', rank: 1, m2_per_person_urban: 8.4, green_share_in_urban_pct: 20.1, ndvi_mean_urban: 0.31, population_urban: 5500000 },
  { province: 'Nonthaburi', rank: 2, m2_per_person_urban: 12.5, green_share_in_urban_pct: null, ndvi_mean_urban: 0.35, population_urban: 900000 },
  { province: 'Mae Hong Son', rank: 3, m2_per_person_urban: 412.7, green_share_in_urban_pct: 61.0, ndvi_mean_urban: 0.62, population_urban: 20000 },
];

beforeEach(() => resetFullRankingMemory());

const bodyRows = () => screen.getAllByRole('row').slice(1);
const renderTable = (props = {}) => render(
  <FullRankingTable rankingData={data} year={2025} totalProvinces={77} {...props} />);

test('collapsed by default, opens to every province with its values', () => {
  renderTable();
  expect(screen.queryByRole('table')).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole('button', { name: 'ดูอันดับทั้งหมด 3 จังหวัด' }));
  expect(bodyRows()).toHaveLength(3);
  const bkk = within(bodyRows()[0]);
  expect(bkk.getByText('กรุงเทพมหานคร')).toBeInTheDocument();
  expect(bkk.getByText('8.4')).toBeInTheDocument();
  // scope, year and coverage are stated next to the table, not only in the panel above
  expect(screen.getByText('ปี 2025 คิดเฉพาะเขตเมืองของแต่ละจังหวัด มีข้อมูล 3 จาก 77 จังหวัด')).toBeInTheDocument();
  // missing value shows a dash, never 0
  expect(within(bodyRows()[1]).getAllByText('—')).toHaveLength(1);
});

test('no verdict column: no pass/fail or above/below words', () => {
  renderTable();
  fireEvent.click(screen.getByRole('button', { name: /ดูอันดับทั้งหมด/ }));
  expect(screen.queryByText(/ผ่าน/)).not.toBeInTheDocument();
  expect(screen.queryByText(/^(สูงกว่า|ต่ำกว่า)$/)).not.toBeInTheDocument();
});

test('search filters by Thai or English name', () => {
  renderTable();
  fireEvent.click(screen.getByRole('button', { name: /ดูอันดับทั้งหมด/ }));
  fireEvent.change(screen.getByLabelText('ค้นชื่อจังหวัด'), { target: { value: 'นนท' } });
  expect(bodyRows()).toHaveLength(1);
  fireEvent.change(screen.getByLabelText('ค้นชื่อจังหวัด'), { target: { value: 'mae hong' } });
  expect(within(bodyRows()[0]).getByText('แม่ฮ่องสอน')).toBeInTheDocument();
  fireEvent.change(screen.getByLabelText('ค้นชื่อจังหวัด'), { target: { value: 'zzz' } });
  expect(screen.getByText('ไม่พบจังหวัดที่ค้น')).toBeInTheDocument();
});

test('clicking a header sorts, clicking again reverses', () => {
  renderTable();
  fireEvent.click(screen.getByRole('button', { name: /ดูอันดับทั้งหมด/ }));
  fireEvent.click(screen.getByRole('button', { name: 'NDVI ในเมือง' }));
  expect(within(bodyRows()[0]).getByText('0.310')).toBeInTheDocument();
  fireEvent.click(screen.getByRole('button', { name: /NDVI ในเมือง/ }));
  expect(within(bodyRows()[0]).getByText('0.620')).toBeInTheDocument();
});

test('sortFilterRanking keeps nulls last in both directions', () => {
  const asc = sortFilterRanking(data, { key: 'green_share_in_urban_pct', dir: 'asc' });
  const desc = sortFilterRanking(data, { key: 'green_share_in_urban_pct', dir: 'desc' });
  expect(asc.map((r) => r.province).at(-1)).toBe('Nonthaburi');
  expect(desc.map((r) => r.province).at(-1)).toBe('Nonthaburi');
  expect(desc[0].province).toBe('Mae Hong Son');
});

test('clicking a province name opens that province', () => {
  const onSelectProvince = vi.fn();
  renderTable({ onSelectProvince });
  fireEvent.click(screen.getByRole('button', { name: /ดูอันดับทั้งหมด/ }));
  fireEvent.click(screen.getByRole('button', { name: 'นนทบุรี' }));
  expect(onSelectProvince).toHaveBeenCalledWith('Nonthaburi');
});

test('remembers open, search and sort after the panel is unmounted and shown again', () => {
  // opening a province unmounts the overview; "← ดูภาพรวมประเทศ" mounts it again
  const first = renderTable();
  fireEvent.click(screen.getByRole('button', { name: /ดูอันดับทั้งหมด/ }));
  fireEvent.click(screen.getByRole('button', { name: /m²\/คน/ }));
  fireEvent.click(screen.getByRole('button', { name: /m²\/คน/ }));
  fireEvent.change(screen.getByLabelText('ค้นชื่อจังหวัด'), { target: { value: 'n' } });
  first.unmount();
  renderTable();
  expect(screen.getByRole('table')).toBeInTheDocument();
  expect(screen.getByLabelText('ค้นชื่อจังหวัด')).toHaveValue('n');
  expect(screen.getByRole('columnheader', { name: /m²\/คน/ })).toHaveAttribute('aria-sort', 'descending');
});
