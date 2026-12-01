"""Run dev/gis_local/build_ldd_boundaries.py natively (Windows venv, the C12 way) instead of in the Docker image.

The builder imports gis_worker from /app; here green-area-backend of the clone is put on sys.path first.
Usage: python -I -B c22_run_builder_native.py <clone> <builder args...>
"""
import sys
from pathlib import Path

clone = Path(sys.argv[1])
sys.path.insert(0, str(clone / 'green-area-backend'))
sys.path.insert(0, str(clone / 'dev' / 'gis_local'))
import build_ldd_boundaries  # noqa: E402

import fiona  # noqa: E402
import shapely  # noqa: E402
print('python', sys.version.split()[0], '| shapely', shapely.__version__, '| GEOS', shapely.geos_version_string,
      '| fiona', fiona.__version__, '| GDAL', fiona.__gdal_version__, flush=True)
build_ldd_boundaries.main(sys.argv[2:])
