import {fireEvent,render,screen} from '@testing-library/react';
import {vi} from 'vitest';
import PublishedGeoTiffPanel from './PublishedGeoTiffPanel';
import {publishedGeoTiffLayers} from '../utils/mapLayers/publishedGeoTiffLayer';
vi.mock('@deck.gl/layers',()=>({BitmapLayer:class {constructor(props){this.props=props;}}}));
const bundle={snapshot_id:'c'.repeat(64),source_identity:{product:'lst',edition_id:'edition',province:'Bangkok Metropolis',data_year:2026,month:0,method_version:'geotiff-grid-celsius-v1'},
 summary:{statistics:{mean:20,min:0,max:40,units:'celsius',valid_pixels:3,nodata_pixels:1},metadata:{kelvin_to_celsius_count:1}},
 raster:{render_crs:'EPSG:3857',png_base64:'iVBORw0KGgo=',bounds:[100.5,13.698,100.502,13.7]},legend:{min:-100,max:100,units:'celsius',palette:['ff003c','7f6e3c','00dc3c']}};
test('Raster summary and legend share one snapshot with explicit provenance',()=>{
 render(<PublishedGeoTiffPanel view={{source:'published',scope:{province:'Bangkok Metropolis',data_year:2026,month:0,product:'lst'},bundle,onExit:vi.fn(),setScope:vi.fn(),load:vi.fn()}}/>);
 expect(screen.getByRole('region',{name:'ไฟล์ที่กำลังดูบนแผนที่'})).toHaveAttribute('data-source-snapshot',bundle.snapshot_id);
 expect(screen.getByRole('img',{name:'แถบสีของไฟล์ที่กำลังแสดง'})).toHaveAttribute('data-source-snapshot',bundle.snapshot_id);
 expect(screen.getByText('LST (อุณหภูมิผิวพื้น) กรุงเทพมหานคร ปี 2026')).toBeInTheDocument();
 expect(screen.getByText('ค่าเฉลี่ย 20 °C ต่ำสุด 0 °C สูงสุด 40 °C')).toBeInTheDocument();
 expect(screen.getByText('แปลงหน่วยจากเคลวินเป็นเซลเซียสแล้ว')).toBeInTheDocument();
 expect(screen.getByText(/ปีและเดือนเป็นไปตามที่ผู้อัปโหลดระบุ ยังไม่ได้ตรวจกับแหล่งอื่น/)).toBeInTheDocument();
 const layer=publishedGeoTiffLayers(bundle)[0];expect(layer.props.id).toContain(bundle.snapshot_id);expect(layer.props.bounds).toEqual(bundle.raster.bounds);expect(layer.props._imageCoordinateSystem).toBe('cartesian');
});
test('Absent or unsafe raster cannot create map imagery',()=>{
 expect(publishedGeoTiffLayers(null)).toEqual([]);expect(publishedGeoTiffLayers({...bundle,raster:{...bundle.raster,png_base64:'https://invalid.test'}})).toEqual([]);
});
test('Source and period controls expose exact accessible labels',()=>{
 render(<PublishedGeoTiffPanel view={{source:'published',scope:{province:'',data_year:2026,month:0,product:'ndvi'},onExit:vi.fn(),setScope:vi.fn(),load:vi.fn()}}/>);
 for(const label of ['จังหวัด','ตัวชี้วัด','ปี (ค.ศ.)','ช่วงเวลา'])expect(screen.getByLabelText(label,{exact:true})).toBeInTheDocument();
});
test('the choices fold away once a file is on the map, so the box does not cover it',()=>{
 const view={source:'published',scope:{province:'Bangkok Metropolis',data_year:2026,month:0,product:'lst'},onExit:vi.fn(),setScope:vi.fn(),load:vi.fn()};
 const {rerender}=render(<PublishedGeoTiffPanel view={view}/>);expect(screen.getByText('เลือกไฟล์ที่จะดู').closest('details')).toHaveAttribute('open');
 rerender(<PublishedGeoTiffPanel view={{...view,bundle}}/>);expect(screen.getByText('เลือกไฟล์อื่น').closest('details')).not.toHaveAttribute('open');
});
test('the box says which uploaded file is on the map and always has the way back',()=>{
 const onExit=vi.fn(),{rerender,container}=render(<PublishedGeoTiffPanel view={{source:'legacy',lddMode:true,lddShown:true,onExit,scope:{}}}/>);
 expect(screen.getByText('ไฟล์การใช้ที่ดินที่อัปโหลด')).toBeInTheDocument();expect(screen.queryByLabelText('ตัวชี้วัด')).not.toBeInTheDocument();
 fireEvent.click(screen.getByRole('button',{name:'กลับไปแผนที่ปกติ'}));expect(onExit).toHaveBeenCalledTimes(1);
 // แผนที่ปกติไม่มีกล่องนี้เลย จึงไม่มีอะไรไปบังปุ่มเลือกแผนที่
 rerender(<PublishedGeoTiffPanel view={{source:'legacy',lddMode:false,onExit,scope:{}}}/>);expect(container).toBeEmptyDOMElement();
});
