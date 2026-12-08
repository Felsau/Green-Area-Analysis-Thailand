#!/bin/bash
# C25-2: rebuild T0 from empty to 057 following dev/gis_local/t0-rebuild/README.md
# (+ README-sections-11-12b-13.md for steps 11 and 12b). Stops at the first failing step.
C=<green-area-c17>
PY=<gis-w5-work>/venv-c22/Scripts/python.exe
RT='<home>/<runtime-dir>'
O=<gis-w6-work>/c25r2/t0
START=${1:-01}
cd $C || exit 9
n=0
step() {  # step <id> <cmd...>
  local id=$1; shift
  if [[ "$id" < "$START" ]]; then return 0; fi
  { echo "step $id  $(date '+%F %T')  branch=$(git branch --show-current) HEAD=$(git rev-parse --short HEAD)"
    echo "cmd: $*" | sed "s#$RT#<rt>#g"; "$@"; echo "exit=$?"; } > "$O/$id.log" 2>&1
  local rc=$(tail -1 "$O/$id.log" | sed 's/exit=//')
  echo "$id rc=$rc $(tail -2 "$O/$id.log" | head -1 | cut -c1-160)"
  [ "$rc" = 0 ] || { echo "STOP at $id"; exit 1; }
}
retry_once() {  # 047 probe may fail at random (README step 11): one retry
  local id=$1; shift
  step "$id" "$@" || true
}
step 01a $PY -I -B dev/gis_local/manage.py prepare --runtime-dir $RT
step 01b $PY -I -B dev/gis_local/manage.py start --runtime-dir $RT
step 02a $PY -I -B dev/gis_local/t1_database.py clone-empty --runtime-dir $RT
step 02b $PY -I -B dev/gis_local/t1_database.py baseline --runtime-dir $RT --database postgres
step 02c $PY -I -B dev/gis_local/t1_database.py baseline --runtime-dir $RT --database gis_t1_upgrade
step 03 $PY -I -B dev/gis_local/t0-rebuild/seed_runtime.py --runtime-dir $RT
step 04a $PY -I -B dev/gis_local/t1_database.py migrate --runtime-dir $RT --database postgres --review dev/gis_local/t1-review.json
step 04b $PY -I -B dev/gis_local/t1_database.py migrate --runtime-dir $RT --database gis_t1_upgrade --review dev/gis_local/t1-review.json
step 04c $PY -I -B dev/gis_local/t2_local.py migrate --runtime-dir $RT --review dev/gis_local/t2-review.json
step 05a $PY -I -B dev/gis_worker/t3_identity.py --runtime-dir $RT --review dev/gis_local/t0-rebuild/t3-identity-independent-review.json
step 05b $PY -I -B dev/gis_local/t3_local.py migrate --runtime-dir $RT --review dev/gis_local/t3-review.json
step 06a $PY -I -B dev/gis_local/t0-rebuild/run_032_033.py "$(pwd -W)" $RT 32
step 06b $PY -I -B dev/gis_local/t0-rebuild/run_032_033.py "$(pwd -W)" $RT 33
step 07a $PY -I -B dev/gis_ui/phase2_local.py migrate --runtime-dir $RT --review dev/gis_local/t0-rebuild/review-034.json
step 07b $PY -I -B dev/gis_ui/phase3_local.py migrate --runtime-dir $RT --review dev/gis_local/t0-rebuild/review-035.json
step 07c $PY -I -B dev/gis_ui/phase4_local.py migrate --runtime-dir $RT --review dev/gis_local/t0-rebuild/review-036.json
step 08a $PY -I -B dev/gis_local/publication_local.py migrate --runtime-dir $RT --review dev/gis_local/publication-review.json
step 08b $PY -I -B dev/gis_local/ldd_prepare_local.py migrate --runtime-dir $RT --review dev/gis_local/ldd-prepare-review.json
step 08c $PY -I -B dev/gis_local/ldd_publication_local.py migrate --runtime-dir $RT --version 39 --review dev/gis_local/ldd-publication-review.json
step 08d $PY -I -B dev/gis_local/ldd_publication_local.py migrate --runtime-dir $RT --version 40 --review dev/gis_local/ldd-publication-fix-review.json
step 08e $PY -I -B dev/gis_local/geotiff_prepare_local.py migrate --runtime-dir $RT --review dev/gis_local/geotiff-prepare-review.json
step 08f $PY -I -B dev/gis_local/geotiff_publication_local.py migrate --runtime-dir $RT --review dev/gis_local/geotiff-publication-review.json
step 09a $PY -I -B dev/gis_local/gee_mock_local.py probe --runtime-dir $RT --review dev/gis_local/gee-mock-review.json
step 09b $PY -I -B dev/gis_local/gee_mock_local.py migrate --runtime-dir $RT --review dev/gis_local/gee-mock-review.json
step 10a $PY -I -B dev/gis_local/tests/t1_cases.py --runtime-dir $RT --database postgres
step 10b $PY -I -B dev/gis_local/tests/t1_cases.py --runtime-dir $RT --database gis_t1_upgrade
for pair in "a:gee_live:gee-live" "c:gee_safety:gee-safety" "e:gee_transport:gee-transport" "g:gee_genuine:gee-genuine"; do
  IFS=: read k mod rev <<< "$pair"
  if [ "$mod" = gee_genuine ] && [[ ! "11$k" < "$START" ]]; then
    ( step 11$k $PY -I -B dev/gis_local/legacy_v1_probe.py ${mod}_local.py probe --runtime-dir $RT --review dev/gis_local/$rev-review.json ) \
      || step 11${k}r $PY -I -B dev/gis_local/legacy_v1_probe.py ${mod}_local.py probe --runtime-dir $RT --review dev/gis_local/$rev-review.json
  else
    step 11$k $PY -I -B dev/gis_local/legacy_v1_probe.py ${mod}_local.py probe --runtime-dir $RT --review dev/gis_local/$rev-review.json
  fi
  step 11$(echo $k | tr 'aceg' 'bdfh') $PY -I -B dev/gis_local/${mod}_local.py migrate --runtime-dir $RT --review dev/gis_local/$rev-review.json
