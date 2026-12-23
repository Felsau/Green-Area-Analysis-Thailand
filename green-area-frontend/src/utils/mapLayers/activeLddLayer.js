// แปลง LDD ฉบับที่เปิดใช้ แทนภาพ Dynamic World ในชั้น "ที่ดิน"
import { GeoJsonLayer } from '@deck.gl/layers';
import { mainClass } from '../activeLdd';

const OUTLINE_ZOOM = 13;   // ซูมไกลกว่านี้เส้นขอบแปลงจะทับสีจนอ่านไม่ออก

export const activeLddLayers = ({ activeLdd, zoom = 6 }) => {
  if (!activeLdd) return [];
  const colours = Object.fromEntries(activeLdd.legend.map(({ code, color }) =>
    [code, [0, 2, 4].map(i => parseInt(color.slice(i, i + 2), 16)).concat(205)]));
  return [new GeoJsonLayer({
    id: `active-ldd-${activeLdd.snapshot_id}-${activeLdd.scope || 'province'}`,
    data: activeLdd.features,
    filled: true,
    stroked: zoom >= OUTLINE_ZOOM,
    // ไม่รับเมาส์ → คลิกเลือกอำเภอและชี้ดูชื่อยังทำงานเหมือนตอนเป็นภาพ
    pickable: false,
    getFillColor: f => colours[mainClass(f.properties)] || [100, 100, 100, 180],
    getLineColor: [255, 255, 255, 150],
    getLineWidth: 0.6,
    lineWidthUnits: 'pixels',
  })];
};
