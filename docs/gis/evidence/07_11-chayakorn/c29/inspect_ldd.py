"""List landuse layers, fields and U601 counts in LDD zips (read-only, via /vsizip)."""
import sys, zipfile, pyogrio
for z in sys.argv[1:]:
    for s in [n for n in zipfile.ZipFile(z).namelist() if n.lower().endswith('.shp')]:
        path = f'/vsizip/{z}/{s}'
        try:
            info = pyogrio.read_info(path)
        except Exception as e:
            print('skip', ascii(s)[:60], type(e).__name__); continue
        if 'LU_CODE' not in list(info['fields']):
            print('no LU_CODE', ascii(s)[:60]); continue
        df = pyogrio.read_dataframe(path, read_geometry=False)
        n = int((df['LU_CODE'].astype(str).str.strip() == 'U601').sum())
        print(ascii(s), info['crs'], info['features'], 'U601=', n, list(df.columns))
