#!/bin/bash
# C25-2: T1 on both databases and T2 on the rebuilt T0 at 057.
C=<green-area-c17>; PY=<gis-w5-work>/venv-c22/Scripts/python.exe
RT='<home>/<runtime-dir>'; O=<gis-w6-work>/c25r2/logs; mkdir -p $O; cd $C
hdr() { echo "$1  $(date '+%F %T')  branch=$(git branch --show-current) HEAD=$(git rev-parse HEAD) worktree_clean=$([ -z "$(git status --porcelain)" ] && echo True || echo False)"; }
for db in postgres gis_t1_upgrade; do
 { hdr "C25-2 T1 ($db)"; echo "PS> & \$py -I -B dev\gis_local\tests\t1_cases.py --runtime-dir \$rt --database $db"
   $PY -I -B dev/gis_local/tests/t1_cases.py --runtime-dir "$RT" --database $db; echo "exit=$?  [$(date '+%F %T')]"; } > $O/c25r2-t1-$db.log 2>&1
 echo "T1 $db: $(tail -2 $O/c25r2-t1-$db.log | head -1 | cut -c1-120)"
done
{ hdr "C25-2 T2"; echo "PS> & \$py -I -B dev\gis_local\t2_integration.py --runtime-dir \$rt"
  $PY -I -B dev/gis_local/t2_integration.py --runtime-dir "$RT"; echo "exit=$?  [$(date '+%F %T')]"; } > $O/c25r2-t2.log 2>&1
echo "T2: $(tail -2 $O/c25r2-t2.log | head -1 | cut -c1-160)"
