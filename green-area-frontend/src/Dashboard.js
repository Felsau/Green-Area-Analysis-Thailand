// The signed-in dashboard: map canvas, sidebar, overlays, drawing tools.
//
// Split out of App.js and loaded with React.lazy so the two screens that come
// *before* it (Landing, AuthGate) no longer drag deck.gl, maplibre, turf and
// every sidebar tab into the entry chunk — none of that renders until a
// visitor is signed in. App.js still owns auth, theme, the landing gate, the
// consent layer and the /thailand.json prefetch (so the fetch keeps starting
// while the landing page is up, not on dashboard mount), and passes them in.
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import DeckGL from '@deck.gl/react';
import { FlyToInterpolator } from '@deck.gl/core';
import Map from 'react-map-gl/maplibre';
import 'maplibre-gl/dist/maplibre-gl.css';

import * as turf from '@turf/turf';
import { MAP_STYLE, MAP_STYLE_DARK, MAP_STYLE_SATELLITE, INITIAL_VIEW_STATE, PROVINCE_TH, LATEST_FULL_YEAR } from './constants';
import { useNdviCache }    from './hooks/useNdviCache';
import { useProvinceData } from './hooks/useProvinceData';
import { useDistrictData } from './hooks/useDistrictData';
import { useTrendData }    from './hooks/useTrendData';
import { useCompareData }  from './hooks/useCompareData';
import { useRankingData }  from './hooks/useRankingData';
import { useSufficiencyData } from './hooks/useSufficiencyData';
import { useRecommendData } from './hooks/useRecommendData';
import { usePlantingRecords } from './hooks/usePlantingRecords';
import { useTimelapseData } from './hooks/useTimelapseData';
import { useCoolingData } from './hooks/useCoolingData';
import { useLanduseData } from './hooks/useLanduseData';
import { useCoverageCompute } from './hooks/useCoverageCompute';
import { useRasterOverlay } from './hooks/useRasterOverlay';
import { useSwipeCompare } from './hooks/useSwipeCompare';
import { useAreaTools }   from './hooks/useAreaTools';
import { useCanvasViewport } from './hooks/useCanvasViewport';
import { useMapView }        from './hooks/useMapView';
import { useMapLayers }      from './hooks/useMapLayers';
import {usePublishedGeoTiff} from './hooks/usePublishedGeoTiff';
import PublishedGeoTiffPanel from './components/PublishedGeoTiffPanel';
import {publishedGeoTiffLayers} from './utils/mapLayers/publishedGeoTiffLayer';
import {publishedLddLayers} from './utils/mapLayers/publishedLddLayer';
import {publishedSnapshotMatches} from './utils/publishedAnalysis';
import { gisConfigured } from './utils/gisClient';
import { useActiveLdd } from './hooks/useActiveLdd';
import Sidebar    from './components/Sidebar';
import AppHeader  from './components/AppHeader';
import MapTooltip from './components/MapTooltip';
import MapLegend  from './components/MapLegend';
import MapOverlayControls from './components/MapOverlayControls';
import TimelapsePlayer from './components/TimelapsePlayer';
import AboutModal from './components/AboutModal';
import DrawControl from './components/DrawControl';
import SavedAreasPanel from './components/SavedAreasPanel';
import AccountModal from './components/AccountModal';
import AdminModal from './components/AdminModal';

// Sidebar tab ids — whitelist for the ?tab= deep-link param (mirrors Sidebar TABS)
const TAB_IDS = ['stats', 'trend', 'cooling', 'compare', 'recommend'];

