"""Synthetic LDD set parts for the C27 screenshots (no real LDD data).

part-a, part-b: 100 m x 100 m squares (10 000 m2 each) in EPSG:32647 around a point well inside
Bangkok (about 100.54E 13.73N), fields LUL1_CODE, LU_CODE, Shape_Area, UTF-8 .cpg.
part-c-broken: same layout as part-a but the .prj is left out on purpose, so validation fails.
"""
import sys
import zipfile
from pathlib import Path
import tempfile

import geopandas as gpd
from shapely.geometry import box

OUT = Path(sys.argv[1])
CX, CY = 666000.0, 1518600.0


def squares(offset_y, codes):
    rows = []
    for i, (main, code) in enumerate(codes):
        x = CX + i * 150.0
        y = CY + offset_y
        g = box(x - 50, y - 50, x + 50, y + 50)
        rows.append({'LUL1_CODE': main, 'LU_CODE': code, 'Shape_Area': g.area, 'geometry': g})
    return gpd.GeoDataFrame(rows, crs='EPSG:32647')


def write_zip(gdf, name, drop=()):
    with tempfile.TemporaryDirectory() as folder:
        shp = Path(folder) / 'parcels.shp'
        gdf.to_file(shp, driver='ESRI Shapefile', encoding='UTF-8')
        cpg = shp.with_suffix('.cpg')
        if not cpg.exists():
            cpg.write_text('UTF-8', encoding='ascii')
        path = OUT / f'{name}.zip'
        with zipfile.ZipFile(path, 'w') as archive:
            for part in sorted(Path(folder).iterdir()):
                if part.suffix.lower() not in drop:
                    archive.write(part, part.name)
        print(name, path.stat().st_size, sorted(zipfile.ZipFile(path).namelist()))


OUT.mkdir(parents=True, exist_ok=True)
write_zip(squares(0.0, [('U', 'U601'), ('U', 'U101'), ('A', 'A101')]), 'part-a')
write_zip(squares(-300.0, [('U', 'U601'), ('F', 'F101')]), 'part-b')
write_zip(squares(-600.0, [('U', 'U101')]), 'part-c-broken', drop=('.prj',))
