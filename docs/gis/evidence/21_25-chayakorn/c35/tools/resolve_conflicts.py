"""Resolve the eight C35 merge conflicts. Usage: python -I resolve_conflicts.py <repo>

Each conflict block is replaced by explicit text. The script stops if the number
of blocks in a file is not the expected one, so nothing is resolved by guesswork.
"""
import re
import subprocess
import sys

REPO = sys.argv[1]
BLOCK = re.compile(r'<<<<<<< HEAD\n(.*?)=======\n(.*?)>>>>>>> origin/07_11-chayakorn-c25\n', re.S)


def resolve(path, *makers):
    full = f'{REPO}/{path}'
    raw = open(full, 'rb').read().decode('utf-8')
    crlf = '\r\n' in raw
    text = raw.replace('\r\n', '\n')
    blocks = BLOCK.findall(text)
    if len(blocks) != len(makers):
        raise SystemExit(f'{path}: expected {len(makers)} blocks, found {len(blocks)}')
    it = iter(makers)
    text = BLOCK.sub(lambda m: next(it)(m.group(1), m.group(2)), text)
    if re.search(r'^(<{7}|={7}|>{7})', text, re.M):
        raise SystemExit(f'{path}: markers left')
    open(full, 'wb').write((text.replace('\n', '\r\n') if crlf else text).encode('utf-8'))
    print('resolved', path, len(blocks))


def once(text, old, new):
    if text.count(old) != 1:
        raise SystemExit(f'expected once: {old!r}')
    return text.replace(old, new)


def main_then_gis(ours, theirs):
    return ours + '\n' + theirs


# .env.example (both): main's file, then the GIS block, still all comments.
resolve('green-area-backend/.env.example', main_then_gis)
resolve('green-area-frontend/.env.example', main_then_gis)

# main.py: main's FastAPI(**_docs), then the GIS runtime and mount.
resolve('green-area-backend/main.py', lambda o, t: o + once(t, 'app = FastAPI()\n', ''))

# Dashboard.js: main's flat map; the GIS handlers act only when GIS is on.
resolve('green-area-frontend/src/Dashboard.js', lambda o, t: once(once(
    o,
    '<div className="canvas" ref={canvasRef}>',
    '<div className="canvas" ref={canvasRef} onMouseLeave={gisConfigured() ? () => setTooltip(null) : undefined}>'),
    'onClick={handleMapClick}', 'onClick={publishedMode?undefined:handleMapClick}'))

resolve('green-area-frontend/src/components/Sidebar.js',
        lambda o, t: o + once(t, "import { AVAILABLE_YEARS } from '../constants';\n", ''))
resolve('green-area-frontend/src/components/tabs/stats/LandusePanel.js',
        lambda o, t: o + once(t, "import { AVAILABLE_YEARS, LANDUSE_SOURCES, LDD_PROVINCES } from '../../../constants';\n", ''))

# useLanduseData.js: main's default year, the GIS setter name and useEffect import.
resolve('green-area-frontend/src/hooks/useLanduseData.js',
        lambda o, t: once(o, '{ useCallback, useRef, useState }', '{ useCallback, useEffect, useRef, useState }'),
        lambda o, t: once(t, 'CURRENT_YEAR', 'LATEST_FULL_YEAR'))

# Dashboard.js needs the import that the gated handler uses.
p = f'{REPO}/green-area-frontend/src/Dashboard.js'
raw = open(p, 'rb').read().decode('utf-8')
nl = '\r\n' if '\r\n' in raw else '\n'
anchor = "import {publishedSnapshotMatches} from './utils/publishedAnalysis';" + nl
open(p, 'wb').write(once(raw, anchor, anchor + "import { gisConfigured } from './utils/gisClient';" + nl).encode('utf-8'))

# districtLayers.js: main's file as it is (district name labels stay).
subprocess.run(['git', '-C', REPO, 'checkout', '--ours', '--',
                'green-area-frontend/src/utils/mapLayers/districtLayers.js'], check=True)
print('districtLayers.js = main')