export default function Dashboard({
  thailandData, loading, theme, onToggleTheme, auth,
  onGoHome, onCookieSettings, onOpenPolicy, onOpenGis,
}) {
  const { viewState, setViewState, handleViewStateChange } = useMapView(INITIAL_VIEW_STATE);
  const [tooltip, setTooltip]           = useState(null);
  const [sidebarTab, setSidebarTab]     = useState('stats');
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [showAbout, setShowAbout]       = useState(false);
  const [showAccount, setShowAccount]   = useState(false);
  const [showAdmin, setShowAdmin]       = useState(false);

  // The year every scope-bound view reads: country ranking, province/district
  // panels, the NDVI/LST raster overlay and the draw tool. The analysis tabs
  // (trend, compare, cooling, land use, recommend) keep their own year — they
  // answer questions *about* years, so pinning them here would break them.
  const [selectedYear, setSelectedYear] = useState(LATEST_FULL_YEAR);

  // This component only mounts once signed in (see App.js), so the data hooks
  // never need to defer on an auth check of their own.
  const { ndviCache, setNdviCache } = useNdviCache();
  const province = useProvinceData({ setNdviCache });
  const district = useDistrictData();
  const trend    = useTrendData();
  const compare  = useCompareData();
  const ranking  = useRankingData(selectedYear);
  const sufficiency = useSufficiencyData();
  const recommend = useRecommendData();
  const planting = usePlantingRecords();
  const timelapse = useTimelapseData();
  const cooling = useCoolingData();
  const landuse = useLanduseData();
  // One atomic bundle drives map, legend and summary; reject scope/year mismatch
  // during the render itself, before asynchronous reset effects can run.
  const lddMode=landuse.landuseSource==='published';
  const publishedLdd = lddMode && !district.selectedDistrictEN
    &&publishedSnapshotMatches(landuse.landuseData,{province:province.selectedProvinceEN,data_year:landuse.landuseYear,month:0,product:'landuse'})?landuse.landuseData:null;
  const publishedFit=useRef(null);
  const lddSourceRef=useRef(landuse.landuseSource);lddSourceRef.current=landuse.landuseSource;
  useEffect(()=>{
    if(landuse.landuseSource!=='published'){publishedFit.current=null;return;}
    if(!publishedLdd || publishedFit.current===publishedLdd.snapshot_id)return;
    const [west,south,east,north]=turf.bbox(publishedLdd.geometry);
    publishedFit.current=publishedLdd.snapshot_id;
    setViewState(v=>({...v,longitude:(west+east)/2,latitude:(south+north)/2,
      zoom:Math.min(17,Math.max(5,Math.log2(360/Math.max(east-west,north-south,.0001))-2)),pitch:0,bearing:0}));
  },[publishedLdd,landuse.landuseSource,setViewState]);
  const coverage = useCoverageCompute();
  const raster = useRasterOverlay();
  const publishedGeo=usePublishedGeoTiff();
  const geoMode=publishedGeo.source==='published';
  const publishedMode=geoMode||lddMode;
  // เครื่องมือดูไฟล์ที่อัปโหลดเป็นงานของเจ้าหน้าที่ GIS · App ส่ง onOpenGis มาเฉพาะบัญชีที่มีสิทธิ์
  const gisTools=!!onOpenGis;
  const {setSource:setGeoSource}=publishedGeo,{setLanduseSource}=landuse;
  const closeUploads=useCallback(()=>{setGeoSource('legacy');if(lddMode)setLanduseSource('dynamic_world');},[setGeoSource,setLanduseSource,lddMode]);
  // สิทธิ์หายระหว่างที่ดูไฟล์อยู่ ปุ่มกลับจะหายไปด้วย จึงพากลับแผนที่ปกติให้เอง
  useEffect(()=>{if(!gisTools&&publishedMode)closeUploads();},[gisTools,publishedMode,closeUploads]);
  // เช็คซ้ำทุก 10 วินาทีได้ bundle ก้อนใหม่ของฉบับเดิม เลื่อนแผนที่เฉพาะเมื่อฉบับเปลี่ยน ไม่ดึงผู้ใช้กลับทุกรอบ
  const geoFit=useRef(null);
  useEffect(()=>{
    if(publishedGeo.source!=='published'){geoFit.current=null;return;}
    const b=publishedGeo.bundle?.raster?.bounds;if(!b||geoFit.current===publishedGeo.bundle.snapshot_id)return;
    geoFit.current=publishedGeo.bundle.snapshot_id;
    setViewState(v=>({...v,longitude:(b[0]+b[2])/2,latitude:(b[1]+b[3])/2,
      zoom:Math.min(17,Math.max(5,Math.log2(360/Math.max(b[2]-b[0],b[3]-b[1],.0001))-2)),pitch:0,bearing:0}));
  },[publishedGeo.bundle,publishedGeo.source,setViewState]);
  const swipe = useSwipeCompare();
  // LDD ฉบับที่เปิดใช้แทน Dynamic World เฉพาะชั้น "ที่ดิน" กับการ์ดสัดส่วน เครื่องมืออื่นทำงานตามเดิม
  const [landuseRequested, setLanduseRequested] = useState(false);
  const selectedDistrictFeature = useMemo(() => (district.selectedDistrictEN && district.districtsData?.features.find(
    f => f.properties.province === province.selectedProvinceEN && f.properties.name === district.selectedDistrictEN)) || null,
  [district.districtsData, district.selectedDistrictEN, province.selectedProvinceEN]);
  // ประวัติการปลูกเก็บชื่ออำเภอเป็นอังกฤษ แปลงเป็นไทยตอนแสดง
  const districtNames = useMemo(() => Object.fromEntries((district.districtsData?.features ?? [])
    .filter(f => f.properties.province === province.selectedProvinceEN)
    .map(f => [f.properties.name, f.properties.name_th])),
  [district.districtsData, province.selectedProvinceEN]);
  // รายการของจังหวัดก่อนหน้าต้องไม่ขึ้นใต้จังหวัดใหม่ แม้แต่ตอนที่ยังไม่เริ่มโหลด
  const plantingShown = planting.province === province.selectedProvinceEN;
  const landuseOnMap = !publishedMode && !swipe.active && raster.overlay === 'landuse';
  const activeLdd = useActiveLdd(province.selectedProvinceEN, selectedDistrictFeature,
    landuseOnMap || (landuseRequested && !publishedMode));
  const mapLdd = landuseOnMap ? activeLdd.view : null;
  // วาดพื้นที่เอง + บันทึกพื้นที่ — orchestration อยู่ใน useAreaTools
  const {
    draw, savedAreas, savedPanelOpen, setSavedPanelOpen,
    handleMapClick, resolveProvince, toggleSavedPanel, handleSaveArea, handleLoadSaved,
  } = useAreaTools({ thailandData, setViewState });
  // are BOTH swipe years' tiles fully rendered? (used to show "loading" until
  // ready, so dragging happens on cached tiles = instant GPU re-clip)
  const [swipeTilesReady, setSwipeTilesReady] = useState({ a: false, b: false });
  const onSwipeTileLoad = useCallback(
    (side) => setSwipeTilesReady(s => (s[side] ? s : { ...s, [side]: true })), []);

  // Map canvas size → geographic viewport bounds (drives the swipe clip).
  const { canvasRef, viewportBounds } = useCanvasViewport(viewState);

  const effectiveNdviCache = timelapse.timelapseCache || ndviCache;
  // time-lapse LST เล่นอยู่ → ค่าใน cache เป็น °C — provinceLayer ใช้สลับสเกลสี
  const timelapseMetric = timelapse.timelapseCache ? timelapse.metric : null;

  // Province list for the search/select box — Thai + English, sorted by Thai name.
  const provinceList = useMemo(
    () => Object.entries(PROVINCE_TH)
      .map(([en, th]) => ({ en, th }))
      .sort((a, b) => a.th.localeCompare(b.th, 'th')),
    []
  );

  // Reflect the current selection in the tab title — clearer bookmarks and a
  // readable name for shared deep-links (?p=…).
  useEffect(() => {
    const base = 'Green Area Analysis · Thailand';
    const scope = [province.selectedProvince, district.selectedDistrict].filter(Boolean).join(' · ');
    document.title = scope ? `${scope} — ${base}` : base;
  }, [province.selectedProvince, district.selectedDistrict]);

  // ชนิดแผนที่ฐาน: 'map' (CARTO vector) | 'satellite' (ภาพถ่ายดาวเทียม Esri)
  // เก็บไว้เฉพาะ session นี้ ไม่เขียน localStorage — การ *จำ* ค่าข้ามการเปิดเว็บเป็น
  // รายการที่ต้องขอความยินยอมตาม PDPA (ดู CATEGORIES ใน utils/consent.js)
  const [basemap, setBasemap] = useState('map');
  // สีจังหวัดบนแผนที่: 'ndvi' (เดิม) หรือ 'sufficiency' (ระดับตามเกณฑ์ 3-30-300
  // — สลับได้จากแผงสรุปประเทศ)
  const [choropleth, setChoropleth] = useState('ndvi');

  // Raster/swipe overlays read poorly over the dark basemap (the blue→red /
  // green palettes get muddied). Force the light, neutral basemap whenever an
  // overlay is shown so the data colours stay true — regardless of theme.
  // ผู้ใช้เลือกภาพถ่ายดาวเทียมเองเมื่อไหร่ ให้ตัวเลือกนั้นชนะทั้งธีมและ overlay —
  // เป็นการเลือกโดยตั้งใจ ไม่ควรถูกสลับกลับเงียบ ๆ
  const overlayShown = !!raster.tileInfo?.tile_url || swipe.active;
  const mapStyle = basemap === 'satellite' ? MAP_STYLE_SATELLITE
                 : overlayShown ? MAP_STYLE
                 : theme === 'dark' ? MAP_STYLE_DARK : MAP_STYLE;

  // Deep-link: restore province (?p=), district (?d=), sidebar tab (?tab=) and
  // ranking year (?year=) from the URL once the map data is ready, then keep
  // the URL in sync for shareable links. No auth check needed — this component
  // only mounts for a signed-in visitor, and selectProvince() fetches NDVI/LST
  // and district data that requires a session.
  const didInitFromUrl = useRef(false);
  const [urlReady, setUrlReady] = useState(false);
  // Mirrors selectedYear so selectProvince can read the current year without
  // taking it as a dep (it must stay stable — useMapLayers holds onto it), and
  // so the refetch effect below can tell a real year change from first render.
  const yearRef = useRef(selectedYear);
  // district restore ต้องรอ thailand_districts.json โหลดเสร็จ (async หลัง
  // selectProvince) — พักไว้ใน ref แล้วให้ effect ด้านล่างเลือกเมื่อข้อมูลมา
  const pendingDistrictRef = useRef(null);
  useEffect(() => {
    if (didInitFromUrl.current || !thailandData) return;
    didInitFromUrl.current = true;
    const params = new URLSearchParams(window.location.search);
    const year = Number(params.get('year'));
    // Set the ref up front: selectProvince() below reads it synchronously, and
    // the refetch effect must not treat this restore as a user year change and
    // fire a second fetch for the province we are about to load.
    if (year && !Number.isNaN(year)) {
      yearRef.current = year;
      setSelectedYear(year);
    }
    const tab = params.get('tab');
    if (tab && TAB_IDS.includes(tab)) setSidebarTab(tab);
    const p = params.get('p');
    if (p && PROVINCE_TH[p]) {
      selectProvince(p);
      const d = params.get('d');
      if (d) pendingDistrictRef.current = { province: p, district: d };
    }
    setUrlReady(true);  // only now may the writer below touch the URL
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [thailandData]);

  // Complete the ?d= restore once district boundaries are in — mirrors the
  // district-layer click handler, minus the tab switch (keep the ?tab= choice).
  useEffect(() => {
    const pending = pendingDistrictRef.current;
    if (!pending || !district.districtsData) return;
    pendingDistrictRef.current = null;
    const feat = district.districtsData.features.find(
      f => f.properties.province === pending.province
        && f.properties.name === pending.district);
    if (!feat) return;  // ชื่ออำเภอใน URL ไม่ตรงกับข้อมูล — ข้ามเงียบๆ
    district.setSelectedDistrict(feat.properties.name_th || feat.properties.name);
    district.setSelectedDistrictEN(feat.properties.name);
    district.setDistrictArea((turf.area(feat) / 1_000_000).toFixed(2));
    district.fetchDistrictNDVI(pending.province, feat.properties.name, yearRef.current);
    // Intentional partial deps — district hook fns are stable setters/callbacks
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [district.districtsData]);

  useEffect(() => {
    if (!urlReady) return;  // don't clobber the incoming URL before it's restored
    const params = new URLSearchParams();
    if (province.selectedProvinceEN) {
      params.set('p', province.selectedProvinceEN);
      if (district.selectedDistrictEN) params.set('d', district.selectedDistrictEN);
    }
    if (sidebarTab !== 'stats') params.set('tab', sidebarTab);
    if (selectedYear !== LATEST_FULL_YEAR) params.set('year', selectedYear);
    const qs = params.toString();
    window.history.replaceState(null, '', qs ? `?${qs}` : window.location.pathname);
  }, [urlReady, province.selectedProvinceEN, district.selectedDistrictEN,
      sidebarTab, selectedYear]);

  // โหลดค่าของพื้นที่ที่เลือกอยู่ใหม่ทั้งชุด ใช้ทั้งตอนเปลี่ยนปีและปุ่ม "ลองอีกครั้ง"
  const reloadSelection = () => {
    const provinceEN = province.selectedProvinceEN;
    if (!provinceEN) return;
    province.fetchNDVI(provinceEN, selectedYear);
    district.loadDistrictCache(provinceEN);  // ข้ามเองถ้าโหลดสำเร็จไปแล้ว
    if (district.selectedDistrictEN) {
      district.fetchDistrictNDVI(provinceEN, district.selectedDistrictEN, selectedYear);
    }
  };

  // Year changed while something is selected → reload that scope at the new
  // year. Guarded by yearRef so first render (and the ?year= restore, which
  // primes the ref) doesn't duplicate the fetch selectProvince already made.
  useEffect(() => {
    if (yearRef.current === selectedYear) return;
    yearRef.current = selectedYear;
    reloadSelection();
    // Intentional partial deps — hook fns are stable; the year is the trigger
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedYear]);

  // cooling analysis is province-scoped — clear it whenever the province changes.
  // Intentional single dep: resetCooling is stable; depending on `cooling` re-fires each render.
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(() => { cooling.resetCooling(); }, [province.selectedProvinceEN]);

  // land use composition is scope-bound (province OR district) — clear on either change
  // so the card never shows the previous scope's proportions.
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(() => { setLanduseRequested(false); if(lddSourceRef.current==='published')landuse.clearLanduseScope();else landuse.resetLanduse(); }, [province.selectedProvinceEN, district.selectedDistrictEN]);

  // Raster overlay: (re)fetch NDVI/LST tiles when the overlay or scope changes.
  // fetchTiles is a stable useCallback; province/district/overlay drive the refetch.
  useEffect(() => {
    if (publishedMode || raster.overlay === 'none' || !province.selectedProvinceEN) return;
    // ชั้นที่ดิน: รอรู้ก่อนว่ามี LDD ที่เปิดใช้ไหม ไม่เรียก GEE ทั้งที่จะไม่ได้ใช้ภาพ
    if (raster.overlay === 'landuse' && (activeLdd.status === 'checking' || activeLdd.inUse)) { raster.clearTiles(); return; }
    raster.fetchTiles(raster.overlay, province.selectedProvinceEN,
                      district.selectedDistrictEN || null, selectedYear);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [publishedMode,raster.overlay, province.selectedProvinceEN, district.selectedDistrictEN, selectedYear,
      activeLdd.status, activeLdd.inUse]);

  // Swipe compare: (re)fetch both years when active / scope / metric / years change.
  useEffect(() => {
    if (publishedMode || !swipe.active || !province.selectedProvinceEN) return;
    setSwipeTilesReady({ a: false, b: false });  // new tiles incoming → not ready
    swipe.load(province.selectedProvinceEN, district.selectedDistrictEN || null);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [publishedMode,swipe.active, swipe.mode, swipe.metric, swipe.yearA, swipe.yearB,
      province.selectedProvinceEN, district.selectedDistrictEN]);

  const showingDistricts = !!(province.selectedProvinceEN && district.districtsData);

  const handleReset = useCallback(() => {
    province.resetProvince();
    district.resetDistrict();
    trend.resetTrend();
    compare.resetCompare();
    recommend.resetRecommend();
    cooling.resetCooling();
    raster.clearOverlay();
    swipe.reset();
    draw.reset();
    setSidebarTab('stats');
    setViewState({
      ...INITIAL_VIEW_STATE,
      transitionDuration: 800,
      transitionInterpolator: new FlyToInterpolator(),
    });
    // Intentional partial deps — reset fns are stable; objects would re-fire each render
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [province.resetProvince, district.resetDistrict, trend.resetTrend,
      compare.resetCompare, recommend.resetRecommend]);

  // draw mode → crosshair (กำลังปักหมุด); ปกติ → pointer เมื่อ hover พื้นที่
  const getCursor = useCallback(
    ({ isHovering }) => (draw.drawActive ? 'crosshair' : isHovering ? 'pointer' : 'default'),
    [draw.drawActive]);

  // Enter swipe mode: clear the single overlay + flatten pitch/bearing so the
  // screen divider maps cleanly to a clip longitude (top-down).
  const enableSwipe = useCallback(() => {
    raster.clearOverlay();
    swipe.setActive(true);
    swipe.setSplit(0.5);   // always open centred, not wherever it was last dragged
    setViewState(vs => ({
      ...vs, pitch: 0, bearing: 0,
      transitionDuration: 400, transitionInterpolator: new FlyToInterpolator(),
    }));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Single raster overlay — exit swipe + flatten to top-down so the pixel data
  // reads cleanly.
  const enableOverlay = useCallback((kind) => {
    if(lddSourceRef.current==='published')landuse.setLanduseSource('dynamic_world');
    swipe.reset();
    raster.setOverlay(kind);
    setViewState(vs => ({
      ...vs, pitch: 0, bearing: 0,
      transitionDuration: 400, transitionInterpolator: new FlyToInterpolator(),
    }));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Select a province programmatically (from the search box) — mirrors the map
  // click handler so both entry points fly to, fetch, and open the same province.
  const selectProvince = useCallback((nameEN) => {
    if (!thailandData) return;
    const feature = thailandData.features.find(f => f.properties.name === nameEN);
    if (!feature) return;
    province.setSelectedProvince(PROVINCE_TH[nameEN] || nameEN);
    province.setSelectedProvinceEN(nameEN);
    province.setProvinceArea((turf.area(feature) / 1_000_000).toFixed(2));
    district.resetDistrict();
    trend.resetTrend();
    province.fetchNDVI(nameEN, yearRef.current);
    district.ensureDistrictsLoaded();
    district.loadDistrictCache(nameEN);
    const [minLng, minLat, maxLng, maxLat] = turf.bbox(feature);
    const maxSpan = Math.max(maxLng - minLng, maxLat - minLat);
    const zoom = Math.min(10, Math.max(6, Math.log2(4 / maxSpan) + 7));
    setViewState({
      longitude: (minLng + maxLng) / 2, latitude: (minLat + maxLat) / 2,
      zoom, pitch: 0, bearing: 0,
      transitionDuration: 800, transitionInterpolator: new FlyToInterpolator(),
    });
    // Intentional partial deps — hook fns are stable (setters + refs); listing the
    // hook objects would re-create this each render.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [thailandData]);

  // เกณฑ์ 3-30-300 โหลดตามอันดับรายปี — endpoint อ่าน cache อย่างเดียว ไม่เรียก GEE
  useEffect(() => {
    if (ranking.rankingData.length) sufficiency.fetchSufficiency(selectedYear);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ranking.rankingData]);

  // แถวเกณฑ์รายจังหวัด สำหรับระบายสีตามระดับ — null เมื่อไม่ได้เปิดโหมดนี้
  // หรือยังไม่มีข้อมูล (แผนที่กลับไปใช้สเกล NDVI)
  const sufficiencyByProvince = useMemo(() => {
    if (choropleth !== 'sufficiency' || !sufficiency.sufficiencyData.length) return null;
    return Object.fromEntries(sufficiency.sufficiencyData.map(r => [r.province, r]));
  }, [choropleth, sufficiency.sufficiencyData]);

  // All Deck.GL layers (province choropleth + swipe rasters + draw overlay),
  // memoised in independent groups — see useMapLayers.
  const legacyLayers = useMapLayers({
    thailandData, effectiveNdviCache, timelapseMetric,
    province, district, trend, recommend, raster, swipe, draw,
    showingDistricts, viewState, setViewState, setTooltip, setSidebarTab,
    selectProvince, viewportBounds, onSwipeTileLoad,
    satelliteBase: basemap === 'satellite',
    selectedYear,
    publishedLdd,
    activeLdd: mapLdd,
    sufficiencyByProvince,
  });
  const layers=useMemo(()=>geoMode?publishedGeoTiffLayers(publishedGeo.bundle):lddMode?publishedLddLayers(publishedLdd):legacyLayers,[geoMode,lddMode,publishedGeo.bundle,publishedLdd,legacyLayers]);

  const sidebarData = {
    provinceList,
    selectedProvince:     province.selectedProvince,
    selectedProvinceEN:   province.selectedProvinceEN,
    selectedDistrict:     district.selectedDistrict,    // Thai — for display
    selectedDistrictEN:   district.selectedDistrictEN,  // English — for API calls
    provinceArea:         province.provinceArea,
    districtArea:         district.districtArea,
    districtsLoading:     district.districtsLoading,
    ndviStats:            province.ndviStats,
    ndviMonthly:          province.ndviMonthly,
    ndviLoading:          province.ndviLoading,
    urbanStats:           province.urbanStats,
    urbanStatus:          province.urbanStatus,
    lstStats:             province.lstStats,
    lstMonthly:           province.lstMonthly,
    lstLoading:           province.lstLoading,
    loadError:            province.loadError,
    districtNdviStats:    district.districtNdviStats,
    districtNdviMonthly:  district.districtNdviMonthly,
    districtNdviLoading:  district.districtNdviLoading,
    districtLstStats:     district.districtLstStats,
    districtLstMonthly:   district.districtLstMonthly,
    districtLstLoading:   district.districtLstLoading,
    districtLoadError:    district.districtLoadError,
    sidebarTab,
    trendYears:    trend.trendYears,
    trendData:     trend.trendData,
    trendLoading:  trend.trendLoading,
    trendProgress: trend.trendProgress,
    trendMetric:   trend.trendMetric,
    trendForecast: trend.trendForecast,
    trendError:    trend.trendError,
    trendEmpty:    trend.trendEmpty,
    compareList:    compare.compareList,
    compareYear:    compare.compareYear,
    compareData:    compare.compareData,
    compareLoading: compare.compareLoading,
    compareMetric:  compare.compareMetric,
    ndviCache,
    rankingData:    ranking.rankingData,
    rankingStats:   ranking.rankingStats,
    rankingLoading: ranking.rankingLoading,
    choropleth,
    sufficiencyData:    sufficiency.sufficiencyData,
    sufficiencyLoading: sufficiency.sufficiencyLoading,
    selectedYear,
    recommendData:    recommend.recommendData,
    recommendLoading: recommend.recommendLoading,
    recommendVisible: recommend.recommendVisible,
    recommendScope:   recommend.recommendScope,
    recommendYear:    recommend.recommendYear,
    recommendWeights: recommend.recommendWeights,
    plantingRecords:  plantingShown ? planting.records : null,
    plantingTotal:    planting.total,
    plantingLoading:  planting.loading,
    plantingSaving:   planting.saving,
    plantingError:    plantingShown ? planting.error : null,
    plantingDraft:    planting.draft,
    districtNames,
    isAdmin:          auth.profile?.role === 'admin',
    coolingData:    cooling.coolingData,
    coolingLoading: cooling.coolingLoading,
    coolingYear:    cooling.coolingYear,
    landuseData:    landuse.landuseSource==='published' ? publishedLdd
      : activeLdd.inUse ? (landuseRequested ? activeLdd.view?.summary ?? null : null) : landuse.landuseData,
    landuseLoading: !lddMode && activeLdd.inUse ? landuseRequested && activeLdd.loading : landuse.landuseLoading,
    activeLdd,
    gisTools,
    landuseYear:    landuse.landuseYear,
    landuseSource:  landuse.landuseSource,
    landuseError:   landuse.landuseError,
    computing:        coverage.computing,
    computeProgress:  coverage.computeProgress,
  };

  const sidebarHandlers = {
    onReset:            handleReset,
    onSelectProvince:   selectProvince,
    onClearDistrict:    district.resetDistrict,
    onReload:           reloadSelection,
    setSidebarTab,
    onToggleTrendYear:  trend.toggleTrendYear,
    setTrendMetric:     trend.setTrendMetric,
    onFetchTrend:       trend.fetchTrend,
    onAddToCompare:     compare.addToCompare,
    onRemoveFromCompare: compare.removeFromCompare,
    setCompareMetric:   compare.setCompareMetric,
    setCompareYear:     compare.setCompareYear,
    onFetchCompare:     compare.fetchCompareData,
    onFetchRanking:     ranking.fetchRanking,
    setChoropleth,
    setSelectedYear,
    onFetchRecommend:    recommend.fetchRecommendation,
    onToggleRecommend:   () => recommend.setRecommendVisible(v => !v),
    onClearRecommend:    recommend.resetRecommend,
    setRecommendYear:    recommend.setRecommendYear,
    setRecommendWeights: recommend.setRecommendWeights,
    onLoadPlantings:     planting.load,
    onSavePlanting:      planting.save,
    onRemovePlanting:    planting.remove,
    onPlantingDraft:     planting.setDraft,
    onFetchCooling:  cooling.fetchCooling,
    setCoolingYear:  cooling.setCoolingYear,
    onFetchLanduse:  () => !lddMode && activeLdd.inUse ? setLanduseRequested(true) : landuse.fetchLanduse(province.selectedProvinceEN,
                       district.selectedDistrictEN || null, landuse.landuseYear,
                       landuse.landuseSource),
    // ปุ่มเขียนว่า Dynamic World จึงต้องเลิกแหล่ง LDD เดิม (GEE) ที่อาจเลือกค้างไว้ด้วย
    setPreferDynamicWorld: value => { if (value) landuse.setLanduseSource('dynamic_world'); activeLdd.setPreferDynamicWorld(value); },
    setLanduseYear:  landuse.setLanduseYear,
    setLanduseSource: source => { if(source==='published') { timelapse.setPlaying(false);raster.clearOverlay();swipe.reset(); } landuse.setLanduseSource(source); },
    onComputeMissing: coverage.computeMissing,
    onCancelCompute:  coverage.cancelCompute,
  };

  return (
    <div className="App" data-published-geotiff={geoMode ? 'true' : undefined} data-sidebar={sidebarCollapsed||geoMode ? 'collapsed' : 'open'}>
      <AppHeader
        loading={loading}
        sidebarCollapsed={sidebarCollapsed}
        onToggleSidebar={() => setSidebarCollapsed(c => !c)}
        theme={theme}
        onToggleTheme={onToggleTheme}
        onShowAbout={() => setShowAbout(true)}
        onGoHome={onGoHome}
        user={auth.user}
        profile={auth.profile}
        onShowAccount={() => setShowAccount(true)}
        onShowAdmin={() => setShowAdmin(true)}
        onSavedAreas={publishedMode?undefined:toggleSavedPanel}
        publishedSource={geoMode?'ไฟล์ GeoTIFF ที่อัปโหลด':lddMode?'ไฟล์การใช้ที่ดินที่อัปโหลด':undefined}
        onSignOut={auth.signOut}
        onOpenGis={onOpenGis}
      />

      <aside className="side" style={geoMode?{display:'none'}:undefined}>
        <Sidebar data={sidebarData} handlers={sidebarHandlers} />
      </aside>

      <div className="canvas" ref={canvasRef} onMouseLeave={gisConfigured() ? () => setTooltip(null) : undefined}>
        {/* แผนที่แบน: ปิดการหมุน/เอียง ทิศเหนืออยู่บนเสมอ */}
        <DeckGL
          viewState={viewState}
          onViewStateChange={handleViewStateChange}
          onClick={publishedMode?undefined:handleMapClick}
          controller={{ dragRotate: false, touchRotate: false }}
          layers={layers}
          getCursor={getCursor}
          glOptions={{ preserveDrawingBuffer: true }}
        >
          <Map mapStyle={mapStyle} preserveDrawingBuffer={true} />
        </DeckGL>
        {!publishedMode && tooltip && <MapTooltip tooltip={tooltip} />}
        {gisTools && <PublishedGeoTiffPanel view={{...publishedGeo,lddMode,lddShown:!!publishedLdd,onExit:closeUploads}}/>}
        {!geoMode && (!lddMode||publishedLdd) && <MapLegend
          published={publishedLdd}
          activeLdd={mapLdd}
          lddUnavailable={activeLdd.status === 'error'}
          overlay={swipe.active ? swipe.metric : raster.overlay}
          tileInfo={swipe.active
            ? (swipe.mode === 'diff' ? swipe.diffTile : swipe.tileA)
            : raster.tileInfo}
          choropleth={timelapseMetric === 'lst' ? 'lst'
            : (!timelapseMetric && sufficiencyByProvince) ? 'sufficiency' : 'ndvi'}
        />}

        {!publishedMode && <MapOverlayControls
          selectedProvinceEN={province.selectedProvinceEN}
          swipe={swipe}
          raster={landuseOnMap && (activeLdd.status === 'checking' || activeLdd.loading) ? { ...raster, loading: true } : raster}
          enableOverlay={enableOverlay}
          enableSwipe={enableSwipe}
          swipeTilesReady={swipeTilesReady}
          canvasRef={canvasRef}
          basemap={basemap}
          setBasemap={setBasemap}
          onShowUploads={gisTools ? () => {
            timelapse.setPlaying(false);
            if (province.selectedProvinceEN) publishedGeo.setScope({ province: province.selectedProvinceEN });
            setGeoSource('published');
          } : undefined}
        />}

        <div className="map-controls">
          <button
            className="map-btn"
            onClick={() => setViewState({
              ...INITIAL_VIEW_STATE,
              transitionDuration: 800,
              transitionInterpolator: new FlyToInterpolator(),
            })}
            aria-label="รีเซ็ตมุมมอง"
            title="รีเซ็ตมุมมอง"
          >⟲</button>
          <button
            className="map-btn"
            data-active={draw.drawActive || !!draw.result}
            onClick={() => (draw.drawActive || draw.result ? draw.reset() : draw.startDraw())}
            aria-label="วาดพื้นที่วิเคราะห์เอง"
            disabled={publishedMode}
            title="วาดพื้นที่วิเคราะห์เอง"
          >✏️</button>
          <button
            className="map-btn"
            data-active={savedPanelOpen}
            onClick={toggleSavedPanel}
            aria-label="พื้นที่ที่บันทึกไว้"
            disabled={publishedMode}
            title="พื้นที่ที่บันทึกไว้"
          >📁</button>
        </div>

        {!publishedMode && <DrawControl draw={draw} year={selectedYear}
          resolveProvince={resolveProvince}
          onSave={handleSaveArea} saving={savedAreas.saving} />}

        <SavedAreasPanel open={savedPanelOpen&&!publishedMode} onClose={() => setSavedPanelOpen(false)}
          saved={savedAreas} onLoad={handleLoadSaved} />

        {!publishedMode && <TimelapsePlayer timelapse={timelapse} />}
      </div>

      <AboutModal open={showAbout} onClose={() => setShowAbout(false)}
        onCookieSettings={() => { setShowAbout(false); onCookieSettings(); }}
        onOpenPolicy={(doc) => { setShowAbout(false); onOpenPolicy(doc); }} />
      <AccountModal open={showAccount} onClose={() => setShowAccount(false)} auth={auth} />
      {/* เปิดได้เฉพาะบทบาทผู้ดูแลระบบ — UserMenu ซ่อนปุ่มไว้อยู่แล้ว
          และ /admin/* ฝั่ง backend กั้นซ้ำด้วย current_admin */}
      <AdminModal open={showAdmin} onClose={() => setShowAdmin(false)} />
    </div>
  );
}