done
step 12a $PY -I -B dev/gis_local/gee_dashboard_local.py probe --runtime-dir $RT
step 12b $PY -I -B dev/gis_local/gee_dashboard_local.py migrate --runtime-dir $RT --approval dev/gis_local/t0-rebuild/gee-dashboard-048-approval.json
for v in 049 050 051 052; do
  step 12_${v}p $PY -I -B dev/gis_local/upload_${v}_local.py probe --runtime-dir $RT
  step 12_${v}m $PY -I -B dev/gis_local/upload_${v}_local.py migrate --runtime-dir $RT --approval dev/gis_local/t0-rebuild/upload-${v}-approval.json
done
step 12x_053p $PY -I -B dev/gis_local/method_v2_local.py probe --version 53 --runtime-dir $RT
step 12x_053m $PY -I -B dev/gis_local/method_v2_local.py migrate --version 53 --runtime-dir $RT --approval dev/gis_local/t0-rebuild/method-053-approval.json
step 12x_054p $PY -I -B dev/gis_local/method_v2_local.py probe --version 54 --runtime-dir $RT
step 12x_054m $PY -I -B dev/gis_local/method_v2_local.py migrate --version 54 --runtime-dir $RT --approval dev/gis_local/t0-rebuild/manifest-054-approval.json
for v in 055 056 057; do
  step 12y_${v}p $PY -I -B dev/gis_local/upload_${v}_local.py probe --runtime-dir $RT
  step 12y_${v}m $PY -I -B dev/gis_local/upload_${v}_local.py migrate --runtime-dir $RT --approval dev/gis_local/t0-rebuild/upload-${v}-approval.json
done
SQL="BEGIN READ ONLY; SET LOCAL ROLE service_role; SELECT r->>'database_name' AS db, r->>'cluster_name' AS cluster_name, r->>'mode' AS mode, r->>'activation_enabled' AS activation_enabled, jsonb_array_length(r->'migration_versions') AS n_migrations FROM public.gis_readiness() r; ROLLBACK;"
VER="BEGIN READ ONLY; SELECT 'installed migrations (' || count(*) || '): ' || string_agg(version::text, ',' ORDER BY version) FROM gis.schema_migrations; ROLLBACK;"
for db in postgres gis_t1_upgrade; do
  step 13_$db sh -c "docker exec green-area-gis-t0-db psql -X -q -P pager=off -U postgres -d $db -c \"$SQL\" && docker exec green-area-gis-t0-db psql -X -qAt -U postgres -d $db -c \"$VER\""
done
echo DONE
