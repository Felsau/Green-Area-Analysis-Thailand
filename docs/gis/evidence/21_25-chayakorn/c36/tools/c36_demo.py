"""C36 demo on the local T0 at ledger 058 (outside the repository).

The C27/W5 demo flow with these differences only:
- the ledger ceiling is 058 and 055-058 must match their approval files;
- GET /admin/users and PATCH /admin/users/{id}/role run the real C36 handlers. The demo is read-only and T0 gives
  service_role no write on profiles, so the one write (role) goes through the attested operator, and only for the
  accounts created in this run;
- before the demo is announced, the role rules are checked over HTTP (only pass/fail is printed), unless the result
  file of an earlier run is there;
- it also stops, through the same clean shutdown, when the stop file appears.
The password comes only from getpass in the existing demo. No token, password, id or e-mail is written anywhere.

Usage: python -I -B c36_demo.py <c27_demo.py> <stop-file> <result.json> --repo <clone> --runtime-dir <T0 runtime> [--proof-only]
--rehearse as the last argument: same run with a random in-memory password, then stop at once.
"""
import importlib.util, json, sys
from pathlib import Path
from uuid import uuid4

base_path, stop_file, result_file = map(Path, sys.argv[1:4])
rehearse = sys.argv[-1] == '--rehearse'
sys.argv = [str(base_path), *(sys.argv[4:-1] if rehearse else sys.argv[4:])]
if stop_file.exists():
    raise SystemExit('STOP_FILE_ALREADY_EXISTS')
spec = importlib.util.spec_from_file_location('c27_demo', base_path)
base = importlib.util.module_from_spec(spec); sys.modules['c27_demo'] = base; spec.loader.exec_module(base)
base.NEW_TOP, base.APPROVED = 58, (55, 56, 57, 58)
API = 'http://127.0.0.1:55422'


class RoleWrite:
    """table('profiles').update({'role': r}).eq('id', id).execute() for this run's accounts, nothing else."""
    def __init__(self, demo, payload):
        if set(payload) != {'role'} or payload['role'] not in ('user', 'gis_officer', 'admin'):
            raise RuntimeError('DEMO_WRITE_REFUSED')
        self.demo, self.role, self.id = demo, payload['role'], None

    def eq(self, column, value):
        if column != 'id' or value not in {u['id'] for u in self.demo.users.values()}:
            raise RuntimeError('DEMO_WRITE_REFUSED')
        self.id = value
        return self

    def execute(self):
        if self.id is None:
            raise RuntimeError('DEMO_WRITE_REFUSED')
        q = base.demo_module.m.t2.t1.literal
        self.demo.local.sql('UPDATE public.profiles SET role=' + q(self.role) + ' WHERE id=' + q(self.id) + '::uuid', role='postgres')


class Tables:
    def __init__(self, demo, real):
        self.demo, self.real = demo, real

    def table(self, name):
        demo, real = self.demo, self.real.table(name)

        class Table:
            select = staticmethod(real.select)
            update = staticmethod(lambda payload: RoleWrite(demo, payload if name == 'profiles' else {}))
        return Table()


def open_admin_routes(demo):
    # FastAPI's own wrapper: starlette's lacks the exit stacks a FastAPI handler needs, so every call fails.
    from fastapi.routing import request_response
    from routers import admin
    read = admin.supa_call
    admin.supa_call = lambda fn, **kw: read(lambda s: fn(Tables(demo, s)), **kw)
    opened = 0
    for route in demo.server.config.app.router.routes:
        if (getattr(route, 'path', ''), getattr(route, 'methods', None)) in (('/admin/users', {'GET'}), ('/admin/users/{user_id}/role', {'PATCH'})):
            route.app = request_response(route.get_route_handler()); opened += 1
    if opened != 2:
        raise RuntimeError('DEMO_ADMIN_ROUTES_NOT_FOUND')


