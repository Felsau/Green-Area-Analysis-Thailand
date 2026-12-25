"""CRS / encoding auto-detection for LDD uploads (gis_ldd_declare + routers.gis._ldd_declarations)."""
from __future__ import annotations

from contextlib import contextmanager
from io import BytesIO
import struct
import zipfile

from fastapi import HTTPException
import pytest

from gis_ldd_declare import crs_from_wkt, declarations, encoding_from_dbf
from gis_ldd_storage import LocalLddStore
from routers.gis import _ldd_declarations

GEOG_ESRI = ('GEOGCS["GCS_WGS_1984",DATUM["D_WGS_1984",SPHEROID["WGS_1984",6378137.0,298.257223563]],'
             'PRIMEM["Greenwich",0.0],UNIT["Degree",0.0174532925199433]]')


def geogcs_for(datum):
    out = GEOG_ESRI.replace('GCS_WGS_1984', f'GCS_{datum}').replace('D_WGS_1984', f'D_{datum}')
    if datum != 'WGS_1984':  # a real non-WGS84 datum never names the WGS 84 spheroid
        out = out.replace('SPHEROID["WGS_1984",6378137.0,298.257223563]', 'SPHEROID["Everest_1830_Modified",6377304.063,300.8017]')
    return out


def esri_utm(zone, datum='WGS_1984', hemi='N'):
    return (f'PROJCS["{datum}_UTM_Zone_{zone}{hemi}",' + geogcs_for(datum) +
            ',PROJECTION["Transverse_Mercator"],PARAMETER["False_Easting",500000.0],UNIT["Meter",1.0]]')


def test_crs_esri_utm_zones():
    assert crs_from_wkt(esri_utm(47)) == 'EPSG:32647'
    assert crs_from_wkt(esri_utm(48)) == 'EPSG:32648'


def test_crs_ogc_authority_wins():
    wkt = ('PROJCS["WGS 84 / UTM zone 48N",GEOGCS["WGS 84",DATUM["WGS_1984",SPHEROID["WGS 84",6378137,298.257223563]],'
           'PRIMEM["Greenwich",0],UNIT["degree",0.0174532925199433]],PROJECTION["Transverse_Mercator"],'
           'UNIT["metre",1],AUTHORITY["EPSG","32648"]]')
    assert crs_from_wkt(wkt) == 'EPSG:32648'


def test_crs_unsupported_authority_is_none():
    assert crs_from_wkt('PROJCS["x",GEOGCS["WGS 84"],UNIT["metre",1],AUTHORITY["EPSG","3857"]]') is None


def test_crs_three_d_esri_suffix_still_resolves():
    wkt = esri_utm(47) + ',VERTCS["EGM96_Geoid",VDATUM["EGM96_Geoid"],PARAMETER["Vertical_Shift",0.0],UNIT["Meter",1.0]]'
    assert crs_from_wkt(wkt) == 'EPSG:32647'


@pytest.mark.parametrize('wkt', [esri_utm(47, datum='Indian_1975'), esri_utm(46), esri_utm(47, hemi='S'),
                                 '', 'garbage', 'PROJCS[broken'])
def test_crs_rejected(wkt):
    assert crs_from_wkt(wkt) is None


def test_crs_geographic_wgs84():
    assert crs_from_wkt(GEOG_ESRI) == 'EPSG:4326'


# ---------------------------------------------------------------- DBF helpers
THAI = 'ที่ดินเกษตร ปลูกข้าว'


def make_dbf(values, width=60):
    """Minimal one-field dBase III file; values are already bytes."""
    values = list(values)
    header_len, record_len = 32 + 32 + 1, 1 + width
    head = struct.pack('<BBBBIHH20x', 3, 126, 1, 1, len(values), header_len, record_len)
    field = b'NAME'.ljust(11, b'\0') + b'C' + b'\0' * 4 + bytes([width]) + b'\0' * 15
    body = b''.join(b' ' + v.ljust(width, b' ') for v in values)
    return head + field + b'\x0d' + body


def test_dbf_encodings():
    assert encoding_from_dbf(make_dbf([THAI.encode('utf-8')])) == 'utf-8'
    assert encoding_from_dbf(make_dbf([THAI.encode('cp874')])) == 'cp874'
    assert encoding_from_dbf(make_dbf([b'FOREST A307'])) == 'utf-8'


