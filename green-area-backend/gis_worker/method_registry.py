"""Approved NDVI/LST method definitions (code-reviewed, never from API payload).

A definition is the minimum a scientific review signs off on: the method
versions it covers, the source hash scheme and the approved source hashes, the
collections, bands, masks, scale/offset, reducers, units, the scientific values
the legacy sources must still express, and the review reference.

Rules
* Only definitions in ``APPROVED`` exist. Unknown or unreviewed methods fail
  closed (``PROCESSING_METHOD_UNREVIEWED``); there is no "latest" fallback.
* The legacy sources on disk must match exactly one approved definition under
  that definition's declared hash scheme. A source change without a new
  reviewed definition fails closed (``PROCESSING_LEGACY_SOURCE_CHANGED``).
* Adding a definition never changes an existing one: old manifests, results
  and caches stay bound to the definition (and the v0 identity) they were
  produced under; nothing is re-labelled as a newer method.
* A new definition (for example after the Dashboard formula changes) also needs
  a forward SQL migration before the queue will accept manifests for it, because
  migrations 035/044 pin the legacy-v1 identity. See
  docs/gis/method-review-contract.md.
* ``CURRENT`` is the only definition new work is built under. ``legacy-v1`` stays
  approved so recorded identities keep resolving to the method they were made
  with, but it is reject-only: a v1-pinned request is never computed against the
  v2 sources (``PROCESSING_METHOD_UNREVIEWED``) and v1 requests are no longer
  constructed (W7 decision, docs/gis/w7-legacy-v1-scope.md).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from types import MappingProxyType

from gis_worker import source_integrity as si


class MethodError(ValueError):
    """Fixed public code only."""


@dataclass(frozen=True)
class MethodDefinition:
    method_id: str
    method_versions: tuple[str, ...]
    source_hash_scheme: str
    # repository-relative path -> approved hash under source_hash_scheme
    approved_sources: tuple[tuple[str, str], ...]
    # same reviewed text under the historical CRLF scheme (bound in SQL 035/044)
    legacy_identity_scheme: str
    legacy_identity: tuple[tuple[str, str], ...]
    collections: MappingProxyType
    bands: MappingProxyType
    masks: MappingProxyType
    scale_offset: MappingProxyType
    reducers: MappingProxyType
    units: MappingProxyType
    scientific_expected: MappingProxyType
    review_reference: str
    status: str = field(default='approved')
    # Which reviewed source shape legacy_spec() parses (the 78f0219 refactor moved
    # values between files without changing what they mean).
    source_layout: str = field(default='legacy-v1')
    # python-ast-subset-sha256-v1 only: path -> the module-level names that are bound
    # (functions, constants and the imports of used helpers). Empty for whole-file schemes.
    pinned_names: tuple[tuple[str, tuple[str, ...]], ...] = field(default=())
    # Who signed off the scientific expected values (method-review-contract.md step 3).
    scientific_reviewer: str = field(default='')

    def source_paths(self):
        return tuple(path for path, _ in self.approved_sources)


def _ro(value):
    return MappingProxyType(dict(value))


# Container file names used by the offline processing worker (/app/legacy/*).
LEGACY_FILE_NAMES = MappingProxyType({
    'gee_utils.py': 'gee_utils.py',
    'routers/ndvi/compute.py': 'ndvi_compute.py',
    'routers/lst.py': 'lst.py',
})

LEGACY_V1 = MethodDefinition(
    method_id='legacy-v1',
    method_versions=('ndvi-annual-legacy-v1', 'ndvi-monthly-legacy-v1',
                     'lst-annual-legacy-v1', 'lst-monthly-legacy-v1'),
    source_hash_scheme=si.SOURCE_TEXT_SCHEME,
    approved_sources=(
        ('gee_utils.py', '776173887a32ff9e4d96c1dbe0cb30d231c38877f708dc6dbc06b4d03e8dcffb'),
        ('routers/ndvi/compute.py', '5b1b0384b9edf905654bf4fe7c888a8201d059b918c98ba9ce45e7a607ecce9e'),
        ('routers/lst.py', 'cb0a6ab0e1c0bf6104f1dbc71fae29f7db0efbee268200bff06d16e664df2e01'),
    ),
    legacy_identity_scheme=si.LEGACY_CRLF_SCHEME,
    legacy_identity=(
        ('gee_utils.py', 'd1f25fdca1c0562379d5f98002e9bea0a3c94d36f71df6bea45ec6bf94a9a175'),
        ('routers/ndvi/compute.py', '87b22a35e9dd610e6359f375de5dd9cfebd666bdcee28a22363179155b1febcd'),
        ('routers/lst.py', '748dcc2d6cc33108bdb7f07effadc2bcbb202e6436703fec68d7d0017004176f'),
    ),
    collections=_ro({'ndvi': ('COPERNICUS/S2_SR_HARMONIZED', 'GOOGLE/CLOUD_SCORE_PLUS/V1/S2_HARMONIZED'),
                     'lst': ('LANDSAT/LC08/C02/T1_L2', 'LANDSAT/LC09/C02/T1_L2')}),
    bands=_ro({'ndvi': ('B8', 'B4', 'cs'), 'lst': ('ST_B10', 'QA_PIXEL')}),
    masks=_ro({'ndvi_clear_score_gte': 0.6, 'ndvi_annual_scene_cloud_lt': 20,
               'ndvi_annual_fallback_cloud_lt': 80, 'ndvi_monthly_scene_cloud_lt': 80,
               'lst_scene_cloud_lt': 40, 'lst_qa_mask_bits': (3, 4),
               'ndvi_annual_mask_negative': True}),
    scale_offset=_ro({'ndvi_reflectance_divisor': 10000, 'lst_st_multiplier': 0.00341802,
                      'lst_st_offset_kelvin': 149.0, 'lst_celsius_subtract': 273.15}),
    reducers=_ro({'ndvi': 'median_bands_then_normalized_difference', 'lst': 'scale_then_median',
                  'region': 'mean_min_max', 'province_scale_m': 500, 'district_scale_m': 100}),
    units=_ro({'ndvi': 'unitless', 'lst': 'celsius'}),
    # What legacy_spec() must read from the reviewed sources (AST data only).
    scientific_expected=_ro({
        'ndvi_bands': ('B8', 'B4'), 'cs_threshold': 0.6, 'reflectance_divisor': 10000,
        'annual_cloud': 20, 'annual_cloud_fallback': 80, 'monthly_cloud': 80, 'lst_cloud': 40,
        'lst_mask_bits': (3, 4),
        'lst_operations': (('multiply', 0.00341802), ('add', 149.0), ('subtract', 273.15)),
    }),
    review_reference='docs/gis/a6-1-handoff.md (A6.1 legacy-v1 method contract); docs/gis/method-review-contract.md',
)

# The Sentinel-2 scene-level cloud property both definitions filter on. The
# filter itself lives only in gee_utils.py (v2) / the reviewed v1 text; this is
# the one mirrored name the offline parser and the injected graph need, and
# legacy_spec() verifies it against the hash-bound sources before any use.
S2_SCENE_CLOUD_PROPERTY = 'CLOUDY_PIXEL_PERCENTAGE'

# legacy-v2: main commit 78f0219 "fix(gee): correct four measurement errors" as
# merged at a2d9dbb. Science differences from v1: Landsat QA_PIXEL mask bits
# (3, 4) -> (1, 2, 3, 4); monthly NDVI uses the same scene filter as annual
# (< 20 %, falling back to < 80 % when a month has no scene under 20 %) instead
# of a fixed < 80 %. Scale/offset, bands, collections and reducers are unchanged.
LEGACY_V2 = MethodDefinition(
    method_id='legacy-v2',
    method_versions=('ndvi-annual-legacy-v2', 'ndvi-monthly-legacy-v2',
                     'lst-annual-legacy-v2', 'lst-monthly-legacy-v2'),
    # Function-level pins (owner decision 5 Dec 2026): only the statements the
    # NDVI/LST computation uses are bound, so comments, docstrings, formatting and
    # unrelated Dashboard functions in these files can change without a new method.
    source_hash_scheme=si.PYTHON_AST_SUBSET_SCHEME,
    pinned_names=(
        ('gee_utils.py', ('_CS_PLUS_ID', '_CS_BAND', '_CS_CLEAR_THRESHOLD', '_mask_s2_csplus',
                          'clean_s2_collection', '_LANDSAT_CLOUD_BITS', '_LANDSAT_CLOUD_BITMASK',
                          'S2_CLOUD_FILTER_PCT', 'S2_CLOUD_FILTER_FALLBACK_PCT', '_s2_scenes',
                          's2_clean_collection', '_mask_landsat_clouds', 'scale_lst', 'get_lst_col',
                          'reduce_lst')),
        ('routers/ndvi/compute.py', ('s2_clean_collection', '_compute_ndvi_annual', '_compute_ndvi_monthly')),
        ('routers/lst.py', ('scale_lst', '_compute_lst_monthly')),
    ),
    approved_sources=(
        ('gee_utils.py', '9c5e60f6237883a40ced2e1c73fbbd805e5796da8cfad5163b625fd2e31a310a'),
        ('routers/ndvi/compute.py', '795e01b4844ffb3ad72cdf5d62370575dfabf4deab3d01a8d46d97e829416247'),
        ('routers/lst.py', '1220765e6be4d991216fe88a7f16e311a4745cb4d585d945d169c05c2ab2196b'),
    ),
    # The identity carried by manifests (legacy_pipeline_sha256) and by
    # gis.gee_live_method() (legacy_sources) is the same function-level binding;
    # migrations 053/054 pin these values for v2.
    legacy_identity_scheme=si.PYTHON_AST_SUBSET_SCHEME,
    legacy_identity=(
        ('gee_utils.py', '9c5e60f6237883a40ced2e1c73fbbd805e5796da8cfad5163b625fd2e31a310a'),
        ('routers/ndvi/compute.py', '795e01b4844ffb3ad72cdf5d62370575dfabf4deab3d01a8d46d97e829416247'),
        ('routers/lst.py', '1220765e6be4d991216fe88a7f16e311a4745cb4d585d945d169c05c2ab2196b'),
    ),
    collections=LEGACY_V1.collections,
    bands=LEGACY_V1.bands,
    masks=_ro({'ndvi_clear_score_gte': 0.6, 'ndvi_annual_scene_cloud_lt': 20,
               'ndvi_annual_fallback_cloud_lt': 80, 'ndvi_monthly_scene_cloud_lt': 20,
               'ndvi_monthly_fallback_cloud_lt': 80,
               'lst_scene_cloud_lt': 40, 'lst_qa_mask_bits': (1, 2, 3, 4),
               'ndvi_annual_mask_negative': True}),
    scale_offset=LEGACY_V1.scale_offset,
    reducers=LEGACY_V1.reducers,
    units=LEGACY_V1.units,
    scientific_expected=_ro({
        'ndvi_bands': ('B8', 'B4'), 'cs_threshold': 0.6, 'reflectance_divisor': 10000,
        'annual_cloud': 20, 'annual_cloud_fallback': 80, 'monthly_cloud': 20,
        'monthly_cloud_fallback': 80, 'lst_cloud': 40,
        'lst_mask_bits': (1, 2, 3, 4),
        'lst_operations': (('multiply', 0.00341802), ('add', 149.0), ('subtract', 273.15)),
    }),
    review_reference=('docs/gis/w7-legacy-v1-scope.md (W7 option 2, decided 8 Nov 2026); '
                      'science = main commit 78f0219 (GEE algorithm audit fix, live on the production '
                      'site since 14 Nov 2026) as merged at a2d9dbb; scientific sign-off recorded in '
                      'docs/gis/method-review-contract.md'),
    source_layout='legacy-v2',
    scientific_reviewer='team leader (owner sign-off 2026-12-05)',
)

APPROVED = MappingProxyType({LEGACY_V1.method_id: LEGACY_V1, LEGACY_V2.method_id: LEGACY_V2})
# The only definition new requests and manifests are built under.
CURRENT = LEGACY_V2
_BY_VERSION = MappingProxyType({v: d for d in APPROVED.values() for v in d.method_versions})


def definition(method_id: str) -> MethodDefinition:
    value = APPROVED.get(method_id) if isinstance(method_id, str) else None
    if value is None or value.status != 'approved':
        raise MethodError('PROCESSING_METHOD_UNREVIEWED')
    return value


def definition_for_version(method_version: str) -> MethodDefinition:
    value = _BY_VERSION.get(method_version) if isinstance(method_version, str) else None
    if value is None or value.status != 'approved':
        raise MethodError('PROCESSING_METHOD_UNREVIEWED')
    return value


def legacy_identity_map(defn: MethodDefinition = LEGACY_V1) -> dict:
    """Container-name -> v0 identity, exactly as pinned in manifests (SQL 035)."""
    return {LEGACY_FILE_NAMES[path]: sha for path, sha in defn.legacy_identity}


def source_digest(defn: MethodDefinition, path: str, raw: bytes, scheme: str) -> str:
    """Hash of one source under ``scheme`` as ``defn`` binds it (pinned names for the AST scheme)."""
    if scheme == si.PYTHON_AST_SUBSET_SCHEME:
        names = dict(defn.pinned_names).get(path)
        if not names:
            raise si.SourceIntegrityError('SOURCE_AST_INVALID')
        return si.ast_subset_sha256(raw, names)
    return si.digest(raw, scheme)


def check_source_bytes(defn: MethodDefinition, sources: dict) -> None:
    """``sources``: repository-relative path -> raw bytes read from disk.

    Each file must match the definition's approved hash under its declared
    scheme; the v0 identity must be reproducible from the same text, which binds
    the old pinned values to the reviewed text instead of trusting them blindly.
    Under python-ast-subset-sha256-v1 only the definition's pinned names count.
    """
    if set(sources) != set(defn.source_paths()):
        raise MethodError('PROCESSING_LEGACY_SOURCE_CHANGED')
    identity = dict(defn.legacy_identity)
    for path, expected in defn.approved_sources:
        raw = sources[path]
        for value, scheme in ((expected, defn.source_hash_scheme), (identity[path], defn.legacy_identity_scheme)):
            try:
                ok = source_digest(defn, path, raw, scheme) == value
            except si.SourceIntegrityError:
                ok = False
            if not ok:
                raise MethodError('PROCESSING_LEGACY_SOURCE_CHANGED')


def match_sources(sources: dict) -> MethodDefinition:
    """Exactly one approved definition must describe the sources on disk."""
    matches = []
    for defn in APPROVED.values():
        try:
            check_source_bytes(defn, sources)
        except MethodError:
            continue
        matches.append(defn)
    if len(matches) != 1:
        raise MethodError('PROCESSING_LEGACY_SOURCE_CHANGED')
    return matches[0]


def read_repository_sources(backend_root: Path, defn: MethodDefinition = CURRENT) -> dict:
    return {path: si.read_regular_file(Path(backend_root) / path) for path in defn.source_paths()}
