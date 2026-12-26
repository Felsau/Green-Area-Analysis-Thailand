import {act,render,screen,waitFor,fireEvent} from '@testing-library/react';
import Dashboard from './Dashboard';
import {publishedGeoFixture,publishedLddFixture} from './testFixtures/publishedSnapshots';
const mock=vi.hoisted(()=>({source:'published',bundle:null,geo:null,move:null,setLanduseSource:null,setGeoSource:null,setGeoScope:null}));
vi.mock('./utils/gisClient',()=>({gisConfigured:()=>true,gisRequest:vi.fn()}));
vi.mock('./hooks/useLanduseData',()=>({useLanduseData:()=>({landuseSource:mock.source,landuseData:mock.bundle,landuseYear:2026,landuseLoading:false,
  landuseError:mock.bundle?null:'unavailable',setLanduseSource:mock.setLanduseSource,setLanduseYear:vi.fn(),fetchLanduse:vi.fn(),resetLanduse:vi.fn(),clearLanduseScope:vi.fn()})}));
vi.mock('./hooks/usePublishedGeoTiff',()=>({usePublishedGeoTiff:()=>({source:mock.geo?'published':'legacy',bundle:mock.geo,error:'',loading:false,
  scope:{province:'Bangkok Metropolis',data_year:2026,month:0,product:'ndvi'},setSource:mock.setGeoSource,setScope:mock.setGeoScope,load:vi.fn()})}));
vi.mock('./hooks/useMapLayers',()=>({useMapLayers:()=>[{id:'legacy-sensitive-layer'}]}));
vi.mock('@deck.gl/react',()=>({default:({children,layers,viewState,onViewStateChange})=>{mock.move=onViewStateChange;
  return <div data-testid="deckgl" data-longitude={viewState.longitude} data-layers={layers.map(l=>l.id).join(',')}>{children}</div>;}}));
vi.mock('@deck.gl/layers',()=>({GeoJsonLayer:class {constructor(props){this.props=props;this.id=props.id;}},BitmapLayer:class {},ScatterplotLayer:class {},TextLayer:class {}}));
vi.mock('@deck.gl/geo-layers',()=>({TileLayer:class {}}));
vi.mock('@deck.gl/extensions',()=>({ClipExtension:class {}}));
vi.mock('@deck.gl/core',()=>({FlyToInterpolator:class {},WebMercatorViewport:class {getBounds(){return [0,0,1,1];}}}));
vi.mock('@turf/turf',()=>({area:()=>6400,bbox:()=>[100.5,13.7,100.51,13.71]}));
vi.mock('react-map-gl/maplibre',()=>({default:()=>null}));
const auth={user:{id:'test',email:'local@example.invalid'},profile:{role:'user',display_name:'Local'},signOut:vi.fn()};
const boundary={type:'FeatureCollection',features:[{type:'Feature',properties:{name:'Bangkok Metropolis'},geometry:{type:'Polygon',coordinates:[]}}]};
// App ส่ง onOpenGis ให้เฉพาะบัญชีที่มีสิทธิ์ GIS
const page=(props={onOpenGis:vi.fn()})=><Dashboard {...props} thailandData={boundary} loading={false} theme="light" onToggleTheme={vi.fn()} auth={auth} onGoHome={vi.fn()} onCookieSettings={vi.fn()} onOpenPolicy={vi.fn()}/>;
function mount(props){return render(page(props));}
beforeEach(()=>{window.history.replaceState(null,'','/?p=Bangkok%20Metropolis');mock.source='published';mock.bundle=null;mock.geo=null;
 mock.setLanduseSource=vi.fn();mock.setGeoSource=vi.fn();mock.setGeoScope=vi.fn();});

