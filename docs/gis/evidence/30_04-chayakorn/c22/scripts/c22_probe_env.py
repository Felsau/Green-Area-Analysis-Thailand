"""Inside the builder image: library versions, and whether reading tha_admin1 from the ZIP or from the extracted .shp
gives the same source coordinates (Amnat Charoen, TH37)."""
import json
import sys

import fiona
import shapely
from fiona import _env

print('python', sys.version.split()[0], '| shapely', shapely.__version__, '| GEOS', shapely.geos_version_string,
      '| fiona', fiona.__version__, '| GDAL', fiona.__gdal_version__,
      '| PROJ', '.'.join(map(str, _env.get_proj_version())) if hasattr(_env, 'get_proj_version') else 'n/a')


def coords(path):
    with fiona.open(path) as src:
        for f in src:
            if f['properties']['adm1_pcode'] == 'TH37':
                return json.dumps(f['geometry']['coordinates'])


z = coords('zip:///ocha/tha_admin_boundaries.shp.zip!tha_admin1.shp')
s = coords('/shp/tha_admin1.shp')
print('TH37 source coordinates zip == shp:', z == s, len(z), len(s))
