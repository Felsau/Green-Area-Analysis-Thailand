# usage: off.sh start <label> <checkout> | stop <label>
cd <gis-w8-work>
if [ "$1" = start ]; then
  rm -f "stop-$2" "off-$2.out"
  (nohup venv312/Scripts/python.exe -I -B c35/tools/c35_gis_off.py --t0-repo t0-clone --runtime-dir "<t0-runtime>" --checkout "$3" --label "$2" --stop-file "stop-$2" --log-dir c35/logs > "off-$2.out" 2>&1; echo "exit=$?" >> "off-$2.out") > /dev/null 2>&1 &
  for i in $(seq 1 60); do grep -qE 'ready|exit=' "off-$2.out" 2>/dev/null && break; sleep .5; done
else
  touch "stop-$2"; for i in $(seq 1 60); do grep -q exit= "off-$2.out" && break; sleep .5; done; rm -f "stop-$2"
fi
cat "off-$2.out"
