"""C35 item 7 launcher: run one checkout (main or merge) with GIS off against the local T0.

Reads the two T0 gateway keys through the attested local operator, starts the real backend (read-only T0) and
the checkout's own vite.config.js with no VITE_GIS_* variable, and stops both when the stop file appears.
No password, no account change, no migration, no .env file, no Cloud. Nothing secret is printed.

Usage: python -I -B c35_gis_off.py --t0-repo <clone> --runtime-dir <T0> --checkout <wt> --label merge --stop-file <f> --log-dir <d>
"""
import argparse, importlib.util, json, os, shutil, socket, subprocess, sys, time
from pathlib import Path

ap = argparse.ArgumentParser()
for name in ('t0-repo', 'runtime-dir', 'checkout', 'stop-file', 'log-dir'):
    ap.add_argument('--' + name, type=Path, required=True)
ap.add_argument('--label', required=True)
a = ap.parse_args(); a.checkout, a.log_dir, a.stop_file = a.checkout.resolve(), a.log_dir.resolve(), a.stop_file.resolve()
front, back = a.checkout / 'green-area-frontend', a.checkout / 'green-area-backend'
found = [p.name for d in (front, back) for p in d.glob('.env*') if p.name not in ('.env.example', '.env.production')]  # both tracked; vite dev does not load .env.production
if found or a.stop_file.exists():
    raise SystemExit('ENV_FILE_OR_STOP_FILE_PRESENT')
for port in (3000, 55422):
    with socket.socket() as s:
        s.bind(('127.0.0.1', port))
repo = a.t0_repo.resolve()
sys.path[:0] = [str(repo / 'dev/gis_ui'), str(repo / 'dev/gis_local'), str(repo / 'green-area-backend')]
spec = importlib.util.spec_from_file_location('op', repo / 'dev/gis_local/ldd_publication_v2_local.py')
op = importlib.util.module_from_spec(spec); sys.modules['op'] = op; spec.loader.exec_module(op)
local = op.LddPublicationV2Local(a.runtime_dir)
before = local.baseline()
anon, service = local.local_keys()
keep = {'PATH', 'SYSTEMROOT', 'SYSTEMDRIVE', 'TEMP', 'TMP', 'LOCALAPPDATA', 'APPDATA', 'USERPROFILE', 'COMSPEC', 'PATHEXT', 'PROGRAMFILES'}
env = {k: v for k, v in os.environ.items() if k.upper() in keep}
log = a.log_dir / f'c35-gis-off-{a.label}-requests.txt'
head = subprocess.run(['git', '-C', str(a.checkout), 'rev-parse', 'HEAD'], capture_output=True, text=True).stdout.strip()
log.write_text(f'# real main:app, GIS off, T0 read-only, no GEE key\n# label {a.label} HEAD {head}\n# started {time.strftime("%Y-%m-%d %H:%M:%S")}\n', encoding='utf-8')
err = open(a.log_dir / f'c35-gis-off-{a.label}-server.txt', 'w', encoding='utf-8')
api = subprocess.Popen([sys.executable, '-I', '-B', str(Path(__file__).with_name('c35_gis_off_backend.py')), str(back), str(log)],
    stdin=subprocess.PIPE, stdout=err, stderr=err, env=env, text=True)
api.stdin.write(json.dumps({'service': service}) + '\n'); api.stdin.flush()
ui_env = {**env, 'VITE_SUPABASE_URL': 'http://127.0.0.1:55421', 'VITE_SUPABASE_ANON_KEY': anon, 'VITE_API_URL': 'http://127.0.0.1:55422'}
ui = subprocess.Popen([shutil.which('node'), str(front / 'node_modules/vite/bin/vite.js'), '--host', '127.0.0.1', '--port', '3000', '--strictPort'],
    cwd=front, env=ui_env, stdout=err, stderr=err)
try:
    for port in (55422, 3000):
        end = time.time() + 60
        while True:
            if api.poll() is not None or ui.poll() is not None:
                raise SystemExit(f'START_FAILED api={api.poll()} ui={ui.poll()}')
            try:
                socket.create_connection(('127.0.0.1', port), .5).close(); break
            except OSError:
                if time.time() > end:
                    raise SystemExit('START_TIMEOUT')
                time.sleep(.3)
    print(json.dumps({'ready': True, 'label': a.label, 'head': head}), flush=True)
    while not a.stop_file.exists() and api.poll() is None and ui.poll() is None:
        time.sleep(.5)
finally:
    for proc in (ui, api):
        proc.terminate()
        try: proc.wait(15)
        except subprocess.TimeoutExpired: proc.kill()
    after = local.baseline()
    print(json.dumps({'stopped': True, 't0_unchanged': before == after}), flush=True)
