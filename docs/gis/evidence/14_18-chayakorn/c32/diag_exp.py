import importlib.util, json, sys, base64, datetime
from pathlib import Path
repo = Path(sys.argv[1]).resolve(); root = Path(sys.argv[2])
sys.path[:0] = [str(repo / 'dev/gis_ui'), str(repo / 'dev/gis_local'), str(repo / 'green-area-backend')]
spec = importlib.util.spec_from_file_location('op', repo / 'dev/gis_local/ldd_publication_v2_local.py')
op = importlib.util.module_from_spec(spec); sys.modules['op'] = op; spec.loader.exec_module(op)
local = op.LddPublicationV2Local(root)
for label, key in zip(('anon', 'service'), local.local_keys()):
    p = key.split('.')[1]; p += '=' * (-len(p) % 4)
    c = json.loads(base64.urlsafe_b64decode(p))
    f = lambda t: datetime.datetime.fromtimestamp(t).isoformat() if isinstance(t, int) else None
    print(label, 'role=', c.get('role'), 'iat=', f(c.get('iat')), 'exp=', f(c.get('exp')))