def test_dbf_invalid_in_both_and_garbage():
    assert encoding_from_dbf(make_dbf([b'\xd2\x81\xff'])) is None
    assert encoding_from_dbf(b'') is None
    assert encoding_from_dbf(b'\x03' * 10) is None
    assert encoding_from_dbf(make_dbf([THAI.encode('cp874')])[:-20]) is None
    assert encoding_from_dbf(bytes(range(256)) * 3) is None


# ---------------------------------------------------------------- declarations
def zip_of(members):
    buffer = BytesIO()
    with zipfile.ZipFile(buffer, 'w') as archive:
        for name, data in members.items():
            archive.writestr(name, data)
    buffer.seek(0)
    return buffer


def test_declarations_with_cpg():
    found = declarations(zip_of({'LU_x_2568.shp': b'', 'LU_x_2568.dbf': make_dbf([THAI.encode('cp874')]),
                                 'LU_x_2568.prj': esri_utm(47), 'LU_x_2568.cpg': b'ANSI 874'}))
    assert (found.crs, found.encoding, found.has_cpg) == ('EPSG:32647', None, True)


def test_declarations_without_cpg_detects_encoding():
    found = declarations(zip_of({'LU_x.shp': b'', 'LU_x.dbf': make_dbf([THAI.encode('cp874')]), 'LU_x.prj': esri_utm(48)}))
    assert (found.crs, found.encoding, found.has_cpg) == ('EPSG:32648', 'cp874', False)


def test_declarations_picks_lu_layer_among_several():
    found = declarations(zip_of({'Boundary.shp': b'', 'Boundary.prj': esri_utm(48), 'Boundary.dbf': b'',
                                 'LU_x.shp': b'', 'LU_x.prj': esri_utm(47), 'LU_x.dbf': make_dbf([b'abc'])}))
    assert found.crs == 'EPSG:32647'
    assert found.encoding == 'utf-8'


def test_declarations_without_shapefile():
    found = declarations(zip_of({'readme.txt': b'hi'}))
    assert (found.crs, found.encoding, found.has_cpg) == (None, None, False)


def test_declarations_member_names_case_insensitive():
    found = declarations(zip_of({'lu_x_2568.SHP': b'', 'lu_x_2568.PRJ': esri_utm(47), 'lu_x_2568.DBF': make_dbf([b'abc'])}))
    assert (found.crs, found.encoding) == ('EPSG:32647', 'utf-8')


# ---------------------------------------------------------------- route helper
class StubStore:
    def __init__(self, members=None):
        self.members, self.calls = members, 0

    @contextmanager
    def open_object(self, sha256):
        self.calls += 1
        if self.members is None:
            raise AssertionError('store must not be opened')
        yield zip_of(self.members)


PKG = {'LU_x.shp': b'', 'LU_x.prj': esri_utm(47), 'LU_x.dbf': make_dbf([THAI.encode('cp874')])}
SHA = 'a' * 64


def test_explicit_values_do_not_open_the_store():
    store = StubStore()
    assert _ldd_declarations(store, SHA, 'EPSG:32648', 'utf-8') == ('EPSG:32648', 'utf-8')
    assert store.calls == 0


def test_crs_auto_undetectable_is_422():
    with pytest.raises(HTTPException) as caught:
        _ldd_declarations(StubStore({**PKG, 'LU_x.prj': esri_utm(47, datum='Indian_1975')}), SHA, 'auto', 'utf-8')
    assert caught.value.status_code == 422
    assert caught.value.detail['code'] == 'GIS_LDD_CRS_UNDETECTED'


def test_crs_auto_resolved_and_encoding_detected():
    assert _ldd_declarations(StubStore(PKG), SHA, 'auto', 'auto') == ('EPSG:32647', 'cp874')


def test_encoding_auto_with_cpg_stays_auto():
    assert _ldd_declarations(StubStore({**PKG, 'LU_x.cpg': b'ANSI 874'}), SHA, 'EPSG:32647', 'auto') == ('EPSG:32647', 'auto')


def test_encoding_auto_undetectable_stays_auto():
    bad = {**PKG, 'LU_x.dbf': make_dbf([b'\xd2\x81\xff'])}
    assert _ldd_declarations(StubStore(bad), SHA, 'EPSG:32647', 'auto') == ('EPSG:32647', 'auto')


@pytest.mark.parametrize('sha', ['', 'abc', 'g' * 64, 'A' * 64, '../x'])
def test_open_object_rejects_bad_checksum(sha):
    with pytest.raises(HTTPException) as caught:
        LocalLddStore.open_object(object.__new__(LocalLddStore), sha)
    assert caught.value.detail['code'] == 'GIS_LDD_INTEGRITY'
