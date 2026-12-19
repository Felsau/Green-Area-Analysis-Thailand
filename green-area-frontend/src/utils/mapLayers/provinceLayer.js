// Province choropleth — flat GeoJsonLayer + click/hover handlers.
// ตอน time-lapse LST (timelapseMetric='lst') ค่าใน ndviCache เป็น °C —
// สลับสเกลสีให้ตรง metric
// แผนที่แบน (ไม่มีแท่ง 3D) โดยตั้งใจ: แท่งที่มีแสงเงาทำให้สีเพี้ยนจากคำอธิบายสัญลักษณ์
// บังจังหวัดเล็ก และความสูงไม่มีคำอธิบายบนหน้าจอ (ทดสอบแบบผู้ใช้ 6 ธ.ค. 2569)
import { GeoJsonLayer } from '@deck.gl/layers';
import { PROVINCE_TH } from '../../constants';
import { getNdviRgba, getLstRgba } from '../../colorUtils';
import { getSufficiencyRgba, sufficiencyLevel } from '../sufficiency';

export const provinceLayers = (ctx) => {
  const {
    thailandData, ndviCache, selectedProvinceEN, showingDistricts,
    selectProvince, setTooltip, rasterActive, timelapseMetric, drawActive,
    satelliteBase, sufficiencyByProvince,
  } = ctx;
  if (!thailandData) return [];

  const isLst = timelapseMetric === 'lst';
  // ระบายตามระดับเกณฑ์ 3-30-300 (utils/sufficiency.js) — ไม่ใช้ตอน time-lapse
  // เพราะ time-lapse เล่นค่ารายปีของ NDVI/LST ทับอยู่
  const isSufficiency = !timelapseMetric && !!sufficiencyByProvince;

  return [
    new GeoJsonLayer({
      id: 'thailand-provinces',
      data: thailandData,
      extruded: false,
      getFillColor: (f) => {
        // raster overlay: transparent fill so the pixel data underneath stays clean.
        // The layer is kept (not dropped) so clicks/hover still pick provinces.
        if (rasterActive) return [0, 0, 0, 0];
        if (showingDistricts) {
          return f.properties.name === selectedProvinceEN
            ? [26, 115, 232, 30] : [200, 230, 200, 20];
        }
        // บนภาพถ่ายดาวเทียม fill เป็นแค่ "สีย้อม" ให้ยังอ่านระดับ NDVI/LST ได้
        // แต่ยังเห็นเรือนยอด/สิ่งปลูกสร้างจริงทะลุขึ้นมา
        const alpha = satelliteBase ? 115 : 200;
        if (f.properties.name === selectedProvinceEN) return [26, 115, 232, satelliteBase ? 130 : 230];
        if (isSufficiency) return getSufficiencyRgba(sufficiencyByProvince[f.properties.name], alpha);
        const v = ndviCache[f.properties.name];
        return isLst ? getLstRgba(v, alpha) : getNdviRgba(v, alpha);
      },
      getLineColor: (f) => {
        // เส้นเขียวเข้มจมหายไปกับภาพถ่าย → ใช้เส้นขาวแบบเดียวกับตอนมี raster ทับ
        if (satelliteBase && !rasterActive) {
          return f.properties.name === selectedProvinceEN
            ? [26, 115, 232, 230] : [255, 255, 255, 150];
        }
        if (rasterActive) {
          // subtle outline for context over the (light) raster basemap
          return f.properties.name === selectedProvinceEN
            ? [26, 115, 232, 200] : [80, 80, 80, 90];
        }
        if (showingDistricts) {
          return f.properties.name === selectedProvinceEN
            ? [26, 115, 232, 180] : [42, 74, 42, 30];
        }
        return [42, 74, 42, 160];
      },
      lineWidthMinPixels: 1,
      // draw mode → ปิด picking เพื่อให้คลิกบนแผนที่ปักหมุดแทนการเลือกจังหวัด
      pickable: !drawActive,
      // don't repaint a highlight over the raster on hover
      autoHighlight: !showingDistricts && !rasterActive && !drawActive,
      highlightColor: [26, 115, 232, 80],
      onClick: ({ object }) => {
        if (!object) return;
        selectProvince(object.properties.name);
      },
      onHover: ({ object, x, y }) => {
        if (showingDistricts) { setTooltip(null); return; }
        if (!object) { setTooltip(null); return; }
        const v = ndviCache[object.properties.name];
        setTooltip({
          x, y,
          nameTH: PROVINCE_TH[object.properties.name] || object.properties.name,
          nameEN: object.properties.name,
          ...(isLst ? { lst: v } : { ndvi: v }),
          // แผนที่ระบายตามระดับ 3-30-300 → บอกระดับในกล่องด้วย ไม่งั้นสีกับตัวเลขบอกคนละเรื่อง
          ...(isSufficiency
            ? { sufficiency: sufficiencyLevel(sufficiencyByProvince[object.properties.name])?.label ?? 'ยังไม่มีข้อมูล' }
            : {}),
        });
      },
      updateTriggers: {
        getFillColor: [ndviCache, selectedProvinceEN, showingDistricts, rasterActive, isLst, satelliteBase, isSufficiency, sufficiencyByProvince],
        getLineColor: [selectedProvinceEN, showingDistricts, rasterActive, satelliteBase],
      },
    }),
  ];
};
