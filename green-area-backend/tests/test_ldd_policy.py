"""ldd-policy-v2 pure rules: field profiles, code parsing, tiers. No native GIS."""
from types import MappingProxyType

import pytest

from gis_worker import ldd_policy as policy

LEGEND = {'U101': [1, 'x', 'x'], 'A101': [2, 'x', 'x'], 'A300': [2, 'x', 'x'], 'A400': [2, 'x', 'x'],
          'A300/A400': [2, 'x', 'x'], 'F100': [3, 'x', 'x'], 'W101': [4, 'x', 'x'], 'M101': [5, 'x', 'x']}
CLASSES = policy.main_classes(LEGEND)


def test_legend_pairing_is_derived_and_must_be_consistent():
    assert dict(CLASSES) == {'U': 1, 'A': 2, 'F': 3, 'W': 4, 'M': 5}
    with pytest.raises(policy.PolicyError, match='VALIDATION_ASSET_INVALID'):
        policy.main_classes({**LEGEND, 'U102': [2, 'x', 'x']})
    with pytest.raises(policy.PolicyError, match='VALIDATION_ASSET_INVALID'):
        policy.main_classes({'U101': [1, 'x', 'x']})


@pytest.mark.parametrize('names,mapping', [
    (['LUL1_CODE', 'LU_CODE', 'Shape_Area', 'OTHER'], {'main_code': 'LUL1_CODE', 'lu_code': 'LU_CODE', 'declared_area': 'Shape_Area'}),
    (['lul1_code', 'Lu_Code', 'SHAPE_AREA'], {'main_code': 'lul1_code', 'lu_code': 'Lu_Code', 'declared_area': 'SHAPE_AREA'}),
])
def test_profile_maps_actual_names_and_records_them(names, mapping):
    assert policy.resolve_profile(names) == ('ldd-lu-text-v1', mapping)


@pytest.mark.parametrize('names,code', [
    (['LUL1_CODE', 'LU_CODE'], 'ATTRIBUTES_MISSING'),
    (['LUL1_CODE', 'LU_CODE', 'AREA'], 'ATTRIBUTES_MISSING'),       # no guessing that AREA is Shape_Area
    (['LUL1_CODE', 'LU_CODE', 'Shape_Area', 'SHAPE_AREA'], 'FIELD_NAME_AMBIGUOUS'),
])
def test_missing_or_duplicate_fields_are_rejected(names, code):
    with pytest.raises(policy.PolicyError, match=code):
        policy.resolve_profile(names)


def test_two_matching_profiles_are_ambiguous_not_preferred(monkeypatch):
    twin = MappingProxyType({**policy.FIELD_PROFILES['ldd-lu-text-v1'],
                             'roles': MappingProxyType({'main_code': 'LUL1_CODE', 'lu_code': 'LU_CODE', 'declared_area': 'Shape_Area'})})
    monkeypatch.setattr(policy, 'FIELD_PROFILES', MappingProxyType({**policy.FIELD_PROFILES, 'twin-v1': twin}))
    with pytest.raises(policy.PolicyError, match='FIELD_MAPPING_AMBIGUOUS'):
        policy.resolve_profile(['LUL1_CODE', 'LU_CODE', 'Shape_Area'])


def test_declared_area_units_are_only_those_the_profile_states():
    assert policy.declared_area_units('ldd-lu-text-v1', 'EPSG:32647') == 'm2'
    assert policy.declared_area_units('ldd-lu-text-v1', 'EPSG:4326') is None
    for profile in ('ldd-lu-area-sqm-v1', 'ldd-lu-id-l1-area-sqm-v1'):
        assert policy.declared_area_units(profile, 'EPSG:32647') == 'm2'
        assert policy.declared_area_units(profile, 'EPSG:4326') is None


