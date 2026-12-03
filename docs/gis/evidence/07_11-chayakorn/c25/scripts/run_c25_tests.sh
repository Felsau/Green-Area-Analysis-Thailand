#!/bin/bash
# C25 test runs: backend, native, T1 (both DBs), T2 at the committed HEAD of 07_11-chayakorn-c25.
# Paths are replaced by placeholders in this evidence copy; the run used the real local paths.
C=<green-area-c17>; O=<gis-w5-work>/c25w/logs; PY=<gis-w5-work>/venv-c22/Scripts/python.exe
RT='<runtime-c17>'
hdr() { echo "$1  $(date '+%F %T')  repo=<green-area-c17> branch=$(git -C $C branch --show-current) HEAD=$(git -C $C rev-parse HEAD) gis-unlock=$(git -C $C rev-parse --short gis-unlock) worktree_clean=$([ -z "$(git -C $C status --porcelain)" ] && echo True || echo False)"; echo "host: Windows 11 · Git Bash · python=<gis-w5-work>/venv-c22 (Python $($PY -c 'import sys;print(sys.version.split()[0])'))"; }
cd $C/green-area-backend
{ hdr "C25 backend"; echo "env: GIS_NATIVE_RUNTIME=${GIS_NATIVE_RUNTIME:-<unset>} · no other variables set"; echo "cwd: <green-area-c17>/green-area-backend"
  echo "cmd: \$py -m pytest -q -rs -p no:cacheprovider --junitxml=<gis-w5-work>/c25w/logs/c25-backend.xml"
  $PY -m pytest -q -rs -p no:cacheprovider --junitxml=<gis-w5-work>/c25w/logs/c25-backend.xml; echo "exit $?"; } > $O/c25-backend.log 2>&1
TESTS="tests/test_ldd_policy_native.py tests/test_ldd_prepare_native.py tests/test_ldd_publication_native.py tests/test_geotiff_native.py tests/test_geotiff_prepare_native.py tests/test_geotiff_publication_native.py tests/test_gis_native_provider.py"
{ hdr "C25 native"; echo "image: gis-native-runtime:c25 $(docker image inspect gis-native-runtime:c25 --format '{{.Id}}')"
  echo "env (from gis_worker/Dockerfile): GIS_NATIVE_RUNTIME=pinned PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 GDAL_NUM_THREADS=1 PROJ_NETWORK=OFF"
  echo "cmd (cwd <green-area-c17>/green-area-backend): docker run --rm -v \"<green-area-c17>\green-area-backend:/src:ro\" -w /src gis-native-runtime:c25 sh -c \"pip install --quiet --no-cache-dir pytest && python -m pytest -q -rs -p no:cacheprovider $TESTS\""
  MSYS_NO_PATHCONV=1 docker run --rm -v "$(pwd -W):/src:ro" -w /src gis-native-runtime:c25 sh -c "pip install --quiet --no-cache-dir pytest && python -m pytest -q -rs -p no:cacheprovider $TESTS"; echo "exit $?"; } > $O/c25-native.log 2>&1
cd $C
for db in postgres gis_t1_upgrade; do
 { hdr "C25 T1 ($db)"; echo "rt = <runtime-c17> (path only, from docker inspect green-area-gis-t0-db)"; echo "env: none set"
   echo "PS> & \$py -I -B dev\gis_local\tests\t1_cases.py --runtime-dir \$rt --database $db"
   $PY -I -B dev/gis_local/tests/t1_cases.py --runtime-dir "$RT" --database $db; echo "exit=$?  [$(date '+%F %T')]"; } > $O/c25-t1-$db.log 2>&1
done
{ hdr "C25 T2"; echo "rt = <runtime-c17> (path only)"; echo "env: none set"
  echo "PS> & \$py -I -B dev\gis_local\t2_integration.py --runtime-dir \$rt"
  $PY -I -B dev/gis_local/t2_integration.py --runtime-dir "$RT"; echo "exit=$?  [$(date '+%F %T')]"; } > $O/c25-t2.log 2>&1
for f in $O/*.log $O/*.xml; do python -I <gis-w5-work>/sanitize_paths.py "$f" >/dev/null; sed -i 's#<home>[\/]<runtime-dir-name>#<runtime-c17>#g' "$f"; done
python -I -c "
p=r'<gis-w5-work>/c25w/logs/c25-backend.xml';b=open(p,'rb').read()
for k in (b'<green-area-c17>',b'<gis-w5-work>',b'<home>',b'<runtime-c17>'): b=b.replace(k,b'&lt;'+k[1:-1]+b'&gt;')
open(p,'wb').write(b)"
for f in $O/c25-backend.log $O/c25-native.log $O/c25-t1-*.log $O/c25-t2.log; do echo "== $(basename $f)"; tail -2 $f; done
