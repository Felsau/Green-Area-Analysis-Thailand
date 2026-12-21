"""Which /gis routes authenticate first, and can GIS_DISABLED be returned? Read-only, GIS off, no database.

Usage (from green-area-backend): python -B gis_dependency_order.py
"""
import os, re, sys
from collections import Counter
for k in list(os.environ):
    if k.startswith('GIS_'): del os.environ[k]
sys.path.insert(0, os.getcwd())
from fastapi import FastAPI
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from gis_app import mount_gis
from gis_deployment import runtime_from_env
from gis_runtime import require_gis_user
from routers.gis import get_gis_service

def flat(dep):
    for d in dep.dependencies:
        yield from flat(d); yield d.call

def codes(app):
    c, seen = TestClient(app), Counter()
    for r in app.routes:
        if isinstance(r, APIRoute) and r.path.startswith('/gis'):
            for m in r.methods:
                url = re.sub(r'\{[^}]+\}', '00000000-0000-4000-8000-000000000000', r.path)
                res = c.request(m, url, json={} if m in ('POST', 'PATCH') else None)
                seen[(res.status_code, res.json()['detail']['code'])] += 1
    return dict(seen)

app = FastAPI(); mount_gis(app, runtime_from_env())
kinds, odd = Counter(), []
for r in app.routes:
    if not isinstance(r, APIRoute) or not r.path.startswith('/gis'): continue
    calls = list(flat(r.dependant)); a = require_gis_user in calls; s = get_gis_service in calls
    order = 'actor first' if a and (not s or calls.index(require_gis_user) < calls.index(get_gis_service)) else 'service first' if s else 'neither'
    kinds[(order, 'service' if s else 'no service dep')] += 1
    if not a: odd.append((sorted(r.methods), r.path))
print('routes by dependency order:', dict(kinds))
print('routes without require_gis_user:', odd)
print('service object present when GIS is off:', app.state.gis_service is not None)
print('GIS off as deployed :', codes(app))
app.dependency_overrides[require_gis_user] = lambda: '00000000-0000-4000-8000-000000000000'
c = TestClient(app); r = c.get('/gis/me')
print('auth step skipped, service present : GET /gis/me ->', r.status_code, r.json()['detail']['code'])
app.state.gis_service = None
r = c.get('/gis/me')
print('auth step skipped, service removed : GET /gis/me ->', r.status_code, r.json()['detail']['code'])
app.dependency_overrides.clear()
r = c.get('/gis/me')
print('normal order, service removed      : GET /gis/me ->', r.status_code, r.json()['detail']['code'])

# Swap the order on a throwaway route: Service first, Actor second (repository code is not changed).
from typing import Annotated
from fastapi import Depends
probe = FastAPI(); mount_gis(probe, runtime_from_env())
@probe.get('/gis-probe')
def swapped(service: Annotated[object, Depends(get_gis_service)], actor: Annotated[str, Depends(require_gis_user)]):
    return {}
p = TestClient(probe); r = p.get('/gis-probe')
print('order swapped, GIS off as deployed :', r.status_code, r.json()['detail']['code'])
probe.state.gis_service = None
r = p.get('/gis-probe')
print('order swapped, service removed     :', r.status_code, r.json()['detail']['code'])
