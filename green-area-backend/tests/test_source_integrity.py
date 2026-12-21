"""Source-text hash scheme (LF/CRLF) and approved method definitions.

Pure local checks: no SDK, network, credentials or database.
"""
from __future__ import annotations

from dataclasses import replace
import hashlib
import json
from pathlib import Path
import re
import shutil
from types import MappingProxyType

import pytest

from gis_worker import method_registry as methods
from gis_worker import processing_provider as p
from gis_worker import provider
from gis_worker import source_integrity as si
from gis_worker.gee_contracts import METHODS, method_for

BACKEND = Path(__file__).resolve().parents[1]
LEGACY = {'gee_utils.py': 'gee_utils.py', 'ndvi_compute.py': 'routers/ndvi/compute.py', 'lst.py': 'routers/lst.py'}
# The reviewed legacy-v1 text (commit 7501cc8), frozen because main's 78f0219 replaced it on disk.
LEGACY_V1_SOURCES = Path(__file__).resolve().parent / 'legacy_v1_sources'
V1_SOURCE = {'gee_utils.py': 'gee_utils.py.txt', 'routers/ndvi/compute.py': 'ndvi_compute.py.txt',
             'routers/lst.py': 'lst.py.txt'}


def lf(raw):
    return raw.replace(b'\r\n', b'\n')


def crlf(raw):
    return lf(raw).replace(b'\n', b'\r\n')


def legacy_dir(tmp_path, convert=lambda raw: raw, edit=None, v1=False):
    for target, source in LEGACY.items():
        path = LEGACY_V1_SOURCES / V1_SOURCE[source] if v1 else BACKEND / source
        raw = convert(path.read_bytes())
        if edit and target in edit:
            raw = edit[target](raw)
        (tmp_path / target).write_bytes(raw)
    return tmp_path


def request(metric='ndvi', defn=None):
    from tests.test_processing_provider import request as make
    return make(metric=metric, defn=defn)


# ---- 1. scheme -------------------------------------------------------------

def test_same_text_lf_and_crlf_has_one_canonical_hash_but_two_raw_hashes():
    text = b'x = 1\nif x:\n    y = "a"\n'
    assert si.source_text_sha256(text) == si.source_text_sha256(crlf(text)) == hashlib.sha256(text).hexdigest()
    assert si.raw_sha256(text) != si.raw_sha256(crlf(text))
    assert si.legacy_crlf_sha256(text) == si.legacy_crlf_sha256(crlf(text)) == hashlib.sha256(crlf(text)).hexdigest()


@pytest.mark.parametrize('change', [
    lambda t: t.replace(b'= 1', b'= 2'),          # constant
    lambda t: t.replace(b'if x', b'if not x'),    # logic
    lambda t: t.replace(b'    y', b'     y'),     # whitespace is NOT normalised
    lambda t: t + b'# comment\n',                 # comments are NOT ignored
    lambda t: b'\xef\xbb\xbf' + t,                # BOM is NOT stripped
    lambda t: t.rstrip(b'\n'),                    # final newline counts
])
def test_any_real_text_change_still_changes_the_canonical_hash(change):
    text = b'x = 1\nif x:\n    y = "a"\n'
    assert si.source_text_sha256(change(text)) != si.source_text_sha256(text)
    assert si.source_text_sha256(crlf(change(text))) != si.source_text_sha256(text)


@pytest.mark.parametrize('raw', [b'a\rb\n', b'a\r', b'a\x00\n', b'\xff\xfe\n', 'é'.encode('latin-1')])
def test_lone_cr_nul_or_non_utf8_is_rejected_not_normalised(raw):
    with pytest.raises(si.SourceIntegrityError, match='SOURCE_TEXT_INVALID'):
        si.source_text_sha256(raw)
    assert si.verify(raw, si.raw_sha256(raw), si.SOURCE_TEXT_SCHEME) is False


def test_declared_scheme_is_exact_no_fallback_between_schemes():
    text = b'a\r\nb\r\n'
    assert si.verify(text, si.raw_sha256(text), si.RAW_BYTES_SCHEME)
    assert not si.verify(text, si.raw_sha256(text), si.SOURCE_TEXT_SCHEME)
    assert not si.verify(text, si.source_text_sha256(text), si.RAW_BYTES_SCHEME)
    with pytest.raises(si.SourceIntegrityError, match='HASH_SCHEME_UNKNOWN'):
        si.digest(text, 'sha256')