test.each(['missing','year','province','lineage'])('selected Published mode with %s snapshot never falls through to Legacy map or legend',async kind=>{
 if(kind!=='missing'){
  mock.bundle=publishedLddFixture();
  if(kind==='year')mock.bundle.source_identity.data_year=2025;
  if(kind==='province')mock.bundle.source_identity.province='Chiang Mai';
  if(kind==='lineage')mock.bundle.summary.metadata.input_hash='f'.repeat(64);
 }
 mount();await waitFor(()=>expect(screen.getByRole('button',{name:'แสดงบนแผนที่'})).toBeVisible());
 expect(screen.getByTestId('deckgl')).toHaveAttribute('data-layers','');
 expect(screen.getByRole('button',{name:'วาดพื้นที่วิเคราะห์เอง'})).toBeDisabled();
 expect(screen.getByRole('button',{name:'พื้นที่ที่บันทึกไว้'})).toBeDisabled();
 expect(screen.queryByRole('region',{name:'สรุปไฟล์การใช้ที่ดินที่อัปโหลด'})).not.toBeInTheDocument();
 expect(screen.queryByText('NDVI · พื้นที่สีเขียว')).not.toBeInTheDocument();
 fireEvent.click(screen.getByText('Local',{selector:'.usermenu__name'}));expect(screen.getByRole('menuitem',{name:'พื้นที่ที่บันทึกไว้'})).toBeDisabled();
});
test('valid LDD map, legend, summary and availability bind the same snapshot without Legacy layers',async()=>{
 mock.bundle=publishedLddFixture();mount();
 const summary=await screen.findByRole('region',{name:'สรุปไฟล์การใช้ที่ดินที่อัปโหลด'});
 expect(summary).toHaveAttribute('data-source-snapshot',mock.bundle.snapshot_id);
 expect(screen.getByTestId('deckgl')).toHaveAttribute('data-layers','published-ldd-'+mock.bundle.snapshot_id);
 expect(screen.getByRole('region',{name:'ไฟล์นี้ใช้ทำอะไรได้บ้าง'})).toHaveAttribute('data-source-snapshot',mock.bundle.snapshot_id);
 expect(screen.getByLabelText('คำอธิบายสีของไฟล์ที่อัปโหลด')).toHaveAttribute('data-source-snapshot',mock.bundle.snapshot_id);
});
test('Legacy mode keeps the original map path and enables existing saved/draw controls',()=>{
 mock.source='dynamic_world';mount();expect(screen.getByTestId('deckgl')).toHaveAttribute('data-layers','legacy-sensitive-layer');
 expect(screen.getByRole('button',{name:'วาดพื้นที่วิเคราะห์เอง'})).toBeEnabled();expect(screen.getByRole('button',{name:'พื้นที่ที่บันทึกไว้'})).toBeEnabled();
});
test('a repeated check of the same Published GeoTIFF leaves the map where the user moved it',async()=>{
 window.history.replaceState(null,'','/');mock.source='dynamic_world';mock.geo=publishedGeoFixture('a');const view=mount();
 const longitude=()=>Number(screen.getByTestId('deckgl').dataset.longitude);
 await waitFor(()=>expect(longitude()).toBeCloseTo(100.501,4));
 act(()=>mock.move({viewState:{longitude:99,latitude:15,zoom:8},interactionState:{isDragging:true}}));expect(longitude()).toBe(99);
 mock.geo=publishedGeoFixture('a');view.rerender(page());expect(longitude()).toBe(99);
 mock.geo=publishedGeoFixture('b');view.rerender(page());await waitFor(()=>expect(longitude()).toBeCloseTo(100.501,4));
});
test('country-back navigation keeps Published unavailable without exposing Legacy overview',async()=>{
 mock.bundle=publishedLddFixture();mount();await screen.findByRole('region',{name:'สรุปไฟล์การใช้ที่ดินที่อัปโหลด'});
 fireEvent.click(screen.getByRole('button',{name:'← ดูภาพรวมประเทศ'}));
 await screen.findByText('ยังไม่ได้เลือกจังหวัด');expect(screen.getByText('จัดอันดับจังหวัด — ยังทำไม่ได้')).toBeVisible();
 expect(screen.getByTestId('deckgl')).toHaveAttribute('data-layers','');expect(screen.getAllByRole('button',{name:'กลับไปแผนที่ปกติ'})[0]).toBeVisible();
 expect(screen.queryByRole('region',{name:'สรุปไฟล์การใช้ที่ดินที่อัปโหลด'})).not.toBeInTheDocument();
});
const openCard=()=>fireEvent.click(screen.getByRole('button',{name:/การใช้ที่ดิน · 5 ประเภทหลัก/}));
test('an account without GIS rights sees neither tool for uploaded files',()=>{
 mock.source='dynamic_world';mount({});openCard();
 expect(screen.getByRole('button',{name:'วิเคราะห์สัดส่วน'})).toBeVisible();
 expect(screen.queryByText(/ที่อัปโหลด/)).not.toBeInTheDocument();expect(screen.queryByText(/เจ้าหน้าที่ GIS/)).not.toBeInTheDocument();
});
test('a GIS account opens both tools from their own place, starting with the province on screen',()=>{
 mock.source='dynamic_world';mount();openCard();
 fireEvent.click(screen.getByRole('button',{name:'ดูไฟล์ GeoTIFF ที่อัปโหลด'}));
 expect(mock.setGeoScope).toHaveBeenCalledWith({province:'Bangkok Metropolis'});expect(mock.setGeoSource).toHaveBeenLastCalledWith('published');
 fireEvent.click(screen.getByRole('button',{name:'ดูไฟล์การใช้ที่ดินที่อัปโหลด'}));expect(mock.setLanduseSource).toHaveBeenLastCalledWith('published');
});
test('the box for uploaded files takes the place of the map buttons, and leads back',()=>{
 mock.source='dynamic_world';const {rerender}=mount();
 const buttons=()=>screen.queryByRole('group',{name:'ชั้นแผนที่'}),box=()=>screen.queryByRole('region',{name:'ไฟล์ที่กำลังดูบนแผนที่'});
 expect(buttons()).toBeVisible();expect(box()).toBeNull();
 mock.geo=publishedGeoFixture('a');rerender(page());expect(buttons()).toBeNull();expect(box()).toBeVisible();
 fireEvent.click(screen.getByRole('button',{name:'กลับไปแผนที่ปกติ'}));expect(mock.setGeoSource).toHaveBeenLastCalledWith('legacy');
 expect(mock.setLanduseSource).not.toHaveBeenCalled();
});
test('losing the GIS rights while an uploaded file is open goes back to the normal map',()=>{
 mock.bundle=publishedLddFixture();const {rerender}=mount();expect(mock.setLanduseSource).not.toHaveBeenCalled();
 rerender(page({}));expect(mock.setLanduseSource).toHaveBeenLastCalledWith('dynamic_world');expect(mock.setGeoSource).toHaveBeenLastCalledWith('legacy');
});
