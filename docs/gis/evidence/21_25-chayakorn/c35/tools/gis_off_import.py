import importlib.abc, os, sys
BLOCK = ('rasterio', 'fiona', 'shapely', 'pyproj', 'osgeo')
class No(importlib.abc.MetaPathFinder):
    def find_spec(self, name, path=None, target=None):
        if name.split('.')[0] in BLOCK:
            raise ImportError('blocked: ' + name)
sys.meta_path.insert(0, No())
for k in list(os.environ):
    if k.startswith('GIS_'): del os.environ[k]
sys.path.insert(0, os.getcwd())
from fastapi import FastAPI
from fastapi.testclient import TestClient
from gis_app import mount_gis
from gis_deployment import runtime_from_env
rt = runtime_from_env()
app = FastAPI(); mount_gis(app, rt)
c = TestClient(app)
print('runtime', rt)
import re
from collections import Counter
from fastapi.routing import APIRoute
seen, bad = Counter(), []
UUID = '00000000-0000-4000-8000-000000000000'
for r in app.routes:
    if not isinstance(r, APIRoute): continue
    for m in sorted(r.methods):
        url = re.sub(r'\{[^}]+\}', UUID, r.path)
        res = c.request(m, url, json={} if m in ('POST', 'PATCH') else None)
        code = res.json().get('detail') if res.headers.get('content-type', '').startswith('application/json') else None
        code = code.get('code') if isinstance(code, dict) else code
        seen[(res.status_code, str(code)[:60])] += 1
        if not r.path.startswith('/gis'): bad.append(r.path)
        if res.status_code < 400: bad.append((m, r.path, res.status_code))
print('GIS off, native packages blocked, no token, empty body')
for k, n in seen.items(): print(n, 'routes ->', *k)
print('routes outside /gis or answering below 400:', bad)
