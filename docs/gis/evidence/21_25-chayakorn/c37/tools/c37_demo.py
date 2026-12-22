"""C37 pictures: the C35 demo (c27_demo.py, ledger 057) with two differences, outside the repository.

- it also stops, through the same clean shutdown, when the stop file appears;
- with --random as the last argument, the password of this run's new synthetic accounts is random, kept in memory and
  never shown (used when the browser is still signed in from an earlier run). Without it, getpass asks as usual.

Usage: python -I -B c37_demo.py <c27_demo.py> <stop-file> --repo <clone> --runtime-dir <T0 runtime> [--proof-only] [--random]
"""
import importlib.util, secrets, sys
from pathlib import Path

base_path, stop_file = Path(sys.argv[1]), Path(sys.argv[2])
random_password = sys.argv[-1] == '--random'
sys.argv = [str(base_path), *(sys.argv[3:-1] if random_password else sys.argv[3:])]
if stop_file.exists():
    raise SystemExit('STOP_FILE_ALREADY_EXISTS')
spec = importlib.util.spec_from_file_location('c27_demo', base_path)
base = importlib.util.module_from_spec(spec); sys.modules['c27_demo'] = base; spec.loader.exec_module(base)
original_load = base.load


def load(name, path):
    module = original_load(name, path)
    if name == 'w5_demo_existing':
        if random_password:
            module.getpass = type('Random', (), {'getpass': staticmethod(lambda prompt='': secrets.token_urlsafe(24))})

        def wait_until_stopped(demo, stopped, grace=2):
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
raise SystemExit(base.main())
