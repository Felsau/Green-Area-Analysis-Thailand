import { afterEach, describe, expect, it, vi } from 'vitest';

// The user test runs 5-7 Jan 2027. CURRENT_YEAR is read once when constants.js loads,
// so load it fresh under a fake clock.
const loadConstantsOn = async (iso) => {
  vi.useFakeTimers();
  vi.setSystemTime(new Date(iso));
  vi.resetModules();
  return import('./constants');
};

afterEach(() => vi.useRealTimers());

describe('default year during the user test', () => {
  it('opens on the last full year, not the unfinished calendar year', async () => {
    const c = await loadConstantsOn('2027-01-05T09:00:00+07:00');
    expect(c.CURRENT_YEAR).toBe(2027);
    expect(c.LATEST_FULL_YEAR).toBe(2026);
  });

  it('keeps the current year selectable but says it is incomplete', async () => {
    const c = await loadConstantsOn('2027-01-05T09:00:00+07:00');
    expect(c.AVAILABLE_YEARS).toContain(2027);
    expect(c.yearLabel(2027)).toBe('2027 (ยังไม่ครบปี)');
    expect(c.yearLabel(2025)).toBe('2025');
  });

  it('still offers 2021, which the user-test tasks compare with 2025', async () => {
    const c = await loadConstantsOn('2027-01-05T09:00:00+07:00');
    expect(c.AVAILABLE_YEARS).toEqual([2021, 2022, 2023, 2024, 2025, 2026, 2027]);
  });
});
