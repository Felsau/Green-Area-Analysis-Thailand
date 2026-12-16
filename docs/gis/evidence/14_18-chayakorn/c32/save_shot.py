"""Save a browser screenshot (JPEG) as PNG: format change only, no edits. Prints size and SHA256."""
import hashlib, sys
from PIL import Image
src, dst = sys.argv[1], sys.argv[2]
with Image.open(src) as im:
    im.convert('RGB').save(dst, 'PNG')
    size = im.size
digest = hashlib.sha256(open(dst, 'rb').read()).hexdigest()
print(size, digest, dst.replace('\\', '/').rsplit('/', 1)[-1])
