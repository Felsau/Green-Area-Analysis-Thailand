"""Count pixels that differ between a GIS-off picture and the main picture taken with the same steps."""
import sys
from PIL import Image, ImageChops
d = sys.argv[1]
for a, b in (('c35-main-map', 'c35-7a-gis-off-map'), ('c35-main-map-menu', 'c35-7a2-gis-off-map-menu'),
             ('c35-main-bangkok', 'c35-7a3-gis-off-bangkok'), ('c35-main-bangkok', 'c35-7a3-gis-off-bangkok-first-load')):
    x, y = (Image.open(f'{d}/{n}.png').convert('RGB') for n in (a, b))
    diff = ImageChops.difference(x, y)
    n = sum(1 for p in diff.getdata() if p != (0, 0, 0))
    print(f'{a} vs {b}: size {x.size} {y.size}, differing pixels {n}, bbox {diff.getbbox()}, max channel diff {max(m for _, m in diff.getextrema())}')
