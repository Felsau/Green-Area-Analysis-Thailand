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
import PublishedAnalysisAvailability from './PublishedAnalysisAvailability';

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

  const hasProvince = !!selectedProvince;
  const published=data.landuseSource==='published';
  const dataReady   = published?!!data.landuseData:!!(ndviStats || districtNdviStats);
  const isLoading   = published?data.landuseLoading:ndviLoading || districtNdviLoading;

  // โหลดไม่สำเร็จต้องไม่ขึ้นว่า "ยังไม่มีข้อมูล" เพราะจะอ่านได้ว่าพื้นที่นี้ไม่มีค่า
  // ตอนดูไฟล์ที่อัปโหลดไม่ได้แสดงค่าของจังหวัด ข้อผิดพลาดของมันบอกในการ์ดการใช้ที่ดินอยู่แล้ว
  const statusState = isLoading ? 'loading'
                    : !published && (loadError || districtLoadError) ? 'error'
                    : dataReady ? 'ready' : 'empty';
  const statusLabel = (published ? {
    loading: 'กำลังเปิดไฟล์',
    ready:   'กำลังดูไฟล์ที่อัปโหลด',
    empty:   'ยังไม่ได้เปิดไฟล์',
  } : {
    loading: 'กำลังโหลดข้อมูล',
    error:   loadErrorLabel(dataReady || lstStats || districtLstStats),
    ready:   'โหลดข้อมูลแล้ว',
    empty:   'ยังไม่มีข้อมูล',
  })[statusState];

  return (
    <>
      <div className="psearch-bar">
        <ProvinceSearch
          provinces={provinceList}
          onSelect={onSelectProvince}
          ndviCache={published?{}:ndviCache}
        />
      </div>

      {hasProvince ? (
        <>
          <nav className="tabs" role="tablist">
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
              {!published&&<label className="context__year">
                ปีข้อมูล
                <select
                  className="field"
                  value={selectedYear}
                  onChange={e => setSelectedYear(Number(e.target.value))}
                  aria-label="ปีของข้อมูลที่แสดง"
                >
                  {AVAILABLE_YEARS.map(y => <option key={y} value={y}>{yearLabel(y)}</option>)}
                </select>
              </label>}
              {published&&data.landuseData&&<span>ไฟล์ปี ค.ศ. {data.landuseYear}</span>}
            </div>
          </div>

          <div className="panel">
            <div
              className="panel__inner"
              id="sidebar-tabpanel"
              role="tabpanel"
              aria-labelledby={`tab-${sidebarTab}`}
              tabIndex={0}
            >
              <ErrorBoundary resetKey={`${selectedProvince}:${selectedDistrict}:${sidebarTab}`}>
                {published&&sidebarTab!=='stats'?<>
                  <PublishedAnalysisAvailability bundle={data.landuseData} kind="landuse" feature={sidebarTab}/>
                  <button className="btn btn--sm" onClick={()=>setSidebarTab('stats')}>เลือกปีของไฟล์</button>{' '}
                  <button className="btn btn--sm" onClick={()=>handlers.setLanduseSource('dynamic_world')}>กลับไปแผนที่ปกติ</button>
                </>:<>
                  {sidebarTab === 'stats'     && <StatsTab     data={data} handlers={handlers} />}
                  {sidebarTab === 'trend'     && <TrendTab     data={data} handlers={handlers} />}
                  {sidebarTab === 'cooling'   && <CoolingTab   data={data} handlers={handlers} />}
                  {sidebarTab === 'compare'   && <CompareTab   data={data} handlers={handlers} />}
                  {sidebarTab === 'recommend' && <RecommendTab data={data} handlers={handlers} />}
                </>}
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
            <div className="context__crumb">{published?'ไฟล์การใช้ที่ดินที่อัปโหลด':'ประเทศไทย'}</div>
            <div className="context__title">{published?'ยังไม่ได้เลือกจังหวัด':'ดัชนีพื้นที่สีเขียว'}</div>
            <div className="context__status">
              <span className="helper">{published?'ค้นหาจังหวัดที่ต้องการดูไฟล์ หรือกลับไปแผนที่ปกติ':'คลิกจังหวัดบนแผนที่เพื่อดูข้อมูลเชิงลึก'}</span>
            </div>
          </div>
          <div className="panel">
            <div className="panel__inner">
              <ErrorBoundary resetKey={`overview:${published}`}>
                {published?<>
                  <PublishedAnalysisAvailability kind="landuse" feature="ranking"/>
                  <button className="btn btn--sm" onClick={()=>handlers.setLanduseSource('dynamic_world')}>กลับไปแผนที่ปกติ</button>
                </>:<OverviewPanel data={data} handlers={handlers} />}
              </ErrorBoundary>
            </div>
          </div>
        </>
      )}
    </>
  );
}
