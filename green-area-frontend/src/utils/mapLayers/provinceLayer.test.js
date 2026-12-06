import { describe, it, expect, vi } from 'vitest';
import { provinceLayers } from './provinceLayer';

const feature = { properties: { name: 'Bangkok' } };
const baseCtx = (over = {}) => ({
  thailandData: { type: 'FeatureCollection', features: [feature] },
  ndviCache: { Bangkok: 0.31 },
  selectedProvinceEN: null,
  showingDistricts: false,
  selectProvince: vi.fn(),
  setTooltip: vi.fn(),
  rasterActive: false,
  timelapseMetric: null,
  drawActive: false,
  satelliteBase: false,
  sufficiencyByProvince: null,
  ...over,
});

describe('provinceLayers', () => {
  it('draws a flat map (no 3D columns)', () => {
    const [layer] = provinceLayers(baseCtx());
    expect(layer.props.extruded).toBe(false);
  });

  it('puts the 3-30-300 level in the tooltip when the map is coloured by it', () => {
    const ctx = baseCtx({ sufficiencyByProvince: { Bangkok: { canopy_pct: 22.2, access_pct: 82.5 } } });
    const [layer] = provinceLayers(ctx);
    layer.props.onHover({ object: feature, x: 1, y: 2 });
    expect(ctx.setTooltip).toHaveBeenCalledWith(expect.objectContaining({
      ndvi: 0.31, sufficiency: 'ยังไม่ถึงเกณฑ์ข้อใด',
    }));
  });

  it('leaves the level out when the map is coloured by NDVI', () => {
    const ctx = baseCtx();
    const [layer] = provinceLayers(ctx);
    layer.props.onHover({ object: feature, x: 1, y: 2 });
    expect(ctx.setTooltip.mock.calls[0][0]).not.toHaveProperty('sufficiency');
  });
});