# Field names of the real LDD land-use layouts (42 layers, 2564-2568, central and northern region), read from
# the DBF headers of the packages on 2026-11-07. Every layout must match one profile or none, never two.
_EVERY_LAYER = ('LU_DES', 'LU_DES_EN', 'LU_DES_TH', 'LU_ID_L1', 'LU_ID_L2', 'LU_ID_L3')
V1, SQM, ID_L1 = 'ldd-lu-text-v1', 'ldd-lu-area-sqm-v1', 'ldd-lu-id-l1-area-sqm-v1'
REAL_LAYOUTS = [
    ('LPG LPN MHS PLK TAK 2564 SBR 2566', ('LUL1_CODE', 'LUL2_CODE', 'LU_CODE', 'RAI', 'SHAPE_AREA'), V1),
    ('CRI PCK PRE STI 2564', ('LUL1_CODE', 'LUL2_CODE', 'LU_CODE', 'OBJECTID', 'RAI', 'SHAPE_AREA'), V1),
    ('NSN UTI 2564', ('LUL1_CODE', 'LUL2_CODE', 'LU_CODE', 'OBJECTID', 'RAI', 'SHAPE_AREA', 'SHAPE_LENG'), V1),
    ('UTT 2564', ('LUL1_CODE', 'LUL2_CODE', 'LU_CODE', 'OBJECTID', 'ORIG_FID', 'SHAPE_AREA', 'SHAPE_LENG'), V1),
    ('BKK 2566', ('LUL1_CODE', 'LUL2_CODE', 'LU_CODE', 'OBJECTID_1', 'RAI', 'SHAPE_AREA', 'SHAPE_LENG'), V1),
    # 2567: both Shape_Area and AREA_SQM; the 2568 profiles must not claim them.
    ('CBI KPT NAN PYO RYG SKN 2567', ('AREA_RAI', 'AREA_SQM', 'LUL1_CODE', 'LUL2_CODE', 'LU_CODE', 'SHAPE_AREA'), V1),
    ('CCO NBI NPT SPK 2567', ('AREA_RAI', 'AREA_SQM', 'LUL1_CODE', 'LUL2_CODE', 'LU_CODE', 'SHAPE_AREA', 'SHAPE_LENG'), V1),
    ('CNT 2567', ('AREA_RAI', 'AREA_SQ', 'LUL1_CODE', 'LUL2_CODE', 'LU_CODE67', 'LU_CODE', 'LU_DES67',
                  'SHAPE_AREA', 'SHAPE_LENG'), V1),
    # AREA_SQM only, with LUL1_CODE.
    ('AYU PRI 2568 CMI 2567', ('AREA_RAI', 'AREA_SQM', 'LUL1_CODE', 'LUL2_CODE', 'LU_CODE'), SQM),
    ('KRI SRI TRT 2568', ('AREA_RAI', 'AREA_SQM', 'LUL1_CODE', 'LUL2_CODE', 'LU_CODE', 'ORIG_FID'), SQM),
    ('NYK PBI SKM 2568', ('AREA_RAI', 'AREA_SQM', 'LUL1_CODE', 'LUL2_CODE', 'LU_CODE68', 'LU_CODE', 'LU_DES68', 'ORIG_FID'), SQM),
    ('SPB 2568', ('AREA_RAI', 'AREA_SQM', 'LAYOUT', 'LUL1_CODE', 'LUL2_CODE', 'LU_CODE', 'OBJECTID'), SQM),
    # AREA_SQM only, no LUL1_CODE: the main class comes from LU_ID_L1.
    ('CTI PTE RBR SKW 2568', ('AREA_RAI', 'AREA_SQM', 'LUL2_CODE', 'LU_CODE'), ID_L1),
    ('PKN 2568', ('AREA_RAI', 'AREA_SQM', 'LUL2_CODE', 'LU_CODE', 'ORIG_FID'), ID_L1),
    ('ATG 2568', ('AREA_RAI', 'AREA_SQM', 'LU_CODE'), ID_L1),
    # No declared area at all: refused, never guessed from RAI.
    ('PNB 2564', ('LUL1_CODE', 'LUL2_CODE', 'LU_CODE', 'RAI', 'SHAPE_LENG'), 'ATTRIBUTES_MISSING'),
]


@pytest.mark.parametrize('fields,expected', [row[1:] for row in REAL_LAYOUTS], ids=[row[0] for row in REAL_LAYOUTS])
def test_every_real_ldd_layout_matches_one_profile_at_most(fields, expected):
    names = list(fields) + list(_EVERY_LAYER)
    if expected == 'ATTRIBUTES_MISSING':
        with pytest.raises(policy.PolicyError, match=expected):
            policy.resolve_profile(names)
    else:
        assert policy.resolve_profile(names)[0] == expected


def test_2568_profiles_map_their_own_fields_and_never_lul1_and_level_1_together():
    _, mapping = policy.resolve_profile(['lu_id_l1', 'LU_CODE', 'Area_Sqm'])
    assert mapping == {'main_code': 'lu_id_l1', 'lu_code': 'LU_CODE', 'declared_area': 'Area_Sqm'}
    assert policy.resolve_profile(['LUL1_CODE', 'LU_ID_L1', 'LU_CODE', 'AREA_SQM'])[1]['main_code'] == 'LUL1_CODE'
    for profile in policy.FIELD_PROFILES.values():   # each one names its source and review
        assert profile['provenance'] and profile['review_reference'].startswith('docs/gis/ldd-field-policy.md#')


