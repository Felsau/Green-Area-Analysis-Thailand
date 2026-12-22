import { describe, expect, it, vi, beforeEach } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import AdminModal from './AdminModal';
import { gisConfigured } from '../utils/gisClient';

// mock ชั้น fetch กลางของแอป — AdminModal → useAdmin → fetchWithRetry
const fetchWithRetry = vi.fn();
vi.mock('../utils/fetchRetry', () => ({
  fetchWithRetry: (...args) => fetchWithRetry(...args),
}));

// เปิด/ปิด GIS ในเทสต์โดยไม่ต้องตั้ง env ทั้งชุด
vi.mock('../utils/gisClient', () => ({ gisConfigured: vi.fn(() => true) }));

const jsonRes = (body, ok = true, status = 200) => ({
  ok, status, json: async () => body,
});

const USERS = [
  { id: 'admin-1', email: 'admin@example.com', display_name: 'แอดมิน',
    organization: 'เทศบาล', role: 'admin', role_label: 'ผู้ดูแลระบบ',
    created_at: '2026-01-01T00:00:00Z', is_me: true },
  { id: 'u-2', email: 'gis@example.com', display_name: 'เจ้าหน้าที่ภูมิสารสนเทศ',
    organization: null, role: 'user', role_label: 'ผู้ใช้ทั่วไป',
    created_at: '2026-02-01T00:00:00Z', is_me: false },
];

beforeEach(() => {
  fetchWithRetry.mockReset();
  fetchWithRetry.mockResolvedValue(jsonRes(USERS));
  gisConfigured.mockReturnValue(true);
});

const patches = () => fetchWithRetry.mock.calls.filter(([, o]) => o?.method === 'PATCH');
const optionTexts = (select) => [...select.options].map((o) => o.textContent);

