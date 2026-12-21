"""C35 item 7 child process: the checkout's real main:app, GIS off, T0 as a read-only database.

Started by c35_gis_off.py with a clean environment. Keys arrive on stdin and stay in memory.
No dotenv, no GIS_*, no GEE_PROJECT. Every database call that is not GET/HEAD is refused before it is sent,
so opening a page cannot write to or delete from T0. Refused calls are logged by method and path only.
"""
import json, os, sys
from functools import lru_cache
from pathlib import Path
from unittest.mock import patch

backend, access_log = Path(sys.argv[1]), Path(sys.argv[2])
keys = json.loads(sys.stdin.readline())
assert not [k for k in os.environ if k.upper().startswith(('GIS_', 'GEE_', 'EE_', 'SUPABASE'))]
os.environ.update(SUPABASE_URL='http://127.0.0.1:55421', SUPABASE_KEY=keys['service'])
os.chdir(backend); sys.path.insert(0, str(backend))
import httpx, uvicorn
from supabase import ClientOptions, create_client

log = open(access_log, 'a', encoding='utf-8', buffering=1)


class ReadOnly(httpx.BaseTransport):
    def __init__(self):
        self.inner = httpx.HTTPTransport(retries=0)

    def handle_request(self, request):
        u = request.url
        ok = (u.scheme, u.host, u.port) == ('http', '127.0.0.1', 55421) and request.method in ('GET', 'HEAD')
        if not ok:
            log.write(f'DB-REFUSED {request.method} {u.path}\n')
            return httpx.Response(403, json={'code': '42501', 'message': 'C35 read-only T0', 'details': None, 'hint': None}, request=request)
        return self.inner.handle_request(request)


@lru_cache(maxsize=1)
def client():
    http = httpx.Client(trust_env=False, follow_redirects=False, timeout=10, transport=ReadOnly())
    return create_client('http://127.0.0.1:55421', keys['service'], ClientOptions(auto_refresh_token=False,
        persist_session=False, httpx_client=http, postgrest_client_timeout=10))


with patch('dotenv.load_dotenv', return_value=False):
    import dependencies
    dependencies.get_supabase = client
    import main
assert Path(main.__file__).resolve().parent == backend.resolve()
assert main.GEE_PROJECT is None and not main.IS_PRODUCTION


async def app(scope, receive, send):  # method, path and status only: no header, token or query
    if scope['type'] != 'http':
        return await main.app(scope, receive, send)

    async def logged(message):
        if message['type'] == 'http.response.start':
            log.write(f"{scope['method']} {scope['path']} {message['status']}\n")
        await send(message)
    await main.app(scope, receive, logged)

uvicorn.run(app, host='127.0.0.1', port=55422, log_level='critical', access_log=False)