@pytest.mark.parametrize('text,codec', [
    ('ANSI 874', 'cp874'), ('ansi  874', 'cp874'), (' ANSI 874 ', 'cp874'),
    ('ANSI 1252', None), ('ANSI874', None), ('874', None), ('UTF-8', None), (None, None),
])
def test_only_listed_cpg_aliases_are_translated(text, codec):
    assert policy.cpg_alias(text) == codec


PRJ_2D = ('PROJCS["WGS_1984_UTM_Zone_47N",GEOGCS["GCS_WGS_1984",DATUM["D_WGS_1984",SPHEROID["WGS_1984",6378137.0,'
          '298.257223563]],PRIMEM["Greenwich",0.0],UNIT["Degree",0.0174532925199433]],PROJECTION["Transverse_Mercator"],'
          'PARAMETER["False_Easting",500000.0],PARAMETER["False_Northing",0.0],PARAMETER["Central_Meridian",99.0],'
          'PARAMETER["Scale_Factor",0.9996],PARAMETER["Latitude_Of_Origin",0.0],UNIT["Meter",1.0]]')
VERT = ('VERTCS["WGS_1984",DATUM["D_WGS_1984",SPHEROID["WGS_1984",6378137.0,298.257223563]],'
        'PARAMETER["Vertical_Shift",0.0],PARAMETER["Direction",1.0],UNIT["Meter",1.0]]')


@pytest.mark.parametrize('text,expected', [
    (PRJ_2D + ',' + VERT, PRJ_2D),                       # as written in the real Ang Thong 2568 .prj
    (PRJ_2D + ',\r\n' + VERT + '\n', PRJ_2D),
    ('PROJCS["UTM, 47N",UNIT["Meter",1.0]],' + VERT, 'PROJCS["UTM, 47N",UNIT["Meter",1.0]]'),   # comma in a name
    (PRJ_2D, None),                                      # plain 2D: checked as written
    ('COMPD_CS["x",' + PRJ_2D + ',' + VERT + ']', None),  # a real compound CRS is not split
    (VERT + ',' + PRJ_2D, None),
    (PRJ_2D + ',' + VERT + ',' + VERT, None),
    (PRJ_2D[:-1] + ',' + VERT, None),                    # unbalanced
    (PRJ_2D + ',' + VERT.replace('VERTCS', 'GEOGCS'), None),
    (PRJ_2D.replace('UNIT["Meter",1.0]]', VERT + ']') + ',' + VERT, None),
    (None, None),
])
def test_only_a_trailing_vertical_system_is_split_off(text, expected):
    assert policy.horizontal_wkt(text) == expected


def test_reading_a_variant_of_cpg_or_prj_is_a_minor_warning():
    assert {'CPG_ENCODING_ALIAS', 'CRS_VERTICAL_IGNORED'} <= policy.MINOR
    assert policy.outcome({}, {'CPG_ENCODING_ALIAS': 1}) == 'accepted_with_warnings'


@pytest.mark.parametrize('lu,main,expected,normalised,reason', [
    ('U101', 'U', 'U', False, None),
    (' U101 ', ' U ', 'U', False, None),
    ('A101', 2, 'A', False, None),
    ('A101', 2.0, 'A', True, None),
    ('A101', '2', 'A', True, None),
    ('A300/A400', 'A', 'A', False, None),
    ('A101', 2.5, None, False, 'MAIN_CODE_UNRECOGNISED'),
    ('A101', True, None, False, 'MAIN_CODE_UNRECOGNISED'),
    ('A101', 'X', None, False, 'MAIN_CODE_UNRECOGNISED'),
    ('A101', 9, None, False, 'MAIN_CODE_UNRECOGNISED'),
    ('A101', 'U', None, False, 'LU_CODE_MAIN_CONFLICT'),
    ('U999', 'U', None, False, 'LU_CODE_NOT_IN_LEGEND'),
    ('U101/U999', 'U', None, False, 'LU_CODE_NOT_IN_LEGEND'),
    (2101, 2, None, False, 'NUMERIC_CODE_NO_APPROVED_CROSSWALK'),
    (2101.0, 2, None, False, 'NUMERIC_CODE_NO_APPROVED_CROSSWALK'),
    ('2101', 2, None, False, 'NUMERIC_CODE_NO_APPROVED_CROSSWALK'),
    (None, 'U', None, False, 'LU_CODE_UNRECOGNISED'),
    ('bogus/x', 'U', None, False, 'LU_CODE_UNRECOGNISED'),
])
def test_code_rules_text_integer_float_numeric_string(lu, main, expected, normalised, reason):
    result = policy.classify(lu, main, LEGEND, CLASSES)
    assert result['classification'] == expected and result['reason'] == reason
    if expected:
        assert result['normalised'] is normalised