@pytest.mark.parametrize('name', ['ldd_valid.zip', 'ndvi_ready.tif'])
def test_raw_artifacts_reject_a_single_changed_byte_and_are_never_line_normalised(name):
    raw = (BACKEND / 'gis_worker/fixtures' / name).read_bytes()
    digest = si.raw_sha256(raw)
    for index in (0, len(raw) // 2, len(raw) - 1):
        changed = bytearray(raw)
        changed[index] ^= 1
        assert not si.verify(bytes(changed), digest, si.RAW_BYTES_SCHEME)
    if b'\n' in raw:
        assert not si.verify(raw.replace(b'\n', b'\r\n'), digest, si.RAW_BYTES_SCHEME)


# ---- 1b. legacy sources and the T3 registry on both checkouts ---------------

@pytest.mark.parametrize('convert', [lf, crlf], ids=['lf', 'crlf'])
def test_legacy_spec_and_numeric_results_identical_on_lf_and_crlf_checkouts(tmp_path, convert):
    root = legacy_dir(tmp_path, convert)
    spec, defn = p.legacy_spec(root, with_definition=True)
    assert defn is methods.LEGACY_V2
    assert spec == {'ndvi_bands': ['B8', 'B4'], 'cs_threshold': 0.6, 'reflectance_divisor': 10000,
                    'annual_cloud': 20, 'annual_cloud_fallback': 80, 'monthly_cloud': 20,
                    'monthly_cloud_fallback': 80, 'lst_cloud': 40, 'lst_mask_bits': [1, 2, 3, 4],
                    'lst_operations': [('multiply', 0.00341802), ('add', 149.0), ('subtract', 273.15)]}
    result = p.OfflineProcessingAdapter(legacy_root=root).compute(request())
    assert result['valid'] and result['statistics'] == {'valid_pixels': 2, 'mean': 0.4921, 'min': 0.4286, 'max': 0.5556}


@pytest.mark.parametrize('convert', [lf, crlf], ids=['lf', 'crlf'])
def test_recorded_v1_spec_and_numeric_results_identical_on_lf_and_crlf_checkouts(tmp_path, convert):
    root = legacy_dir(tmp_path, convert, v1=True)
    spec, defn = p.legacy_spec(root, with_definition=True)
    assert defn is methods.LEGACY_V1
    assert spec == {'ndvi_bands': ['B8', 'B4'], 'cs_threshold': 0.6, 'reflectance_divisor': 10000,
                    'annual_cloud': 20, 'annual_cloud_fallback': 80, 'monthly_cloud': 80, 'lst_cloud': 40,
                    'lst_mask_bits': [3, 4],
                    'lst_operations': [('multiply', 0.00341802), ('add', 149.0), ('subtract', 273.15)]}
    result = p.OfflineProcessingAdapter(legacy_root=root).compute(request(defn=methods.LEGACY_V1))
    assert result['valid'] and result['statistics'] == {'valid_pixels': 2, 'mean': 0.4921, 'min': 0.4286, 'max': 0.5556}


@pytest.mark.parametrize('convert', [lf, crlf], ids=['lf', 'crlf'])
@pytest.mark.parametrize('target,old,new', [
    ('gee_utils.py', b'0.00341802', b'0.00341803'),          # LST scale
    ('gee_utils.py', b'149.0', b'150.0'),                    # LST offset
    ('ndvi_compute.py', b"'B8', 'B4'", b"'B4', 'B8'"),       # NDVI band order
    ('lst.py', b'40', b'41'),                                # cloud filter
])
def test_formula_or_constant_change_is_rejected_on_both_checkouts(tmp_path, convert, target, old, new):
    source = (BACKEND / LEGACY[target]).read_bytes()
    assert old in source, 'test precondition: reviewed text contains the value'
    root = legacy_dir(tmp_path, convert, {target: lambda raw: raw.replace(old, new, 1)})
    with pytest.raises(p.ProcessingError, match='PROCESSING_LEGACY_SOURCE_CHANGED'):
        p.legacy_spec(root)


def test_mixed_or_lone_cr_legacy_file_is_rejected(tmp_path):
    root = legacy_dir(tmp_path, edit={'lst.py': lambda raw: lf(raw).replace(b'\n', b'\r', 3)})
    with pytest.raises(p.ProcessingError, match='PROCESSING_LEGACY_SOURCE_CHANGED'):
        p.legacy_spec(root)


@pytest.mark.parametrize('convert', [lf, crlf], ids=['lf', 'crlf'])
def test_t3_registry_text_verifies_on_both_checkouts_and_rejects_changes(tmp_path, monkeypatch, convert):
    root = provider.ROOT
    (tmp_path / 'registry.json').write_bytes(convert((root / 'registry.json').read_bytes()))
    (tmp_path / 'poc_validation.py').write_bytes(convert((root / 'poc_validation.py').read_bytes()))
    shutil.copytree(root / 'fixtures', tmp_path / 'fixtures')
    monkeypatch.setattr(provider, 'ROOT', tmp_path)
    assert provider.load_registry()['provider_build'] == provider.PROVIDER_BUILD
    raw = (tmp_path / 'registry.json').read_bytes()
    (tmp_path / 'registry.json').write_bytes(raw.replace(b'"synthetic_only": true', b'"synthetic_only": false'))
    with pytest.raises(provider.ProviderError, match='REGISTRY_INTEGRITY'):
        provider.load_registry()


def test_pinned_v0_registry_and_legacy_values_are_unchanged_and_bound_to_the_reviewed_text():
    # The historical values are not edited to make tests pass; they are derived.
    assert provider.REGISTRY_LEGACY_CRLF_SHA256 == 'a03a1fade69c0ca4df8d7ac7ad63c3b3c6af31444ef65f5773e5de7f56715cb9'
    raw = (provider.ROOT / 'registry.json').read_bytes()
    assert si.legacy_crlf_sha256(raw) == provider.REGISTRY_LEGACY_CRLF_SHA256
    assert si.source_text_sha256(raw) == provider.REGISTRY_SHA256
    assert p.LEGACY_SHA == {'gee_utils.py': 'd1f25fdca1c0562379d5f98002e9bea0a3c94d36f71df6bea45ec6bf94a9a175',
                            'ndvi_compute.py': '87b22a35e9dd610e6359f375de5dd9cfebd666bdcee28a22363179155b1febcd',
                            'lst.py': '748dcc2d6cc33108bdb7f07effadc2bcbb202e6436703fec68d7d0017004176f'}
    # legacy-v1 is bound whole-file to its reviewed text (frozen copy), unchanged.
    for path, legacy in methods.LEGACY_V1.legacy_identity:
        raw = (LEGACY_V1_SOURCES / V1_SOURCE[path]).read_bytes()
        assert si.legacy_crlf_sha256(raw) == legacy
        assert si.source_text_sha256(raw) == dict(methods.LEGACY_V1.approved_sources)[path]
    assert methods.LEGACY_V1.pinned_names == ()
    # legacy-v2 is bound function by function to the text on disk.
    v2 = methods.LEGACY_V2
    assert v2.source_hash_scheme == v2.legacy_identity_scheme == si.PYTHON_AST_SUBSET_SCHEME
    for path, legacy in v2.legacy_identity:
        raw = (BACKEND / path).read_bytes()
        assert si.ast_subset_sha256(raw, dict(v2.pinned_names)[path]) == legacy == dict(v2.approved_sources)[path]
    assert set(dict(methods.LEGACY_V1.legacy_identity).values()).isdisjoint(dict(v2.legacy_identity).values())


def _sql_methods(name):
    text = (BACKEND / 'migrations' / name).read_text(encoding='utf-8')
    return {doc['version']: doc for doc in map(json.loads, re.findall(r"'(\{\"version\".*?\})'::jsonb", text))}


def test_applied_migrations_still_pin_the_unchanged_v0_identity():
    sql035 = (BACKEND / 'migrations/035_gis_processing_offline.sql').read_text(encoding='utf-8')
    sql044 = (BACKEND / 'migrations/044_gis_live_foundation.sql').read_text(encoding='utf-8')
    for _, legacy in methods.LEGACY_V1.legacy_identity:
        assert legacy in sql035 and legacy in sql044


@pytest.mark.parametrize('migration,method_id', [('044_gis_live_foundation.sql', 'legacy-v1'),
                                                  ('053_gis_method_legacy_v2.sql', 'legacy-v2')])
def test_sql_gee_live_method_is_exactly_the_python_method(migration, method_id):
    docs = _sql_methods(migration)
    defn = methods.definition(method_id)
    assert set(docs) == set(defn.method_versions)
    for product in ('ndvi', 'lst'):
        for month in (0, 1):
            python = method_for(product, month, method_id).model_dump(mode='json')
            assert docs[python['version']] == python


def test_forward_migration_053_only_adds_v2_and_keeps_v1_files_untouched():
    sql053 = (BACKEND / 'migrations/053_gis_method_legacy_v2.sql').read_text(encoding='utf-8')
    sql043 = (BACKEND / 'migrations/043_gis_gee_mock_candidates.sql').read_text(encoding='utf-8')
    code = ' '.join(line for line in sql053.splitlines() if not line.lstrip().startswith('--'))
    assert 'legacy-v1' not in code  # v1 is never redefined, only referenced in comments
    assert "'-annual-legacy-v2' ELSE '-monthly-legacy-v2'" in sql053
    # The mock validator is the exact 043 body apart from the method version.
    old = sql043[sql043.index('CREATE FUNCTION gis.validate_gee_mock_case()'):]
    old = old[:old.index('END $f$;') + 8]
    new = sql053[sql053.index('CREATE OR REPLACE FUNCTION gis.validate_gee_mock_case()'):]
    new = new[:new.index('END $f$;') + 8]
    assert new == old.replace('CREATE FUNCTION', 'CREATE OR REPLACE FUNCTION').replace('-legacy-v1', '-legacy-v2')
    for _, legacy in methods.LEGACY_V2.legacy_identity:
        assert legacy in sql053


# ---- 2. approved method definitions -----------------------------------------

@pytest.mark.parametrize('method_id', ['legacy-v1', 'legacy-v2'])
def test_approved_legacy_definition_matches_the_contract_and_still_passes(method_id):
    defn = methods.definition(method_id)
    # Only the current definition (legacy-v2) may be requested; v1 is reject-only.
    assert METHODS == methods.CURRENT.method_versions == methods.LEGACY_V2.method_versions
    for version in defn.method_versions:
        assert methods.definition_for_version(version) is defn
    annual, monthly, lst = (method_for('ndvi', 0, method_id), method_for('ndvi', 1, method_id),
                            method_for('lst', 0, method_id))
    assert annual.collections == defn.collections['ndvi'] and lst.collections == defn.collections['lst']
    assert annual.bands == defn.bands['ndvi'] and lst.bands == defn.bands['lst']
    assert annual.units == defn.units['ndvi'] and lst.units == defn.units['lst']
    assert annual.clear_score_gte == defn.masks['ndvi_clear_score_gte']
    assert annual.scene_cloud_lt == defn.masks['ndvi_annual_scene_cloud_lt']
    assert annual.fallback_cloud_lt == defn.masks['ndvi_annual_fallback_cloud_lt']
    assert monthly.scene_cloud_lt == defn.masks['ndvi_monthly_scene_cloud_lt']
    assert monthly.fallback_cloud_lt == defn.masks.get('ndvi_monthly_fallback_cloud_lt')
    assert lst.scene_cloud_lt == defn.masks['lst_scene_cloud_lt'] and lst.qa_mask_bits == defn.masks['lst_qa_mask_bits']
    assert annual.reflectance_divisor == defn.scale_offset['ndvi_reflectance_divisor']
    assert (lst.st_multiplier, lst.st_offset_kelvin, lst.celsius_subtract) == (
        defn.scale_offset['lst_st_multiplier'], defn.scale_offset['lst_st_offset_kelvin'],
        defn.scale_offset['lst_celsius_subtract'])
    assert annual.composite == defn.reducers['ndvi'] and lst.composite == defn.reducers['lst']
    assert annual.legacy_sources == defn.legacy_identity
    assert defn.source_hash_scheme == (si.SOURCE_TEXT_SCHEME if method_id == 'legacy-v1'
                                       else si.PYTHON_AST_SUBSET_SCHEME) and defn.review_reference


@pytest.mark.parametrize('value', ['legacy-v3', 'ndvi-annual-legacy-v3', '', None, 'LEGACY-V1', 'LEGACY-V2'])
def test_unknown_method_fails_closed(value):
    with pytest.raises(methods.MethodError, match='PROCESSING_METHOD_UNREVIEWED'):
        methods.definition(value)
    with pytest.raises(methods.MethodError, match='PROCESSING_METHOD_UNREVIEWED'):
        methods.definition_for_version(value)


def test_unreviewed_definition_fails_closed(monkeypatch):
    draft = replace(methods.LEGACY_V2, method_id='legacy-v3', status='draft',
                    method_versions=('ndvi-annual-legacy-v3',))
    monkeypatch.setattr(methods, 'APPROVED', MappingProxyType({**methods.APPROVED, 'legacy-v3': draft}))
    with pytest.raises(methods.MethodError, match='PROCESSING_METHOD_UNREVIEWED'):
        methods.definition('legacy-v3')


def _v3(tmp_path, monkeypatch, *, approve=True):
    """A hypothetical reviewed v3: the Dashboard changed one constant after legacy-v2."""
    base = methods.CURRENT
    edit = {'gee_utils.py': lambda raw: raw.replace(b'0.00341802', b'0.00341801', 1)}
    root = legacy_dir(tmp_path, edit=edit)
    sources = {path: (root / name).read_bytes() for path, name in methods.LEGACY_FILE_NAMES.items()}
    v3 = replace(base, method_id='legacy-v3',
                 method_versions=tuple(v.replace('-v2', '-v3') for v in base.method_versions),
                 approved_sources=tuple((k, methods.source_digest(base, k, sources[k], base.source_hash_scheme))
                                        for k, _ in base.approved_sources),
                 legacy_identity=tuple((k, methods.source_digest(base, k, sources[k], base.legacy_identity_scheme))
                                       for k, _ in base.legacy_identity),
                 scale_offset=MappingProxyType({**base.scale_offset, 'lst_st_multiplier': 0.00341801}),
                 scientific_expected=MappingProxyType({**base.scientific_expected,
                     'lst_operations': (('multiply', 0.00341801), ('add', 149.0), ('subtract', 273.15))}),
                 review_reference='test-only', status='approved' if approve else 'draft')
    approved = {**methods.APPROVED, 'legacy-v3': v3} if approve else dict(methods.APPROVED)
    monkeypatch.setattr(methods, 'APPROVED', MappingProxyType(approved))
    return root, v3


def test_changed_source_without_a_new_reviewed_definition_is_rejected(tmp_path, monkeypatch):
    root, _ = _v3(tmp_path, monkeypatch, approve=False)
    with pytest.raises(p.ProcessingError, match='PROCESSING_LEGACY_SOURCE_CHANGED'):
        p.legacy_spec(root)


def test_new_definition_does_not_change_old_results_or_relabel_old_requests(tmp_path, monkeypatch):
    (tmp_path / 'v2').mkdir()
    (tmp_path / 'v3').mkdir()
    old_root = legacy_dir(tmp_path / 'v2')
    before = p.OfflineProcessingAdapter(legacy_root=old_root).compute(request('lst'))
    new_root, v3 = _v3(tmp_path / 'v3', monkeypatch)
    # v2 sources still resolve to v2 only, with identical results and identity.
    spec, defn = p.legacy_spec(old_root, with_definition=True)
    assert defn.method_id == 'legacy-v2'
    assert p.OfflineProcessingAdapter(legacy_root=old_root).compute(request('lst')) == before
    assert methods.legacy_identity_map(methods.LEGACY_V1) == p.LEGACY_SHA
    # v3 sources are a different, explicitly reviewed method ...
    assert p.legacy_spec(new_root, with_definition=True)[1].method_id == 'legacy-v3'
    # ... and an old (v2-pinned) request is never computed under v3.
    with pytest.raises(p.ProcessingError, match='PROCESSING_METHOD_UNREVIEWED'):
        p.OfflineProcessingAdapter(legacy_root=new_root).compute(request('lst'))


def test_real_v1_to_v2_step_keeps_v1_results_and_never_relabels(tmp_path):
    (tmp_path / 'v1').mkdir()
    (tmp_path / 'v2').mkdir()
    v1_root, v2_root = legacy_dir(tmp_path / 'v1', v1=True), legacy_dir(tmp_path / 'v2')
    old = request('lst', defn=methods.LEGACY_V1)
    assert p.legacy_spec(v1_root, with_definition=True)[1] is methods.LEGACY_V1
    assert p.legacy_spec(v2_root, with_definition=True)[1] is methods.LEGACY_V2
    assert p.OfflineProcessingAdapter(legacy_root=v1_root).compute(old)['valid'] is True
    with pytest.raises(p.ProcessingError, match='PROCESSING_METHOD_UNREVIEWED'):
        p.OfflineProcessingAdapter(legacy_root=v2_root).compute(old)


@pytest.mark.parametrize('base', ['legacy-v1', 'legacy-v2'])
def test_two_definitions_claiming_the_same_sources_is_ambiguous_and_fails_closed(tmp_path, monkeypatch, base):
    twin = replace(methods.definition(base), method_id='legacy-twin', method_versions=('x-twin',))
    monkeypatch.setattr(methods, 'APPROVED', MappingProxyType({**methods.APPROVED, 'legacy-twin': twin}))
    with pytest.raises(p.ProcessingError, match='PROCESSING_LEGACY_SOURCE_CHANGED'):
        p.legacy_spec(legacy_dir(tmp_path, v1=base == 'legacy-v1'))


@pytest.mark.parametrize('field', ['legacy_pipeline_sha256', 'processing_version'])
def test_approved_hashes_or_method_cannot_come_from_the_payload(field):
    value = request()
    value['manifest'][field] = {'gee_utils.py': '0' * 64} if field == 'legacy_pipeline_sha256' else 'legacy-v2'
    with pytest.raises(p.ProcessingError):
        p.check_request(value)
    for extra in ('approved_sources', 'method_definition', 'source_hash_scheme'):
        value = request()
        value['manifest'][extra] = 'payload'
        with pytest.raises(p.ProcessingError):
            p.check_request(value)


def test_definitions_are_immutable():
    with pytest.raises((AttributeError, TypeError)):
        methods.LEGACY_V1.approved_sources = ()
    with pytest.raises(TypeError):
        methods.APPROVED['legacy-v9'] = methods.LEGACY_V1
    with pytest.raises(TypeError):
        methods.LEGACY_V1.masks['lst_scene_cloud_lt'] = 99
    assert json.dumps(dict(methods.LEGACY_V1.scientific_expected), sort_keys=True)


# ---- 3. legacy-v2 is the only requestable method; v1 graphs stay reproducible ----

def test_v1_live_requests_are_rejected_and_v2_requests_accepted():
    from gis_worker.gee_live_injected import fixture
    from gis_worker.gee_live_contracts import Request
    from pydantic import ValidationError
    request, _, _ = fixture('d' * 12, product='lst')
    assert request.method_version == 'lst-annual-legacy-v2' and request.method.qa_mask_bits == (1, 2, 3, 4)
    with pytest.raises(ValidationError, match='GEE_LIVE_METHOD_MISMATCH'):
        Request.model_validate(request.model_dump(mode='json') | {'method_version': 'lst-annual-legacy-v1'})


@pytest.mark.parametrize('method_id,bit_args,lt_args', [
    ('legacy-v1', [(16,), (8,)], [80]),        # exact legacy-v1 graph: per-bit mask, monthly < 80 % only
    ('legacy-v2', [(30,)], [20, 80]),          # legacy-v2: one bitmask, monthly < 20 % falling back to < 80 %
])
def test_injected_graph_follows_the_reviewed_method(method_id, bit_args, lt_args):
    from datetime import date
    from types import SimpleNamespace
    from gis_worker.gee_live_bridge import _build_expression
    from gis_worker.gee_live_injected import GEOMETRY, InjectedSDK
    from gis_worker.gee_contracts import Period
    period = Period(year=2025, month=2, start=date(2025, 2, 1), end_exclusive=date(2025, 3, 1))
    calls = {}
    for product in ('lst', 'ndvi'):
        sdk = InjectedSDK()
        _build_expression(sdk, SimpleNamespace(product=product, period=period,
                                               method=method_for(product, 2, method_id)), GEOMETRY)
        calls[product] = sdk.calls
    # scale() is mapped over both Landsat collections (LC08, LC09)
    assert [args for name, args, _ in calls['lst'] if name.endswith('bitwiseAnd')] == bit_args * 2
    assert sorted(args[1] for name, args, _ in calls['ndvi'] if name.endswith('Filter.lt')) == lt_args


# ---- 4. legacy-v2 function-level binding (owner decision 5 Dec 2026) ---------

def _v2_sources(edit=None):
    raw = {path: (BACKEND / path).read_bytes() for path in methods.LEGACY_V2.source_paths()}
    for path, change in (edit or {}).items():
        raw[path] = change(raw[path])
    return raw


@pytest.mark.parametrize('path,change', [
    ('gee_utils.py', lambda raw: raw + b'\n# a new comment at the end of the file\n'),
    ('gee_utils.py', lambda raw: raw + b'\n\ndef unrelated_dashboard_helper(x):\n    return x * 2\n'),
    ('gee_utils.py', lambda raw: raw.replace(b'import ee\n', b'import ee\n\n# moved one line down\n\n', 1)),
    ('gee_utils.py', lambda raw: raw.replace(b'"""Mask ', b'"""Docstring wording changed. Mask ', 1)),
    ('routers/ndvi/compute.py', lambda raw: raw.replace(b'def compute_who_status(green_area_m2, population):',
                                                        b'def compute_who_status(green_area_m2, population, extra=None):', 1)),
    ('routers/lst.py', lambda raw: raw + b'\n\ndef another_endpoint_helper():\n    return None\n'),
    ('routers/lst.py', lambda raw: lf(raw).replace(b'\n', b'\r\n')),
])
def test_v2_binding_ignores_comments_docstrings_and_unrelated_code(tmp_path, path, change):
    sources = _v2_sources({path: change})
    assert sources[path] != (BACKEND / path).read_bytes(), 'test precondition: the file really changed'
    assert methods.match_sources(sources) is methods.LEGACY_V2
    root = tmp_path
    for repo_path, name in methods.LEGACY_FILE_NAMES.items():
        (root / name).write_bytes(sources[repo_path])
    assert p.legacy_spec(root, with_definition=True)[1] is methods.LEGACY_V2


@pytest.mark.parametrize('path,old,new', [
    ('gee_utils.py', b'_LANDSAT_CLOUD_BITS = (1, 2, 3, 4)', b'_LANDSAT_CLOUD_BITS = (2, 3, 4)'),   # used constant
    ('gee_utils.py', b'_CS_CLEAR_THRESHOLD = 0.6', b'_CS_CLEAR_THRESHOLD = 0.65'),                 # used constant
    ('gee_utils.py', b'S2_CLOUD_FILTER_FALLBACK_PCT = 80', b'S2_CLOUD_FILTER_FALLBACK_PCT = 70'),   # used constant
    ('gee_utils.py', b'.multiply(0.00341802)', b'.multiply(0.00341803)'),                           # used function body
    ('gee_utils.py', b"return round(v, 2) if v is not None else None", b"return round(v, 3) if v is not None else None"),
    ('routers/ndvi/compute.py', b"ndvi_raw.gt(0.3)", b"ndvi_raw.gt(0.25)"),                         # used function body
    ('routers/lst.py', b"ee.Filter.lt('CLOUD_COVER', 40)", b"ee.Filter.lt('CLOUD_COVER', 41)"),      # used function body
    ('routers/ndvi/compute.py', b'from gee_utils import (', b'from gee_utils_v9 import ('),          # where the helper comes from
])
def test_v2_binding_changes_when_a_used_constant_or_function_changes(path, old, new):
    raw = (BACKEND / path).read_bytes()
    assert raw.count(old) == 1, 'test precondition: the reviewed text contains the value once'
    sources = _v2_sources({path: lambda r: r.replace(old, new, 1)})
    names = dict(methods.LEGACY_V2.pinned_names)[path]
    assert si.ast_subset_sha256(sources[path], names) != dict(methods.LEGACY_V2.approved_sources)[path]
    with pytest.raises(methods.MethodError, match='PROCESSING_LEGACY_SOURCE_CHANGED'):
        methods.match_sources(sources)


@pytest.mark.parametrize('extra', [
    b'\nS2_CLOUD_FILTER_PCT = 30\n',                                  # a pinned name rebound later
    b'\n\ndef scale_lst(image):\n    return image\n',                # a pinned function shadowed
    b'\n\ndef _reset():\n    global S2_CLOUD_FILTER_PCT\n    S2_CLOUD_FILTER_PCT = 30\n',
])
def test_v2_binding_rejects_rebinding_a_pinned_name(extra):
    with pytest.raises(methods.MethodError, match='PROCESSING_LEGACY_SOURCE_CHANGED'):
        methods.match_sources(_v2_sources({'gee_utils.py': lambda raw: raw + extra}))


def test_ast_scheme_never_falls_back_to_a_whole_file_scheme():
    raw = (BACKEND / 'gee_utils.py').read_bytes()
    with pytest.raises(si.SourceIntegrityError, match='HASH_SCHEME_UNKNOWN'):
        si.digest(raw, si.PYTHON_AST_SUBSET_SCHEME)
    with pytest.raises(si.SourceIntegrityError, match='SOURCE_AST_INVALID'):
        si.ast_subset_sha256(raw, ('no_such_function',))


# ---- 5. migration 054: processing manifests carry the legacy-v2 labels -------

SQL054 = 'migrations/054_gis_processing_manifest_legacy_v2.sql'


def _sql054_labels():
    text = (BACKEND / SQL054).read_text(encoding='utf-8')
    found = re.findall(r"WHEN '(legacy-v[12])' THEN jsonb_build_object\('cloud_mask',CASE WHEN p_metric='ndvi' "
                       r"THEN '([^']+)' ELSE '([^']+)' END,'legacy_pipeline_sha256','(\{[^']+\})'::jsonb\)", text)
    return {method: {'ndvi': ndvi, 'lst': lst, 'identity': json.loads(identity)} for method, ndvi, lst, identity in found}


@pytest.mark.parametrize('method_id', ['legacy-v1', 'legacy-v2'])
def test_sql054_labels_are_exactly_the_python_manifest_labels(method_id):
    labels = _sql054_labels()
    assert set(labels) == {'legacy-v1', 'legacy-v2'}
    defn = methods.definition(method_id)
    for metric in ('ndvi', 'lst'):
        spec = p.source_spec(metric, 'standard', defn)
        assert labels[method_id][metric] == spec['cloud_mask']
        assert labels[method_id]['identity'] == spec['legacy_pipeline_sha256'] == methods.legacy_identity_map(defn)


def test_sql054_v1_labels_are_the_ones_035_wrote_and_v2_names_the_new_science():
    labels = _sql054_labels()
    sql035 = (BACKEND / 'migrations/035_gis_processing_offline.sql').read_text(encoding='utf-8')
    assert ("'cloud_mask',CASE WHEN p_metric='ndvi' THEN '%s' ELSE '%s' END"
            % (labels['legacy-v1']['ndvi'], labels['legacy-v1']['lst'])) in sql035
    assert json.dumps(labels['legacy-v1']['identity'], separators=(',', ':')) in sql035
    assert labels['legacy-v2']['lst'] == 'landsat-qa-bits1-2-3-4-scene40'
    assert labels['legacy-v2']['ndvi'].endswith('-monthly20-fallback80')


def test_sql054_keeps_the_048_catalog_check_and_053_guard():
    sql048 = (BACKEND / 'migrations/048_gis_gee_dashboard_processing.sql').read_text(encoding='utf-8')
    sql054 = (BACKEND / SQL054).read_text(encoding='utf-8')

    def body(text):
        start = text.index('CREATE OR REPLACE FUNCTION gis.check_processing_catalog()')
        return text[start:text.index('END $f$;', start) + 8]
    added = [line for line in body(sql054).splitlines() if line not in body(sql048).splitlines()]
    assert len(added) == 3 and added[0].lstrip().startswith('-- 054:')
    assert [line for line in body(sql054).splitlines() if line not in added] == body(sql048).splitlines()
    sha053 = hashlib.sha256((BACKEND / 'migrations/053_gis_method_legacy_v2.sql').read_bytes()).hexdigest()
    assert f"version=53 AND sha256='{sha053}'" in sql054
    code = ' '.join(line for line in sql054.splitlines() if not line.lstrip().startswith('--'))
    assert 'GIS_PROCESSING_METHOD_V1_REJECT_ONLY' in code and 'e.created_at<gis.u054_v2_cutover()' in code


def test_legacy_v2_scientific_review_is_recorded():
    v2 = methods.LEGACY_V2
    assert v2.scientific_reviewer == 'team leader (owner sign-off 2026-12-05)'
    assert '78f0219' in v2.review_reference and v2.status == 'approved'
    doc = (BACKEND.parent / 'docs/gis/method-review-contract.md').read_text(encoding='utf-8')
    assert 'team leader (owner sign-off 2026-12-05)' in doc and '78f0219' in doc
