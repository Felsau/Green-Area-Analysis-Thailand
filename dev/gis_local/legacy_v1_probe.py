"""Run one historical GEE operator (migrations 044-047) with the legacy-v1 Python method.

Migrations 044-052 bind legacy-v1 in SQL: gis.gee_live_method (044) returns the v1 Method documents, and
validate_gee_live_case refuses a Live input whose method differs from it (GIS_GEE_LIVE_INPUT_HASH_MISMATCH).
Since the W7 merge, gis_worker.gee_contracts builds every request, Method and output under
method_registry.CURRENT = legacy-v2 (migration 053 moves the database to v2). The rolled-back probes of 044,
045, 046 and 047 register a new synthetic Live input on a ledger that still has the 044 method, so they built a
v2 input for a v1 database and stopped there.

This wrapper runs one of those operators byte-for-byte unchanged (their reviewed hashes stay as pinned) with
gee_contracts.CURRENT bound to method_registry.LEGACY_V1 for this process only. Each allowed operator accepts
only ledgers up to 047 in its own proof(), where legacy-v1 is the database's method; nothing else changes.

  & $py -I -B dev\\gis_local\\legacy_v1_probe.py gee_live_local.py probe --runtime-dir $rt --review dev\\gis_local\\gee-live-review.json
"""
from contextlib import contextmanager
from pathlib import Path
import runpy
import sys

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
# Operator -> highest ledger version its own proof() accepts (all below 053, so the database method is v1).
RUNNERS = {'gee_live_local.py': 44, 'gee_safety_local.py': 45, 'gee_transport_local.py': 46, 'gee_genuine_local.py': 47}


@contextmanager
def legacy_v1():
    """gee_contracts.method_for() defaults to legacy-v1 inside the block, and to CURRENT again after it."""
    backend = str(REPO / 'green-area-backend')
    if backend not in sys.path:
        sys.path.insert(0, backend)
    from gis_worker import gee_contracts, method_registry
    previous = gee_contracts.CURRENT
    gee_contracts.CURRENT = method_registry.LEGACY_V1
    try:
        if gee_contracts.method_for('ndvi', 0).version != 'ndvi-annual-legacy-v1':
            raise RuntimeError('LEGACY_V1_BINDING_FAILED')
        yield method_registry.LEGACY_V1
    finally:
        gee_contracts.CURRENT = previous


def main(argv):
    if not argv or argv[0] not in RUNNERS:
        raise SystemExit('LEGACY_V1_RUNNER_NOT_ALLOWED: expected one of ' + ', '.join(sorted(RUNNERS)))
    path = HERE / argv[0]
    if str(HERE) not in sys.path:
        sys.path.insert(0, str(HERE))
    with legacy_v1():
        sys.argv = [str(path)] + list(argv[1:])
        runpy.run_path(str(path), run_name='__main__')


if __name__ == '__main__':
    main(sys.argv[1:])
