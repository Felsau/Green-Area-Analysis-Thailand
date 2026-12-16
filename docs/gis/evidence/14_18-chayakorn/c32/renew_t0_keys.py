"""Renew the two local T0 gateway role tokens (anon, service_role) that expire after 7 days.

Outside the repository; approved by the user in chat on 2026-12-16 ("ต่ออายุ key").
Same payload shape and 7-day life as dev/gis_local/manage.py prepare, signed with the runtime's
existing JWT secret, so Auth/REST need no change. Rewrites only the two key lines in <runtime>/kong.yml
(no backup: the old tokens are expired) and restarts only the owned gateway container.
No database action. Prints only roles and iat/exp times, never a key or the secret.

Usage: python -I -B renew_t0_keys.py <green-area-c17> <runtime-dir>
"""
import base64, datetime, hashlib, hmac, importlib.util, json, re, sys, time
from pathlib import Path

repo = Path(sys.argv[1]).resolve(); root = Path(sys.argv[2]).resolve()
sys.path[:0] = [str(repo / 'dev/gis_ui'), str(repo / 'dev/gis_local'), str(repo / 'green-area-backend')]
spec = importlib.util.spec_from_file_location('op', repo / 'dev/gis_local/ldd_publication_v2_local.py')
op = importlib.util.module_from_spec(spec); sys.modules['op'] = op; spec.loader.exec_module(op)
local = op.LddPublicationV2Local(root)
rt = local.db.runtime
assert rt.root.resolve() == root


def claims(token):
    p = token.split('.')[1]; p += '=' * (-len(p) % 4)
    return json.loads(base64.urlsafe_b64decode(p))


def when(t):
    return datetime.datetime.fromtimestamp(t).isoformat()


env = dict(line.split('=', 1) for line in (root / 'runtime.env').read_text(encoding='utf-8').splitlines() if '=' in line)
secret = env['GIS_LOCAL_JWT_SECRET']
kong_path = root / 'kong.yml'
kong = kong_path.read_bytes().decode('utf-8')  # keep line endings as they are
pattern = re.compile(r'^([ \t]+- key: )("[^"\r\n]+")(?=[ \t]*\r?$)', re.MULTILINE)
found = pattern.findall(kong)
if len(found) != 2:
    raise SystemExit('EXPECTED_TWO_KEYS')
old = [json.loads(v) for _, v in found]
old_roles = [claims(t)['role'] for t in old]
if old_roles != ['anon', 'service_role']:
    raise SystemExit('UNEXPECTED_KEY_ORDER')
for t in old:  # the existing tokens must have been signed by this runtime's secret
    unsigned, sig = t.rsplit('.', 1)
    expect = base64.urlsafe_b64encode(hmac.new(secret.encode(), unsigned.encode(), hashlib.sha256).digest()).rstrip(b'=').decode()
    if not hmac.compare_digest(expect, sig):
        raise SystemExit('OLD_TOKEN_NOT_SIGNED_BY_RUNTIME_SECRET')

now = int(time.time())


def token(role):  # same shape as manage.py prepare
    def b64(value):
        return base64.urlsafe_b64encode(json.dumps(value, separators=(",", ":")).encode()).rstrip(b"=")
    payload = b64({"iss": "supabase", "role": role, "iat": now, "exp": now + 7 * 86400})
    unsigned = b64({"alg": "HS256", "typ": "JWT"}) + b"." + payload
    signature = base64.urlsafe_b64encode(hmac.new(secret.encode(), unsigned, hashlib.sha256).digest()).rstrip(b"=")
    return (unsigned + b"." + signature).decode()


new = iter([token('anon'), token('service_role')])
kong2 = pattern.sub(lambda m: m.group(1) + json.dumps(next(new)), kong)
kong_path.write_bytes(kong2.encode('utf-8'))

item = rt.metadata('gateway')
rt.check_labels(item['labels'])
rt.docker(['restart', '--time', '15', item['id']], quiet=True)
time.sleep(3)
rt.wait_healthy('gateway')

served = local.local_keys()
out = {'renewed_at': when(now), 'database_changed': False, 'restarted': ['gateway'],
       'old': [{'role': claims(t)['role'], 'exp': when(claims(t)['exp'])} for t in old],
       'new': [{'role': claims(t)['role'], 'iat': when(claims(t)['iat']), 'exp': when(claims(t)['exp'])} for t in served]}
print(json.dumps(out, ensure_ascii=False))