@pytest.mark.parametrize('lu,main,expected,reason', [
    ('A300+A400', 'A', 'A', None),                        # "+" reads as "/" when every part is of the parcel's class
    (' A300+A400+A101 ', ' A ', 'A', None),
    ('A300+A400', 'U', None, 'LU_CODE_MAIN_CONFLICT'),    # right codes, wrong class for the parcel
    ('A300+U101', 'A', None, 'LU_CODE_MAIN_CONFLICT'),    # a "+" joining classes is never guessed
    ('A300+U101', 'U', None, 'LU_CODE_MAIN_CONFLICT'),
    ('A300+A999', 'A', None, 'LU_CODE_NOT_IN_LEGEND'),
    ('A300/A400+A101', 'A', None, 'LU_CODE_UNRECOGNISED'),   # the two separators are never mixed in one value
    ('A300+', 'A', None, 'LU_CODE_UNRECOGNISED'),
])
def test_a_plus_between_codes_is_a_composite_only_inside_one_class(lu, main, expected, reason):
    result = policy.classify(lu, main, LEGEND, CLASSES)
    assert result['classification'] == expected and result['reason'] == reason
    assert result['plus_separator'] is (expected is not None)
    if '+' in lu and reason != 'LU_CODE_UNRECOGNISED':
        assert result['composite'] is True


def test_the_slash_reading_does_not_set_the_plus_flag_and_plus_has_a_minor_code():
    assert policy.classify('A300/A400', 'A', LEGEND, CLASSES)['plus_separator'] is False
    assert policy.classify('A101', 'A', LEGEND, CLASSES)['plus_separator'] is False
    assert 'COMPOSITE_PLUS_SEPARATOR' in policy.MINOR
    assert policy.outcome({}, {'COMPOSITE_PLUS_SEPARATOR': 3}) == 'accepted_with_warnings'


def test_unknown_and_composite_values_are_kept_for_audit():
    result = policy.classify('U101/U999', 'U', LEGEND, CLASSES)
    assert result['composite'] is True and result['code_key'] == 'U101/U999'
    assert policy.classify(2101, 2, LEGEND, CLASSES)['code_key'] == '2101'
    assert policy.classify(None, 2, LEGEND, CLASSES)['code_key'] == 'null'
    assert len(policy.classify('U' * 500, 'U', LEGEND, CLASSES)['code_key']) == 40


def test_no_numeric_crosswalk_is_approved_without_provenance():
    assert dict(policy.CROSSWALKS) == {}


@pytest.mark.parametrize('inside,minor,review,share,expected', [
    (True, True, True, 0, None),
    (False, True, True, 0, 'BOUNDARY_OUTSIDE_MINOR'),
    (False, False, True, 0.01, 'BOUNDARY_OUTSIDE_REVIEW_REQUIRED'),
    (False, False, True, 0.2, 'OUTSIDE_PROVINCE'),
    (False, False, False, 0.0, 'OUTSIDE_PROVINCE'),
])
def test_boundary_tiers(inside, minor, review, share, expected):
    assert policy.boundary_tier(inside, minor, review, share) == expected


@pytest.mark.parametrize('before,after,kind,valid,empty,expected', [
    (10000, 10000, 'Polygon', True, False, None),
    (10000, 10000.5, 'MultiPolygon', True, False, None),
    (10000, 10020, 'Polygon', True, False, 'GEOMETRY_REPAIR_AREA_CHANGED'),
    (0, 5000, 'MultiPolygon', True, False, 'GEOMETRY_REPAIR_AREA_CHANGED'),
    (10000, 10000, 'GeometryCollection', True, False, 'GEOMETRY_REPAIR_TYPE_CHANGED'),
    (10000, 10000, 'LineString', True, False, 'GEOMETRY_REPAIR_TYPE_CHANGED'),
    (10000, 0, 'Polygon', True, True, 'GEOMETRY_INVALID'),
    (10000, 10000, 'Polygon', False, False, 'GEOMETRY_INVALID'),
])
def test_repair_acceptance(before, after, kind, valid, empty, expected):
    assert policy.repair_accepted(before, after, kind, valid, empty) == expected


