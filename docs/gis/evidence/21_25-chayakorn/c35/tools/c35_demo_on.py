"""C35 item 8: the C32 demo (c27_demo.py) unchanged, plus a stop file.

Outside the repository. The demo normally stops on Ctrl+C only; this also stops it, through the same
clean shutdown, when the file named by C35_STOP_FILE appears. The password still comes only from getpass.

Usage: python -I -B c35_demo_on.py <c27_demo.py> <stop-file> --repo <clone> --runtime-dir <T0 runtime>
"""
import importlib.util
from pathlib import Path
import sys

base_path, stop_file = Path(sys.argv[1]), Path(sys.argv[2])
sys.argv = [str(base_path), *sys.argv[3:]]
if stop_file.exists():
    raise SystemExit('STOP_FILE_ALREADY_EXISTS')
spec = importlib.util.spec_from_file_location('c27_demo', base_path)
base = importlib.util.module_from_spec(spec); sys.modules['c27_demo'] = base; spec.loader.exec_module(base)
original_load = base.load


def load(name, path):
    module = original_load(name, path)
    if name == 'w5_demo_existing':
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
raise SystemExit(base.main())
