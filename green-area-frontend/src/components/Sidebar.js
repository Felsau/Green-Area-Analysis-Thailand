import { useEffect, useRef } from 'react';
import OverviewPanel from './tabs/OverviewPanel';
import StatsTab     from './tabs/StatsTab';
import TrendTab     from './tabs/TrendTab';
import CompareTab   from './tabs/CompareTab';
import RecommendTab from './tabs/RecommendTab';
import CoolingTab   from './tabs/CoolingTab';
import ProvinceSearch from './ProvinceSearch';
import ErrorBoundary from './ErrorBoundary';
import { loadErrorLabel } from './ui/LoadErrorNote';
import { AVAILABLE_YEARS, yearLabel } from '../constants';

const TABS = [
  { id: 'stats',     label: 'ข้อมูล' },
  { id: 'trend',     label: 'แนวโน้ม' },
  { id: 'cooling',   label: 'ความเย็น' },
  { id: 'compare',   label: 'เปรียบเทียบ' },
  { id: 'recommend', label: 'แนะนำจุดปลูก' },
];

export default function Sidebar({ data, handlers }) {
  const {
    selectedProvince, selectedDistrict,
    sidebarTab,
    ndviStats, districtNdviStats, ndviLoading, districtNdviLoading, lstStats, districtLstStats,
    loadError, districtLoadError,
    districtsLoading,
    provinceList, ndviCache, selectedYear,
  } = data;
  const { onReset, setSidebarTab, onSelectProvince, setSelectedYear } = handlers;

  // มือถือเลื่อนทั้งแผงเป็นชิ้นเดียว (.side ใน sidebar.css) จึงต้องพากลับมาต้นหน้าเอง
  // จอกว้าง .side ไม่เลื่อน สองอันนี้จึงไม่มีผล
  const searchBar = useRef(null);
  const tabBar = useRef(null);
  const panel = useRef(null);
  // เปลี่ยนพื้นที่ → บนสุด ให้เห็นชื่อพื้นที่ใหม่
  useEffect(() => {
    searchBar.current.parentElement.scrollTop = 0;
  }, [selectedProvince, selectedDistrict]);
  // เปลี่ยนแท็บตอนที่เลื่อนลงไปแล้ว → ต้นเนื้อหาใต้แถบแท็บ แถบแท็บจึงไม่ขยับหนีนิ้ว
  useEffect(() => {
    if (!tabBar.current) return;
    const side = searchBar.current.parentElement;
    side.scrollTop = Math.min(side.scrollTop, panel.current.offsetTop - tabBar.current.offsetHeight);
  }, [sidebarTab]);

  const hasProvince = !!selectedProvince;
  const dataReady   = !!(ndviStats || districtNdviStats);
  const isLoading   = ndviLoading || districtNdviLoading;

  // โหลดไม่สำเร็จต้องไม่ขึ้นว่า "ยังไม่มีข้อมูล" เพราะจะอ่านได้ว่าพื้นที่นี้ไม่มีค่า
  const statusState = isLoading ? 'loading'
                    : (loadError || districtLoadError) ? 'error'
                    : dataReady ? 'ready' : 'empty';
  const statusLabel = {
    loading: 'กำลังโหลดข้อมูล',
    error:   loadErrorLabel(dataReady || lstStats || districtLstStats),
    ready:   'โหลดข้อมูลแล้ว',
    empty:   'ยังไม่มีข้อมูล',
  }[statusState];

  return (
    <>
      <div className="psearch-bar" ref={searchBar}>
        <ProvinceSearch
          provinces={provinceList}
          onSelect={onSelectProvince}
          ndviCache={ndviCache}
        />
      </div>

      {hasProvince ? (
        <>
          <nav className="tabs" role="tablist" ref={tabBar}>
            {TABS.map(t => (
              <button
                key={t.id}
                id={`tab-${t.id}`}
                className="tab"
                role="tab"
                data-active={sidebarTab === t.id}
                aria-selected={sidebarTab === t.id}
                aria-controls="sidebar-tabpanel"
                onClick={() => setSidebarTab(t.id)}
              >
                {t.label}
              </button>
            ))}
          </nav>

          <div className="context">
            <div className="context__crumb">
              {selectedDistrict ? 'จังหวัด / อำเภอ' : 'จังหวัด'}
            </div>
            <div className="context__title">{selectedProvince}</div>
            {selectedDistrict && <div className="context__sub">{selectedDistrict}</div>}
            <div className="context__status">
              <span className="status-dot" data-state={statusState}>{statusLabel}</span>
              {districtsLoading && <span className="helper">โหลดอำเภอ…</span>}
              {/* The year lives here, not only on the country overview: every
                  number below is computed for it, and without a control in this
                  scope you'd have to leave the province to change year. */}
              <label className="context__year">
                ปีข้อมูล
                <select
                  className="field"
                  value={selectedYear}
                  onChange={e => setSelectedYear(Number(e.target.value))}
                  aria-label="ปีของข้อมูลที่แสดง"
                >
                  {AVAILABLE_YEARS.map(y => <option key={y} value={y}>{yearLabel(y)}</option>)}
                </select>
              </label>
            </div>
          </div>

          <div className="panel" ref={panel}>
            <div
              className="panel__inner"
              id="sidebar-tabpanel"
              role="tabpanel"
              aria-labelledby={`tab-${sidebarTab}`}
              tabIndex={0}
            >
              <ErrorBoundary resetKey={`${selectedProvince}:${selectedDistrict}:${sidebarTab}`}>
                {sidebarTab === 'stats'     && <StatsTab     data={data} handlers={handlers} />}
                {sidebarTab === 'trend'     && <TrendTab     data={data} handlers={handlers} />}
                {sidebarTab === 'cooling'   && <CoolingTab   data={data} handlers={handlers} />}
                {sidebarTab === 'compare'   && <CompareTab   data={data} handlers={handlers} />}
                {sidebarTab === 'recommend' && <RecommendTab data={data} handlers={handlers} />}
              </ErrorBoundary>
            </div>
          </div>

          <div className="panel__footer">
            <button className="btn--text" onClick={onReset}>
              ← ดูภาพรวมประเทศ
            </button>
          </div>
        </>
      ) : (
        <>
          <div className="context">
            <div className="context__crumb">ประเทศไทย</div>
            <div className="context__title">ดัชนีพื้นที่สีเขียว</div>
            <div className="context__status">
              <span className="helper">คลิกจังหวัดบนแผนที่เพื่อดูข้อมูลเชิงลึก</span>
            </div>
          </div>
          <div className="panel">
            <div className="panel__inner">
              <ErrorBoundary resetKey="overview">
                <OverviewPanel data={data} handlers={handlers} />
              </ErrorBoundary>
            </div>
          </div>
        </>
      )}
    </>
  );
}