def test_repair_limits_and_declared_area_tiers():
    assert not policy.repair_limit_exceeded(10, 20, 0.0, 1000.0)
    assert policy.repair_limit_exceeded(11, 20, 0.0, 1000.0)
    assert not policy.repair_limit_exceeded(100, 10000, 0.5, 1e6)
    assert policy.repair_limit_exceeded(101, 10000, 0.5, 1e6)
    assert policy.repair_limit_exceeded(1, 10000, 500.0, 1e6)
    assert policy.declared_area_tier(10000, 10000.5) is None
    assert policy.declared_area_tier(10050, 10000) == 'AREA_DECLARED_MINOR_DIFF'
    assert policy.declared_area_tier(11000, 10000) == 'AREA_DECLARED_MISMATCH_REVIEW_REQUIRED'


@pytest.mark.parametrize('errors,warnings,expected', [
    ({}, {}, 'accepted'),
    ({}, {'GEOMETRY_REPAIRED': 1}, 'accepted_with_warnings'),
    ({'UNKNOWN_CODE_REVIEW_REQUIRED': 1}, {}, 'review_required'),
    ({'UNKNOWN_CODE_REVIEW_REQUIRED': 1, 'OUTSIDE_PROVINCE': 1}, {}, 'rejected'),
    ({'SHAPEFILE_READ_ERROR': 1}, {}, 'rejected'),
])
def test_outcome_categories(errors, warnings, expected):
    assert policy.outcome(errors, warnings) == expected


def test_policy_codes_fit_the_migration_034_report_pattern():
    import re
    for code in policy.FATAL | policy.REVIEW | policy.MINOR:
        assert re.fullmatch(r'[A-Z0-9_]{1,60}', code)
    assert not (policy.FATAL & policy.REVIEW) and not (policy.MINOR & (policy.FATAL | policy.REVIEW))


PAKCHONG_TAMBONS = [
    (177300651, 4494495), (121390889, 280665), (155873096, 2340872), (142707071, 0),
    (384242879, 4511120), (163584965, 6694), (127341885, 0), (109818830, 0),
    (107620038, 0), (111229301, 0), (106352700, 0), (221883960, 5169406),
]


def _read_057():
    from pathlib import Path
    return (Path(__file__).resolve().parents[1] / 'migrations/057_gis_ldd_outside_set.sql').read_text(encoding='utf-8')


def _policy_from_057():
    import re
    sql = _read_057()
    match = re.search(
        r"CREATE FUNCTION gis\.ldd_outside_policy\(\).*?SELECT jsonb_build_object\('share_max'\s*,\s*([0-9.]+)\s*,\s*'min_m2'\s*,\s*([0-9.]+)\)",
        sql,
        re.DOTALL,
    )
    assert match is not None
    return {'share_max': float(match.group(1)), 'min_m2': float(match.group(2))}


