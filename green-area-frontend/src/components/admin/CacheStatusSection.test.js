import { beforeEach, describe, expect, it, vi } from 'vitest';
import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import CacheStatusSection from './CacheStatusSection';

const fetchWithRetry = vi.fn();
vi.mock('../../utils/fetchRetry', () => ({
  fetchWithRetry: (...args) => fetchWithRetry(...args),
}));

const jsonRes = (body, ok = true, status = 200) => ({ ok, status, json: async () => body });

const row = (level, key, label, status, extra = {}) => ({
  level, key, label, status, table: key, cache_version: status === 'missing' ? null : 3,
  cached_at: status === 'missing' ? null : '2026-12-01T00:00:00Z',
  warm_path: `/${key}/Bangkok%20Metropolis?year=2025`, ...extra,
});

const STATUS = (rows) => ({
  province: 'Bangkok Metropolis', district: null, year: 2025,
  districts: [{ name: 'NongChok', name_th: 'หนองจอก' }], rows,
});

beforeEach(() => fetchWithRetry.mockReset());

const pickBangkok = async () => {
  await userEvent.selectOptions(screen.getByLabelText('จังหวัด'), 'Bangkok Metropolis');
};

describe('CacheStatusSection — ความพร้อมของข้อมูล', () => {
  it('asks the admin endpoint for the chosen place and year and shows each status as a fact', async () => {
    fetchWithRetry.mockResolvedValueOnce(jsonRes(STATUS([
      row('province', 'ndvi_annual', 'NDVI รายปี', 'ready'),
      row('province', 'recommend', 'จุดแนะนำปลูก', 'stale'),
      row('province', 'lst_annual', 'LST รายปี', 'missing'),
    ])));
    render(<CacheStatusSection />);
    await pickBangkok();
    expect(await screen.findByText('พร้อม 1 จาก 3 รายการ')).toBeInTheDocument();
    const url = fetchWithRetry.mock.calls[0][0];
    expect(url).toContain('/admin/cache-status?province=Bangkok+Metropolis&year=');
    expect(screen.getByText('มีแต่เป็นรุ่นเก่า จะคำนวณใหม่')).toBeInTheDocument();
    expect(screen.getByText('ยังไม่มี')).toBeInTheDocument();
    // a ready row offers nothing to do
    const readyRow = screen.getByText('NDVI รายปี').closest('tr');
    expect(within(readyRow).queryByRole('button')).not.toBeInTheDocument();
  });

  it('lists the province districts after the first check and re-checks with the district', async () => {
    fetchWithRetry.mockResolvedValue(jsonRes(STATUS([row('province', 'ndvi_annual', 'NDVI รายปี', 'ready')])));
    render(<CacheStatusSection />);
    await pickBangkok();
    await screen.findByText('พร้อม 1 จาก 1 รายการ');
    await userEvent.selectOptions(screen.getByLabelText('อำเภอ'), 'NongChok');
    await waitFor(() => expect(fetchWithRetry.mock.calls.at(-1)[0]).toContain('district=NongChok'));
  });

  it('"คำนวณตอนนี้" calls the same endpoint a user would, then checks again', async () => {
    const stale = row('district', 'recommend', 'จุดแนะนำปลูก', 'stale',
      { warm_path: '/recommend/Bangkok%20Metropolis/districts/NongChok?year=2025' });
    fetchWithRetry
      .mockResolvedValueOnce(jsonRes(STATUS([stale])))
      .mockResolvedValueOnce(jsonRes({}))                                   // warm call
      .mockResolvedValueOnce(jsonRes(STATUS([{ ...stale, status: 'ready' }])));
    render(<CacheStatusSection />);
    await pickBangkok();
    await userEvent.click(await screen.findByRole('button', { name: 'คำนวณ จุดแนะนำปลูก ระดับอำเภอ' }));
    expect(await screen.findByText('พร้อม 1 จาก 1 รายการ')).toBeInTheDocument();
    expect(fetchWithRetry.mock.calls[1][0]).toMatch(/\/recommend\/Bangkok%20Metropolis\/districts\/NongChok\?year=2025$/);
  });

  it('shows the backend message when a computation fails', async () => {
    fetchWithRetry
      .mockResolvedValueOnce(jsonRes(STATUS([row('province', 'lst_annual', 'LST รายปี', 'missing')])))
      .mockResolvedValueOnce(jsonRes({ detail: 'GEE ไม่ตอบ' }, false, 502))
      .mockResolvedValueOnce(jsonRes(STATUS([row('province', 'lst_annual', 'LST รายปี', 'missing')])));
    render(<CacheStatusSection />);
    await pickBangkok();
    await userEvent.click(await screen.findByRole('button', { name: /คำนวณ LST รายปี/ }));
    expect(await screen.findByText('GEE ไม่ตอบ')).toBeInTheDocument();
  });
});
