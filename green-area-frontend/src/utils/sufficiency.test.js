import { describe, it, expect } from 'vitest';
import {
  SUFFICIENCY_LEVELS, SUFFICIENCY_LEGS, legStatus, sufficiencyLevel, countByLevel,
  legCoverage, legSummary, getSufficiencyRgba, pearson, spearman, joinPopulationLst,
} from './sufficiency';

describe('3-30-300 sufficiency levels', () => {
  it('has one level per possible number of legs met', () => {
    expect(SUFFICIENCY_LEVELS.map(l => l.met)).toEqual([0, 1, 2]);
    expect(SUFFICIENCY_LEGS.map(l => l.id)).toEqual(['canopy', 'access']);
    expect(SUFFICIENCY_LEGS[0].target).toBe(30);
  });

  it('counts a leg as met at exactly its target and ignores missing values', () => {
    expect(legStatus({ canopy_pct: 30, access_pct: 100 })).toEqual(
      { met: 2, known: 2, legs: { canopy: true, access: true } });
    expect(legStatus({ canopy_pct: 29.9, access_pct: 82.5 })).toEqual(
      { met: 0, known: 2, legs: { canopy: false, access: false } });
    expect(legStatus({ canopy_pct: 41, access_pct: null })).toEqual(
      { met: 1, known: 1, legs: { canopy: true, access: null } });
    expect(legStatus({ canopy_pct: NaN })).toEqual(
      { met: 0, known: 0, legs: { canopy: null, access: null } });
  });

  it('maps legs met to a level, and no data to null', () => {
    expect(sufficiencyLevel({ canopy_pct: 50, access_pct: 100 }).id).toBe('met-2');
    expect(sufficiencyLevel({ canopy_pct: 50, access_pct: 90 }).id).toBe('met-1');
    expect(sufficiencyLevel({ canopy_pct: 10 }).id).toBe('met-0');
    expect(sufficiencyLevel({})).toBeNull();
    expect(sufficiencyLevel(null)).toBeNull();
  });

  it('counts provinces per level and reports partial and missing data separately', () => {
    const rows = [
      { canopy_pct: 22.2, access_pct: 82.5 },
      { canopy_pct: 45 },
      { canopy_pct: 31, access_pct: 100 },
      { canopy_pct: null, access_pct: null },
    ];
    expect(countByLevel(rows)).toEqual({
      counts: { 'met-0': 1, 'met-1': 1, 'met-2': 1 }, noData: 1, partial: 1,
    });
    expect(legCoverage(rows)).toEqual({ canopy: 3, access: 2 });
  });

  it('uses the level colour on the map and grey when there is no data', () => {
    expect(getSufficiencyRgba({ canopy_pct: 10 }, 200)).toEqual([0x99, 0xf6, 0xe4, 200]);
    expect(getSufficiencyRgba({}, 100)).toEqual([225, 228, 222, 100]);
  });

  it('summarises the measured range of each leg next to the pass count', () => {
    const s = legSummary([
      { canopy_pct: 10, access_pct: 99.5 },
      { canopy_pct: 40, access_pct: 73.1 },
      { canopy_pct: 30, access_pct: null },
      { canopy_pct: 20, access_pct: 92.1 },
    ]);
    expect(s.canopy).toEqual({ n: 4, passed: 2, min: 10, median: 25, max: 40 });
    // เส้น 100% ตามตัวกฎ: ยังไม่มีจังหวัดใดถึง แต่ยังเห็นค่าจริง
    expect(s.access).toEqual({ n: 3, passed: 0, min: 73.1, median: 92.1, max: 99.5 });
    expect(legSummary([]).access).toEqual({ n: 0, passed: 0, min: null, median: null, max: null });
  });
});

describe('correlation', () => {
  it('pearson is 1 / -1 for perfect lines and null for too few or constant values', () => {
    expect(pearson([1, 2, 3, 4], [2, 4, 6, 8])).toBeCloseTo(1);
    expect(pearson([1, 2, 3, 4], [8, 6, 4, 2])).toBeCloseTo(-1);
    expect(pearson([1, 2], [1, 2])).toBeNull();
    expect(pearson([1, 1, 1], [1, 2, 3])).toBeNull();
  });

  it('spearman uses ranks, so a monotonic curve is 1 and ties are averaged', () => {
    expect(spearman([1, 2, 3, 4], [1, 10, 100, 1000])).toBeCloseTo(1);
    expect(spearman([1, 2, 2, 3], [1, 2, 2, 3])).toBeCloseTo(1);
  });
});

describe('joinPopulationLst', () => {
  it('joins on province and year, computes density, and drops incomplete rows', () => {
    const rows = [
      { province: 'A', population_urban: 1000, urban_area_km2: 10, m2_per_person_urban: 5 },
      { province: 'B', population_urban: 1000, urban_area_km2: 0 },
      { province: 'C', population_urban: 500, urban_area_km2: 5 },
      { province: 'D', population_urban: null, urban_area_km2: 5 },
    ];
    const lst = { A: { 2025: 35.5 }, B: { 2025: 30 }, C: { 2024: 31 }, D: { 2025: 33 } };
    expect(joinPopulationLst(rows, lst, 2025)).toEqual([
      { province: 'A', density: 100, lst: 35.5, m2: 5 },
    ]);
  });
});
