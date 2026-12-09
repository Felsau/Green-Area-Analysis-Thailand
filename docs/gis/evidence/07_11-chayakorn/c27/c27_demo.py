"""C27 screenshot demo wrapper (outside the repository; not committed to green-area-c17).

Runs dev/gis_ui/w5_demo.py's flow unchanged except for one thing: the W5 operator's ledger ceiling
is raised from 054 to 057, because the local T0 was rebuilt to 057 in C25-2. Every other check stays:
the ledger must be exactly 027..057, each applied migration's SHA256 must equal its file in the
checkout, and in addition 055-057 must equal the SHA256 in dev/gis_local/t0-rebuild/upload-05N-approval.json.
No file in the repository is changed. Passwords come only from getpass inside the existing demo.

Usage (PowerShell, from the repo venv):
  python -I -B c27_demo.py --repo <green-area-c17> --runtime-dir <T0 runtime> [--proof-only]
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

NEW_TOP = 57
APPROVED = (55, 56, 57)


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec); sys.modules[name] = module; spec.loader.exec_module(module); return module


def approval_problem(repo, ledger):
    by_version = {row['version']: row['sha256'] for row in ledger}
    for version in APPROVED:
        approval = json.loads((repo / f'dev/gis_local/t0-rebuild/upload-{version:03d}-approval.json').read_text(encoding='utf-8'))
        if set(approval) != {'approval', 'migration_sha256'}:
            return f'C27_APPROVAL_{version:03d}_SHAPE'
        paths = list((repo / 'green-area-backend/migrations').glob(f'{version:03d}_*.sql'))
        if len(paths) != 1:
            return f'C27_APPROVAL_{version:03d}_FILE'
        file_sha = hashlib.sha256(paths[0].read_bytes()).hexdigest()
        if not (approval['migration_sha256'] == file_sha == by_version.get(version)):
            return f'C27_APPROVAL_{version:03d}_MISMATCH'
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, required=True)
    parser.add_argument('--runtime-dir', type=Path, required=True)
    parser.add_argument('--proof-only', action='store_true')
    args = parser.parse_args()
    repo = args.repo.resolve()
    ui = repo / 'dev/gis_ui'
    sys.path[:0] = [str(ui), str(repo / 'dev/gis_local'), str(repo / 'green-area-backend')]
    operator = load('w5_demo_operator', repo / 'dev/gis_local/ldd_publication_v2_local.py')
    original = operator.ledger_problem

    def ledger_problem(ledger, gate, migrations=repo / 'green-area-backend/migrations', top=NEW_TOP):
        problem = original(ledger, gate, migrations, NEW_TOP)  # same 027..top and SHA256 checks
        return problem or approval_problem(repo, ledger)

    operator.ledger_problem = ledger_problem
    operator.LEDGER_TOP = NEW_TOP
    if args.proof_only:
        print(json.dumps(operator.LddPublicationV2Local(args.runtime_dir).proof_a2()))
        return 0
    demo = load('w5_demo_existing', ui / 'phase5_demo.py')
    demo.local_target = lambda root: operator.LddPublicationV2Local(root)

    class W5Demo(demo.Demo):
        def start(self):
            super().start(launchers=(lambda: demo.p.p.m.LddContainer(self.local), lambda: operator.a3.a2.PrepareContainer(self.local)))
    demo.Demo = W5Demo
    sys.argv = [sys.argv[0], 'start', '--runtime-dir', str(args.runtime_dir)]
    return demo.main()


if __name__ == '__main__':
    raise SystemExit(main())