describe('AdminModal — หน้าจัดการระบบ', () => {
  it('ปิดอยู่ = ไม่เรียก API และไม่เรนเดอร์อะไร', () => {
    const { container } = render(<AdminModal open={false} onClose={() => {}} />);
    expect(container).toBeEmptyDOMElement();
    expect(fetchWithRetry).not.toHaveBeenCalled();
  });

  it('เปิดแล้วโหลดรายชื่อผู้ใช้มาแสดง พร้อมป้าย "คุณ" ที่แถวของตัวเอง', async () => {
    render(<AdminModal open onClose={() => {}} />);
    expect(await screen.findByText('เจ้าหน้าที่ภูมิสารสนเทศ')).toBeInTheDocument();
    expect(screen.getByText('admin@example.com')).toBeInTheDocument();
    expect(screen.getByText('คุณ')).toBeInTheDocument();
  });

  it('เปลี่ยนบทบาทสำเร็จ → ยิง PATCH และขึ้นข้อความยืนยัน', async () => {
    const user = userEvent.setup();
    render(<AdminModal open onClose={() => {}} />);
    const select = await screen.findByLabelText('บทบาทของ เจ้าหน้าที่ภูมิสารสนเทศ');

    fetchWithRetry.mockResolvedValueOnce(jsonRes({ ...USERS[1], role: 'admin' }));
    await user.selectOptions(select, 'admin');
    await user.click(screen.getByRole('button', { name: 'ยืนยันเปลี่ยนบทบาท' }));

    await waitFor(() => {
      const [url, opts] = fetchWithRetry.mock.calls.at(-1);
      expect(url).toMatch(/\/admin\/users\/u-2\/role$/);
      expect(opts.method).toBe('PATCH');
      expect(JSON.parse(opts.body)).toEqual({ role: 'admin' });
    });
    expect(await screen.findByText(/เปลี่ยนบทบาทของ เจ้าหน้าที่ภูมิสารสนเทศ แล้ว/))
      .toBeInTheDocument();
  });

  it('backend ปฏิเสธ → แสดงเหตุผลจาก backend ตรง ๆ ไม่กลืนเป็นข้อความทั่วไป', async () => {
    const user = userEvent.setup();
    render(<AdminModal open onClose={() => {}} />);
    const select = await screen.findByLabelText('บทบาทของ แอดมิน');

    fetchWithRetry.mockResolvedValueOnce(
      jsonRes({ detail: 'ต้องเหลือผู้ดูแลระบบอย่างน้อย 1 คน' }, false, 400));
    await user.selectOptions(select, 'user');
    await user.click(screen.getByRole('button', { name: 'ยืนยันเปลี่ยนบทบาท' }));

    expect(await screen.findByText('ต้องเหลือผู้ดูแลระบบอย่างน้อย 1 คน')).toBeInTheDocument();
  });

  it('มีบทบาทให้เลือก 3 ค่า และ user คือ "ผู้ใช้ทั่วไป" ไม่ใช่เจ้าหน้าที่ GIS', async () => {
    render(<AdminModal open onClose={() => {}} />);
    const select = await screen.findByLabelText('บทบาทของ เจ้าหน้าที่ภูมิสารสนเทศ');
    expect(optionTexts(select)).toEqual(['ผู้ใช้ทั่วไป', 'เจ้าหน้าที่ GIS', 'ผู้ดูแลระบบ']);
    expect(select).toHaveDisplayValue('ผู้ใช้ทั่วไป');
  });

  it('เลือกบทบาทแล้วยังไม่ยิง API จนกว่าจะกดยืนยัน · ยกเลิกแล้วค่าเดิมกลับมา', async () => {
    const user = userEvent.setup();
    render(<AdminModal open onClose={() => {}} />);
    const select = await screen.findByLabelText('บทบาทของ เจ้าหน้าที่ภูมิสารสนเทศ');

    await user.selectOptions(select, 'gis_officer');
    expect(screen.getByText('เปลี่ยน เจ้าหน้าที่ภูมิสารสนเทศ เป็น เจ้าหน้าที่ GIS? ผลจะมีทันทีเมื่อเขาโหลดหน้าใหม่'))
      .toBeInTheDocument();
    expect(patches()).toHaveLength(0);

    await user.click(screen.getByRole('button', { name: 'ยกเลิก' }));
    expect(select).toHaveValue('user');
    expect(screen.queryByRole('button', { name: 'ยืนยันเปลี่ยนบทบาท' })).not.toBeInTheDocument();
    expect(patches()).toHaveLength(0);

    await user.selectOptions(select, 'gis_officer');
    fetchWithRetry.mockResolvedValueOnce(jsonRes({ ...USERS[1], role: 'gis_officer', role_label: 'เจ้าหน้าที่ GIS' }));
    await user.click(screen.getByRole('button', { name: 'ยืนยันเปลี่ยนบทบาท' }));
    await screen.findByText(/เปลี่ยนบทบาทของ เจ้าหน้าที่ภูมิสารสนเทศ แล้ว/);
    expect(patches()).toHaveLength(1);
    expect(JSON.parse(patches()[0][1].body)).toEqual({ role: 'gis_officer' });
    expect(select).toHaveValue('gis_officer');
  });

  it('เปลี่ยนไม่สำเร็จ → ช่องเลือกกลับเป็นบทบาทเดิม ไม่ค้างค่าที่ยังไม่ได้บันทึก', async () => {
    const user = userEvent.setup();
    render(<AdminModal open onClose={() => {}} />);
    const select = await screen.findByLabelText('บทบาทของ เจ้าหน้าที่ภูมิสารสนเทศ');
    await user.selectOptions(select, 'gis_officer');
    fetchWithRetry.mockResolvedValueOnce(jsonRes({ detail: 'เปลี่ยนบทบาทไม่สำเร็จ — ลองใหม่อีกครั้ง' }, false, 500));
    await user.click(screen.getByRole('button', { name: 'ยืนยันเปลี่ยนบทบาท' }));
    expect(await screen.findByText('เปลี่ยนบทบาทไม่สำเร็จ — ลองใหม่อีกครั้ง')).toBeInTheDocument();
    expect(select).toHaveValue('user');
  });

  it('ปิด GIS อยู่ → ไม่เสนอ "เจ้าหน้าที่ GIS" แต่คนที่เป็นอยู่แล้วยังแสดงถูกต้อง', async () => {
    gisConfigured.mockReturnValue(false);
    fetchWithRetry.mockResolvedValue(jsonRes([...USERS,
      { ...USERS[1], id: 'u-3', email: 'o@example.com', display_name: 'คนที่สาม', role: 'gis_officer', role_label: 'เจ้าหน้าที่ GIS' }]));
    render(<AdminModal open onClose={() => {}} />);
    expect(optionTexts(await screen.findByLabelText('บทบาทของ เจ้าหน้าที่ภูมิสารสนเทศ'))).toEqual(['ผู้ใช้ทั่วไป', 'ผู้ดูแลระบบ']);
    expect(screen.getByLabelText('บทบาทของ คนที่สาม')).toHaveDisplayValue('เจ้าหน้าที่ GIS');
    expect(screen.queryByText(/อัปโหลดและประมวลผลข้อมูล GIS/)).not.toBeInTheDocument();
  });

  it('ล้างแคชต้องกดยืนยันก่อน — กดปุ่มแรกยังไม่ยิง DELETE', async () => {
    const user = userEvent.setup();
    render(<AdminModal open onClose={() => {}} />);
    await screen.findByText('เจ้าหน้าที่ภูมิสารสนเทศ');

    await user.click(screen.getByRole('button', { name: 'ล้างข้อมูลที่จัดเก็บชั่วคราว' }));
    expect(fetchWithRetry.mock.calls.some(([, o]) => o?.method === 'DELETE')).toBe(false);

    fetchWithRetry.mockResolvedValueOnce(jsonRes({ message: '✅ Cache cleared' }));
    await user.click(screen.getByRole('button', { name: 'ยืนยัน' }));

    await waitFor(() => {
      const [url, opts] = fetchWithRetry.mock.calls.at(-1);
      expect(url).toMatch(/\/cache$/);
      expect(opts.method).toBe('DELETE');
    });
  });

  it('โหลดรายชื่อไม่สำเร็จ → แสดงข้อความผิดพลาด ไม่ค้างหน้าเปล่า', async () => {
    fetchWithRetry.mockResolvedValue(jsonRes({ detail: 'Unauthorized' }, false, 401));
    render(<AdminModal open onClose={() => {}} />);
    expect(await screen.findByText('Unauthorized')).toBeInTheDocument();
  });
});