def test_set_outside_full_partial_missing_audit_and_c21_pakchong():
    outside_policy = _policy_from_057()
    assert policy.set_outside([], outside_policy) == (None, False, [])
    # Full set and partial set (case a): combined share <= 1% passes even if one part > 1%.
    share, flagged, reasons = policy.set_outside([
        {'total_area_m2': 1_000_000, 'outside_area_m2': 15_000},
        {'total_area_m2': 1_000_000, 'outside_area_m2': 0},
    ], outside_policy)
    assert share == pytest.approx(0.0075) and not flagged and reasons == []
    # Combined > 1% AND > 10,000 m2 is flagged; combined > 1% but <= 10,000 m2 stays unflagged.
    share, flagged, reasons = policy.set_outside([
        {'total_area_m2': 1_000_000, 'outside_area_m2': 8_000},
        {'total_area_m2': 1_000_000, 'outside_area_m2': 14_000},
    ], outside_policy)
    assert share == pytest.approx(0.011) and flagged and reasons == ['BOUNDARY_OUTSIDE_AREA_REVIEW_REQUIRED']
    share, flagged, reasons = policy.set_outside([{'total_area_m2': 50_000, 'outside_area_m2': 5_000}], outside_policy)
    assert share == pytest.approx(0.1) and not flagged and reasons == []
    # C21 Pak Chong 12 tambons: 4 individual files exceed 1%, combined set is ~0.8709% (< 1%).
    assert sum(policy.set_outside([{'total_area_m2': t, 'outside_area_m2': o}], outside_policy)[1] for t, o in PAKCHONG_TAMBONS) == 4
    share, flagged, reasons = policy.set_outside([
        {'total_area_m2': t, 'outside_area_m2': o} for t, o in PAKCHONG_TAMBONS
    ], outside_policy)
    assert share == pytest.approx(16803252 / 1929346264)
    assert share < 0.01 and not flagged and reasons == []
    # Missing audit on any counted part flags SET_AREA_UNKNOWN.
    _, flagged, reasons = policy.set_outside([
        {'total_area_m2': 1_000_000, 'outside_area_m2': 0},
        {'total_area_m2': 500_000, 'outside_area_m2': None},
    ], outside_policy)
    assert flagged and reasons == ['SET_AREA_UNKNOWN']
    _, flagged, reasons = policy.set_outside([
        {'total_area_m2': 1_000_000, 'outside_area_m2': 20_000},
        {'total_area_m2': 500_000, 'outside_area_m2': None},
    ], outside_policy)
    assert flagged and set(reasons) == {'BOUNDARY_OUTSIDE_AREA_REVIEW_REQUIRED', 'SET_AREA_UNKNOWN'}


def test_outside_policy_single_source_of_truth_in_057():
    import re
    sql = _read_057()
    policy_fn = re.search(r'CREATE FUNCTION gis\.ldd_outside_policy\(\).*?\$f\$;', sql, re.DOTALL)
    assert policy_fn is not None
    assert re.search(r"'share_max'\s*,\s*0\.01\s*,\s*'min_m2'\s*,\s*10000\b", policy_fn.group(0))
    rest = sql[:policy_fn.start()] + sql[policy_fn.end():]
    assert not re.search(r'(?<![0-9.])0\.01(?![0-9])', rest)
    assert not re.search(r'(?<![0-9])10000(?![0-9])', rest)
    for fn_name in ('queue_protocol_kind', 'ldd_prepare_packet', 'ldd_set_outside'):
        body = re.search(rf'CREATE FUNCTION gis\.{fn_name}\(.*?\$f\$;', sql, re.DOTALL)
        assert body is not None and 'gis.ldd_outside_policy()' in body.group(0)


def test_python_outside_policy_has_no_constants_and_uses_sql_values():
    sql_policy = _policy_from_057()
    assert not hasattr(policy, 'DATASET_OUTSIDE_SHARE_MAX')
    assert not hasattr(policy, 'DATASET_OUTSIDE_MIN_M2')
    summary = policy.policy_summary(sql_policy)
    assert summary['dataset_outside_share_max'] == sql_policy['share_max']
    assert summary['dataset_outside_min_m2'] == sql_policy['min_m2']
    sample = [{'total_area_m2': 1_000_000, 'outside_area_m2': 20_000}]
    assert policy.set_outside(sample, sql_policy)[1:] == (True, ['BOUNDARY_OUTSIDE_AREA_REVIEW_REQUIRED'])
    assert policy.set_outside(sample, {'share_max': 0.05, 'min_m2': sql_policy['min_m2']})[1:] == (False, [])
    assert policy.set_outside(sample, {'share_max': sql_policy['share_max'], 'min_m2': 50_000})[1:] == (False, [])


def test_migration_057_set_rules_and_prepare_change_detection():
    import re
    sql = _read_057()
    worker_fn = re.search(r'CREATE FUNCTION gis\.ldd_prepare_worker\(.*?\$f\$;', sql, re.DOTALL)
    assert worker_fn is not None
    wbody = worker_fn.group(0)
    assert 'GIS_SET_CHANGED_DURING_PREPARE' in wbody
    assert re.search(r"error_code\s*=\s*'transient'", wbody)
    set_fn = re.search(r'CREATE FUNCTION gis\.ldd_set_outside\(.*?\$f\$;', sql, re.DOTALL)
    assert set_fn is not None
    sbody = set_fn.group(0)
    assert 'gis.ldd_uploads' in sbody and 'u.created_at' in sbody
    assert 'withdrawn' in sbody
    for token in ('SET_PART_FAILED', 'failed_files', 'part_status', 'withdrawn_parts'):
        assert token in sbody
    assert 'OUTSIDE_PROVINCE' not in sql