def acceptance(demo):
    import httpx
    ids = {k: u['id'] for k, u in demo.users.items()}
    tokens = {k: demo.local.client(demo.anon).auth.sign_in_with_password({'email': u['email'], 'password': u['password']}).session.access_token
              for k, u in demo.users.items()}
    rows = []
    with httpx.Client(base_url=API, trust_env=False, follow_redirects=False, timeout=60) as client:
        def call(who, method, path, body=None):
            return client.request(method, path, json=body, headers={'Authorization': 'Bearer ' + tokens[who], 'Idempotency-Key': str(uuid4())})
        def check(name, ok):
            rows.append({'check': name, 'ok': bool(ok)}); print(('PASS ' if ok else 'FAIL ') + name, flush=True)
        caps = lambda who: call(who, 'GET', '/gis/me').json().get('capabilities')
        role = lambda who, to, by='admin': call(by, 'PATCH', f'/admin/users/{ids[who]}/role', {'role': to})
        new = {'province': 'Bangkok Metropolis', 'data_year': 1981, 'month': 0, 'kind': 'ldd_shapefile', 'purpose': 'landuse', 'title': 'c36'}
        check('user: /gis/me has no rights', caps('normal') == [])
        check('user: reading datasets is 403', call('normal', 'GET', '/gis/datasets').status_code == 403)
        check('user: creating a dataset is 403', call('normal', 'POST', '/gis/datasets', new).status_code == 403)
        check('user: changing a role is 401', role('normal', 'admin', by='normal').status_code == 401)
        r = role('normal', 'gis_officer'); print('  status', r.status_code, flush=True)
        check('admin: user -> gis_officer is 200 with the right label', r.status_code == 200 and r.json()['role_label'] == 'เจ้าหน้าที่ GIS')
        check('same token now has enqueue_validation', 'enqueue_validation' in caps('normal'))
        check('same token now reads datasets (200)', call('normal', 'GET', '/gis/datasets').status_code == 200)
        check('admin: gis_officer -> user is 200', role('normal', 'user').status_code == 200)
        check('rights are gone at once (403)', caps('normal') == [] and call('normal', 'GET', '/gis/datasets').status_code == 403)
        for to in ('user', 'gis_officer'):
            check(f'admin cannot make themself {to} (400)', role('admin', to).status_code == 400)
        me = call('admin', 'GET', '/gis/me').json()
        check('admin still admin, without grant_officer', me['admin'] and 'sandbox_activate' in me['capabilities'] and 'grant_officer' not in me['capabilities'])
        check('GET and POST /gis/officers are 404', call('admin', 'GET', '/gis/officers').status_code == 404
              and call('admin', 'POST', '/gis/officers', {'user_id': ids['normal'], 'reason': 'c36'}).status_code == 404)
        check('POST /gis/officers/{id}/revocation is 404', call('admin', 'POST', f"/gis/officers/{ids['officer']}/revocation", {'reason': 'c36'}).status_code == 404)
        check('officer granted by role reads datasets (200)', call('officer', 'GET', '/gis/datasets').status_code == 200)
    del tokens
    result_file.write_text(json.dumps(rows, indent=1), encoding='utf-8')
    if not all(row['ok'] for row in rows):
        raise RuntimeError('C36_ACCEPTANCE_FAILED')


original_load = base.load


def load(name, path):
    module = original_load(name, path)
    if name == 'w5_demo_existing':
        base.demo_module = module
        grant = module.Demo.grant_officer

        def grant_officer(self):
            open_admin_routes(self); grant(self)
            if result_file.exists():
                print('HTTP checks: already recorded in ' + result_file.name + ', not repeated', flush=True)
            else:
                acceptance(self)
        module.Demo.grant_officer = grant_officer

        if rehearse:
            import secrets
            module.getpass = type('Random', (), {'getpass': staticmethod(lambda prompt='': secrets.token_urlsafe(24))})

        def wait_until_stopped(demo, stopped, grace=2):
            if rehearse:
                return
            while not stopped.wait(.5):
                if stop_file.exists():
                    return
                if demo.vite.poll() is not None or any(w.proc.poll() is not None for w in demo.workers):
                    if stopped.wait(grace):
                        return
                    raise RuntimeError('DEMO_COMPONENT_STOPPED')
        module.wait_until_stopped = wait_until_stopped
    return module


base.load = load
sys.stdout.reconfigure(encoding='utf-8')
if __name__ == '__main__':
    raise SystemExit(base.main())
