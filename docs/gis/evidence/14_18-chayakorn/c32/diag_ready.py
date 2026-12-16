"""Read-only diagnosis of GIS_NOT_READY. Prints only booleans and non-secret field names, never keys."""
import importlib.util, json, logging, sys
from pathlib import Path

repo = Path(sys.argv[1]).resolve(); root = Path(sys.argv[2])
sys.path[:0] = [str(repo / 'dev/gis_ui'), str(repo / 'dev/gis_local'), str(repo / 'green-area-backend')]
for name in ("httpx", "httpcore", "supabase_auth", "postgrest"):
    logging.getLogger(name).setLevel(logging.CRITICAL)
spec = importlib.util.spec_from_file_location('op', repo / 'dev/gis_local/ldd_publication_v2_local.py')
op = importlib.util.module_from_spec(spec); sys.modules['op'] = op; spec.loader.exec_module(op)
local = op.LddPublicationV2Local(root)
out = {}
try:
    rt = local.runtime()
    out['runtime_built'] = True
except Exception as e:
    out['runtime_built'] = False; out['runtime_error'] = type(e).__name__ + ':' + str(getattr(e, 'detail', ''))[:120]
    print(json.dumps(out)); raise SystemExit(0)
s = rt.settings
proof = local.attest()
out['attest'] = {k: proof.get(k) == getattr(s, {'instance': 'runtime_instance'}.get(k, k), None)
                 for k in ('database', 'cluster', 'instance', 'baseline_fingerprint')}
out['attest']['containers_healthy'] = proof.get('containers_healthy') is True
try:
    v = rt._service.rpc("gis_readiness", {}).execute().data
    out['rpc_type'] = type(v).__name__
    if isinstance(v, dict):
        from gis_runtime import REQUIRED_VERSIONS
        have = set(v.get('migration_versions', []))
        out['rpc'] = {
            'runtime_instance': v.get('runtime_instance') == s.runtime_instance,
            'database_name': v.get('database_name') == s.database,
            'cluster_name': v.get('cluster_name') == s.cluster,
            'mode': v.get('mode') == s.mode,
            'baseline_fingerprint': v.get('baseline_fingerprint') == s.baseline_fingerprint,
            'missing_versions': sorted(REQUIRED_VERSIONS - have),
            'contract_version': v.get('contract_version'),
        }
except Exception as e:
    out['rpc_error'] = type(e).__name__ + ':' + str(e)[:200]
print(json.dumps(out, ensure_ascii=False))
