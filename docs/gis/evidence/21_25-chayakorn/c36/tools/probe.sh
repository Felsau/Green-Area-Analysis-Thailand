cd <gis-w8-work>/t0-clone
python ../c36/tools/sync_clone.py <green-area-c17> <gis-w8-work>/t0-clone
time ../venv312/Scripts/python.exe -I -B dev/gis_local/upload_058_local.py probe --runtime-dir "<t0-runtime>" --rollback-sql "<gis-w8-work>/c36/058-rollback.sql" 2>&1 | tail -12
