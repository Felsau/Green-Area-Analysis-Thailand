// กราฟแนวโน้ม: เส้นทึบ = ค่าจริง จุดเทาเดี่ยว = ค่าที่ภาพยังไม่ครบ เส้นประ + แถบสีจาง = ค่าที่คาดไว้กับช่วง 95%
import { ComposedChart, Area, Line, XAxis, YAxis, Tooltip, ResponsiveContainer } from 'recharts';
import { TREND_METRICS, forecastRange, formatTrendValue, trendAxis } from '../../../utils/trendResult';

export function TrendTooltip({ active, payload, metric }) {
  const row = active && payload?.[0]?.payload;
  if (!row) return null;
  const range = row.band && forecastRange(metric, { lo: row.band[0], hi: row.band[1] });
  return (
    <div style={{ background: 'var(--surface)', color: 'var(--ink-1)', border: '1px solid var(--rule-2)', borderRadius: 3, fontSize: 12, padding: '4px 8px' }}>
      <div>ปี {row.year}</div>
      {(row.value ?? row.partial) != null && (
        <div>{TREND_METRICS[metric].label} {formatTrendValue(metric, row.value ?? row.partial)}{row.partial != null && ' (ภาพยังไม่ครบ)'}</div>
      )}
      {row.predicted && (
        <>
          <div>คาดการณ์ {formatTrendValue(metric, row.forecast)}</div>
          {range && <div>ช่วงที่น่าจะเป็น (95%) {range}</div>}
        </>
      )}
    </div>
  );
}

export default function TrendChart({ rows, metric }) {
  // เขียวเข้มของปุ่ม (#1f6f43) จมไปกับพื้นมืด สีนี้เห็นชัดทั้งสองธีม · ใช้ตัวแปรสีของธีมไม่ได้ ไฟล์ PNG อ่านไม่ออก
  const color = metric === 'lst_mean' ? '#c2571a' : '#2b8a57';
  const { domain, ticks } = trendAxis(rows, metric);
  // แกนตัดแถบสีจางที่ล้นกรอบ แต่จุดที่ค่าใกล้ขอบ (เช่น 98%) ต้องเห็นเต็มวง · เส้นรอบจุดไม่เป็นเส้นประตามเส้นคาดการณ์
  const dot = { r: 3, fill: '#fff', stroke: color, strokeWidth: 1.5, strokeDasharray: 'none', clipDot: false };
  return (
    <div style={{ border: '1px solid var(--rule)', background: 'var(--surface)', padding: '8px 4px 0' }}>
      <ResponsiveContainer width="100%" height={180}>
        <ComposedChart data={rows} margin={{ top: 6, right: 8, left: -22, bottom: 0 }}>
          {/* แกนปีเป็นตัวเลข เว้นระยะตามจริงเมื่อเลือกปีไม่ติดกัน ไม่งั้นความชันหลอกตา */}
          <XAxis
            dataKey="year" type="number" domain={['dataMin', 'dataMax']} ticks={rows.map(r => r.year)}
            padding={{ left: 14, right: 14 }}
            tick={{ fill: '#6b736d', fontSize: 10 }} axisLine={{ stroke: '#cdd1ca' }} tickLine={false}
          />
          <YAxis
            domain={domain} ticks={ticks} allowDataOverflow
            tick={{ fill: '#6b736d', fontSize: 10 }}
            axisLine={false} tickLine={false}
          />
          <Tooltip content={<TrendTooltip metric={metric} />} />
          <Area
            type="monotone" dataKey="band"
            stroke="none" fill={color} fillOpacity={0.10}
            activeDot={false} legendType="none"
          />
          <Line
            type="monotone" dataKey="value" connectNulls
            stroke={color} strokeWidth={1.75}
            dot={dot}
            activeDot={{ r: 4.5, fill: color }}
          />
          <Line
            type="monotone" dataKey="forecast"
            stroke={color} strokeWidth={1.5} strokeDasharray="5 4"
            dot={{ ...dot, r: 2.5, stroke: '#6b736d', strokeWidth: 1.25 }}
            activeDot={{ r: 4, fill: '#6b736d' }}
          />
          <Line
            dataKey="partial" stroke="none"
            dot={{ ...dot, r: 3.5, stroke: '#6b736d' }}
            activeDot={{ r: 4.5, fill: '#6b736d' }}
          />
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  );
}
