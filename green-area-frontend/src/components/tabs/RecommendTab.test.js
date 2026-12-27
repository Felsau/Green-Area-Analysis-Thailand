import { expect, test, vi } from 'vitest';
import { useState } from 'react';
import { act, fireEvent, render, screen } from '@testing-library/react';
import RecommendTab from './RecommendTab';
import { DEFAULT_WEIGHTS } from '../../hooks/useRecommendData';

const handlers = {
  onFetchRecommend: () => {}, onToggleRecommend: () => {}, onClearRecommend: () => {},
  setRecommendYear: () => {}, setRecommendWeights: () => {},
  onLoadPlantings: () => {}, onSavePlanting: () => {}, onRemovePlanting: () => {}, onPlantingDraft: () => {},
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

describe('บันทึกการปลูก', () => {
  const SPOTS = [pt({}), pt({ lat: 13.81234567, lng: 100.61 })];
  // ฟอร์มที่กรอกค้างอยู่กับหน้าแม่ (usePlantingRecords) ไม่ใช่ในแท็บ
  const Host = ({ data, shown = true, ...over }) => {
    const [plantingDraft, onPlantingDraft] = useState(null);
    return shown ? <Tab data={{ plantingDraft, ...data }} onPlantingDraft={onPlantingDraft} {...over} /> : null;
  };
  const tab = (props) => <Host {...props} />;
  const Tab = ({ data, ...over }) => (
    <RecommendTab
      data={{
        selectedProvince: 'กรุงเทพมหานคร', selectedProvinceEN: 'Bangkok Metropolis', recommendLoading: false,
        recommendData: { weights: W, top_locations: SPOTS, recommended_species: { species: [{ name_th: 'พะยูง' }] } },
        recommendScope: { province: 'Bangkok Metropolis', district: 'Bang Kapi', year: 2025 },
        recommendVisible: true, recommendYear: 2026, recommendWeights: DEFAULT_WEIGHTS, plantingRecords: [], plantingTotal: 0, ...data,
      }}
      handlers={{ ...handlers, ...over }}
    />
  );
  const open = (n) => fireEvent.click(screen.getByRole('button', { name: `บันทึกการปลูก จุดที่ ${n}` }));
  const type = (label, value) => fireEvent.change(screen.getByLabelText(label), { target: { value } });
  const press = () => act(async () => { fireEvent.click(screen.getByRole('button', { name: 'บันทึก' })); });
  const fill = () => { type('พันธุ์ไม้ที่ปลูก', 'พะยูง'); type('จำนวนต้น', '50'); type('อายุต้นไม้ (ปี)', '1'); };

  test('ทุกจุดมีปุ่ม และลิงก์ Google Maps ยังใช้ได้โดยไม่มีปุ่มซ้อนอยู่ข้างใน', () => {
    render(tab());
    expect(screen.getAllByRole('button', { name: /^บันทึกการปลูก จุดที่/ })).toHaveLength(2);
    const links = screen.getAllByRole('link');
    expect(links.map(a => a.getAttribute('href'))).toEqual([
      'https://www.google.com/maps?q=13.7,100.5', 'https://www.google.com/maps?q=13.81234567,100.61']);
    links.forEach(a => expect(a.querySelector('button, form')).toBeNull());
  });

  test('ฟอร์มเปิดใต้จุดที่กด ย้ายจุดแล้วพิกัดเปลี่ยนตาม แต่ไม่ต้องกรอกอย่างอื่นใหม่', () => {
    render(tab());
    open(1);
    expect(screen.getByRole('form', { name: 'บันทึกการปลูก จุดที่ 1' })).toHaveFocus();
    fill();
    open(2);
    const form = screen.getByRole('form', { name: 'บันทึกการปลูก จุดที่ 2' });
    expect(form.parentElement).toContainElement(screen.getAllByRole('link')[1]);
    expect(screen.getByLabelText('ละติจูด')).toHaveValue('13.812346');
    expect(screen.getByLabelText('พันธุ์ไม้ที่ปลูก')).toHaveValue('พะยูง');
    fireEvent.click(screen.getByRole('button', { name: 'ยกเลิก' }));
    expect(screen.queryByRole('form')).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'บันทึกการปลูก จุดที่ 2' })).toHaveFocus();
  });

  test('ส่งจุดและขอบเขตของผลวิเคราะห์จริง ไม่ใช่ปีหรืออำเภอที่เลือกอยู่ตอนนี้ แล้วปิดฟอร์ม', async () => {
    const onSavePlanting = vi.fn(async () => ({ ok: true }));
    render(tab({ onSavePlanting, data: { selectedDistrictEN: 'Bang Khae' } }));
    open(2);
    fill();
    type('ลองจิจูด', '100.62');
    await press();
    expect(onSavePlanting).toHaveBeenCalledWith({
      province: 'Bangkok Metropolis', district: 'Bang Kapi', recommendation_year: 2025,
      spot: { lat: 13.81234567, lng: 100.61 }, location: { lat: 13.812346, lng: 100.62 },
      species: 'พะยูง', quantity: 50, planting_date: null, tree_age: 1,
    });
    expect(screen.queryByRole('form')).not.toBeInTheDocument();
  });

  test('บันทึกไม่สำเร็จ → ฟอร์มยังอยู่พร้อมสิ่งที่กรอกและเหตุผล', async () => {
    render(tab({ onSavePlanting: async () => ({ ok: false, message: 'ตำแหน่งอยู่นอกจังหวัด' }) }));
    open(1);
    fill();
    await press();
    expect(screen.getByRole('alert')).toHaveTextContent('ตำแหน่งอยู่นอกจังหวัด');
    expect(screen.getByLabelText('พันธุ์ไม้ที่ปลูก')).toHaveValue('พะยูง');
    expect(screen.getByLabelText('จำนวนต้น')).toHaveValue('50');
  });

  test('สลับไปแท็บอื่นแล้วกลับมา → ที่กรอกค้างไว้ยังอยู่ และไม่ดึงโฟกัส', () => {
    const { rerender } = render(tab());
    open(2);
    fill();
    rerender(tab({ shown: false }));
    expect(screen.queryByRole('form')).not.toBeInTheDocument();
    rerender(tab());
    expect(screen.getByRole('form', { name: 'บันทึกการปลูก จุดที่ 2' })).not.toHaveFocus();
    expect(screen.getByLabelText('พันธุ์ไม้ที่ปลูก')).toHaveValue('พะยูง');
    expect(screen.getByLabelText('จำนวนต้น')).toHaveValue('50');
  });

  test('วิเคราะห์ใหม่: จุดเดิมยังอยู่ ฟอร์มยังเปิด · จุดเดิมหายไป ที่กรอกไว้ตามไปจุดถัดไป', () => {
    const result = (...spots) => ({
      recommendData: { weights: W, top_locations: spots, recommended_species: null } });
    const { rerender } = render(tab());
    open(2);
    fill();
    rerender(tab({ data: result(pt({ lat: 13.9 }), pt({}), { ...SPOTS[1] }) }));
    expect(screen.getByRole('form', { name: 'บันทึกการปลูก จุดที่ 3' })).toBeInTheDocument();
    rerender(tab({ data: result(pt({ lat: 13.9 })) }));
    expect(screen.queryByRole('form')).not.toBeInTheDocument();
    open(1);
    expect(screen.getByLabelText('พันธุ์ไม้ที่ปลูก')).toHaveValue('พะยูง');
    expect(screen.getByLabelText('ละติจูด')).toHaveValue('13.9');
  });

  test('เปลี่ยนจังหวัด → ฟอร์มของจังหวัดใหม่เริ่มว่าง ไม่เอาของจังหวัดเดิมมาใส่', () => {
    const { rerender } = render(tab());
    open(1);
    fill();
    rerender(tab({ data: {
      selectedProvince: 'น่าน', selectedProvinceEN: 'Nan',
      recommendScope: { province: 'Nan', district: null, year: 2025 },
      recommendData: { weights: W, top_locations: [pt({})] },
    } }));
    expect(screen.queryByRole('form')).not.toBeInTheDocument();
    open(1);
    expect(screen.getByLabelText('พันธุ์ไม้ที่ปลูก')).toHaveValue('');
  });

  test('ผลวิเคราะห์ของจังหวัดก่อนหน้ายังค้างอยู่ → บันทึกไม่ได้ และบอกว่าเป็นของจังหวัดไหน', () => {
    render(tab({ data: { selectedProvince: 'น่าน', selectedProvinceEN: 'Nan' } }));
    expect(screen.queryByRole('button', { name: /^บันทึกการปลูก/ })).not.toBeInTheDocument();
    expect(screen.getByText('จุดชุดนี้เป็นของกรุงเทพมหานคร กดวิเคราะห์ใหม่เพื่อดูจุดของน่าน')).toBeInTheDocument();
  });

  test('เห็นประวัติการปลูกตั้งแต่ยังไม่ได้วิเคราะห์ และไม่ติดไปกับไฟล์ที่ส่งออก', () => {
    const onLoadPlantings = vi.fn();
    render(tab({ onLoadPlantings, data: { recommendData: null, recommendScope: null } }));
    expect(onLoadPlantings).toHaveBeenCalledWith('Bangkok Metropolis');
    const history = screen.getByRole('region', { name: 'ประวัติการปลูก' });
    expect(document.getElementById('export-recommend')).not.toContainElement(history);
  });
});
