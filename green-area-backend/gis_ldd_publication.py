"""Private Local Published provider. No legacy/GEE reads or cache mutations."""
from copy import deepcopy
from datetime import date
import json
from fastapi import HTTPException
from gis_publication import SourceIdentity
from gis_service import gis_error,safe_output
from ttl_cache import TTLCache

VERSION='ldd-publication-bytes-v1'
# ข้อมูล LDD ที่ทีมมีเป็นปี 2563-2568 · 10 ปีครอบคลุมทั้งหมดและจำกัดจำนวนคำถามต่อครั้ง
LATEST_YEARS=10
MAIN=[('U','ชุมชนและสิ่งปลูกสร้าง','e5534b'),('A','พื้นที่เกษตรกรรม','f2c94c'),
 ('F','พื้นที่ป่าไม้','1a9850'),('W','พื้นที่น้ำ','3d85c6'),('M','พื้นที่เบ็ดเตล็ด','9aa0a6')]

class LocalLddPublication:
    def __init__(self,runtime,store,verifier):
        if store.runtime is not runtime or not callable(verifier):raise ValueError('PRIVATE_LOCAL_VERIFIER_REQUIRED')
        self.runtime,self.store,self.verifier=runtime,store,verifier
        # Small projections only. Never cache pointer lookups or geometry. All
        # hits still follow fresh source/object SHA/size/lineage checks.
        self.summary_cache=TTLCache(60,32)

    def attest(self):
        if (getattr(self.runtime,'ldd_publication_enabled',False) is not True
            or self.runtime.sandbox_activation_enabled is not False
            or 39 not in self.runtime.require_ready().get('migration_versions',[])):
            raise gis_error(503,'GIS_LDD_PUBLICATION_DISABLED','ยังไม่เปิด Local LDD Publication')
        self.store.attest()

    def fresh_proof(self,info):
        """Caller holds immutable-store lock until the SQL mutation returns."""
        self.attest();candidate=info.get('candidate')
        if not info.get('ready_for_publication') or not info.get('certificate') or not candidate:
            raise gis_error(409,'GIS_PUBLICATION_NOT_READY','ฉบับข้อมูลยังไม่พร้อมเปิดใช้')
        files=self.store.read_files(info['prepare_request'],candidate['artifacts'])
        try:report=self.verifier({'prepare_request':info['prepare_request'],'candidate':candidate})
        except Exception:raise gis_error(409,'GIS_LDD_VERIFICATION_FAILED','ตรวจไฟล์จริงก่อนเปิดใช้ไม่สำเร็จ') from None
        if report!={**candidate,'verifier_version':VERSION}:
            raise gis_error(409,'GIS_LDD_VERIFICATION_FAILED','ไฟล์จริงไม่ตรงกับผลที่ตรวจไว้')
        self.store.read_files(info['prepare_request'],candidate['artifacts'])
        meta=files['ldd_summary']['metadata']
        identity=SourceIdentity(namespace='published',product='landuse',**{k:meta[k] for k in (
            'dataset_id','edition_id','validation_result_id','input_hash','source_sha256','province','data_year','month','method_version')})
        # Admission checks the same DTO shapes the Dashboard reads: the polled bundle within 2 MiB, and a
        # geometry layer with one feature per counted parcel (its size is bounded by the 20 MiB artifact limit).
        # A verified but unsupported artifact must not replace a good pointer.
        self.display_bundle(files,identity,'0'*64,2147483647,candidate['artifacts']['ldd_geometry'])
        self.display_geometry(files)
        return {'certificate_id':info['certificate']['id'],'report':report}

    def display_bundle(self,files,identity,snapshot,revision,geometry_artifact):
        # The geometry is not in the polled bundle: the Dashboard fetches it once per snapshot from
        # /published-ldd/geometry. Real provinces are 7-17 MB of geometry; the bundle is re-read every 10 s.
        bundle={'snapshot_id':snapshot,'dataset_revision':revision,'source_identity':identity.model_dump(mode='json'),
            'cache_namespace':identity.cache_namespace(),'coverage_mode':'validated_source_footprint',
            'complete_province_inventory':False,'local_only':True,
            'geometry_artifact':{'sha256':geometry_artifact.get('sha256'),'byte_size':geometry_artifact.get('byte_size')},
            'summary':files['ldd_summary'],'legend':[{'code':c,'name_th':n,'color':color} for c,n,color in MAIN]}
        if len(json.dumps(bundle,ensure_ascii=False).encode())>2*1024**2:
            raise gis_error(413,'GIS_LDD_DISPLAY_LIMIT','Published เกินขนาด Local MVP ไม่มีการตัด Geometry เงียบ ๆ')
        return bundle

    @staticmethod
    def display_geometry(files):
        geometry=files['ldd_geometry']
        if (not isinstance(geometry,dict) or geometry.get('type')!='FeatureCollection' or not isinstance(geometry.get('features'),list)
                or len(geometry['features'])!=files['ldd_summary']['feature_count']):
            raise gis_error(413,'GIS_LDD_DISPLAY_LIMIT','Geometry ไม่ครบตามจำนวนแปลง ไม่มีการตัด Geometry เงียบ ๆ')
        return deepcopy(geometry)

    def _published(self,service,actor,province,year):
        """Current packet plus verified files. Any byte/lineage failure revokes and fails closed."""
        self.attest();args={'p_actor':actor,'p_province':province,'p_year':year,'p_expected':None}
        info=service._rpc('gis_ldd_published_read',args)
        try:
            files=self.store.read_files(info['prepare_request'],info['candidate']['artifacts'])
            identity=SourceIdentity.model_validate(info['source_identity'])
            meta=files['ldd_summary']['metadata']
            for key in ('dataset_id','edition_id','validation_result_id','input_hash','source_sha256','province','data_year','month','method_version'):
                if meta[key]!=identity.model_dump(mode='json')[key]:raise ValueError('SOURCE_LINEAGE_CHANGED')
            if files['ldd_geometry']['metadata']!=meta or meta['complete_province_inventory'] is not False:
                raise ValueError('SOURCE_COVERAGE_CHANGED')
        except HTTPException:raise
        except (OSError,ValueError,KeyError,TypeError):
            service._rpc('gis_ldd_published_unavailable',{'p_actor':actor,'p_province':province,'p_year':year,
                'p_snapshot':info['snapshot_id'],'p_certificate':info['certificate_id']})
            raise gis_error(409,'GIS_LDD_PUBLISHED_UNAVAILABLE','ไฟล์ Published หายหรือเสียหาย ไม่มีการใช้ Legacy แทน') from None
        return args,info,files,identity,meta

    def latest(self,service,actor,province,today=None):
        """Newest year with a published edition. Reads the pointer only: files are checked when the bundle is read.

        ไล่ถามทีละปีจากปีนี้ย้อนหลัง LATEST_YEARS ปี เพราะ gis_ldd_published_read รับปีเดียว จึงไม่ต้องมี migration ใหม่
        ปีที่เปิดใช้แต่อ่านไม่ได้ (409) ต้องแจ้ง error ห้ามข้ามไปใช้ปีเก่ากว่าเงียบ ๆ
        """
        self.attest();newest=(today or date.today()).year
        for year in range(newest,newest-LATEST_YEARS,-1):
            try:info=service._rpc('gis_ldd_published_read',{'p_actor':actor,'p_province':province,'p_year':year,'p_expected':None})
            except HTTPException as error:
                if error.status_code==404 and error.detail.get('code')=='GIS_LDD_NOT_PUBLISHED':continue
                raise
            return {'province':province,'data_year':year,'snapshot_id':info['snapshot_id']}
        return {'province':province,'data_year':None,'snapshot_id':None}

    def bundle(self,service,actor,province,year):
        args,info,files,identity,meta=self._published(service,actor,province,year)
        cache_key=(identity.cache_namespace(),info['snapshot_id'],meta['input_revision'],
            *(info['candidate']['artifacts'][k]['sha256'] for k in ('ldd_geometry','ldd_summary')))
        cached=self.summary_cache.get(cache_key)
        if cached is None:
            cached=json.dumps({'summary':files['ldd_summary'],'legend':[{'code':c,'name_th':n,'color':color} for c,n,color in MAIN]},ensure_ascii=False)
            self.summary_cache.set(cache_key,cached)
        projection=json.loads(cached)
        bundle=self.display_bundle({**files,'ldd_summary':projection['summary']},identity,info['snapshot_id'],info['dataset']['revision'],
            info['candidate']['artifacts']['ldd_geometry'])
        service._rpc('gis_ldd_published_read',{**args,'p_expected':info['snapshot_id']})
        return safe_output(bundle)

    def geometry(self,service,actor,province,year,snapshot):
        """The geometry layer of exactly the snapshot the caller holds; never another one, never cached."""
        args,info,files,_,_=self._published(service,actor,province,year)
        if info['snapshot_id']!=snapshot:
            raise gis_error(409,'GIS_SOURCE_CHANGED','Published เปลี่ยนฉบับแล้ว กรุณาโหลดใหม่')
        geometry=self.display_geometry(files)
        service._rpc('gis_ldd_published_read',{**args,'p_expected':snapshot})
        return safe_output(geometry),info['candidate']['artifacts']['ldd_geometry']['sha256']
