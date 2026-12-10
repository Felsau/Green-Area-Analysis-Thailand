"""Step 2 prep: pull the land-use shapefile out of an LDD ZIP so c31_ldd_breakdown.py can read it.

LDD ZIPs often store Thai member names without the UTF-8 flag (cp874), which GDAL's
/vsizip/ cannot open. This script decodes the names, picks the land-use .shp (the only one,
or the one whose name looks like land use) and copies its sidecar files into --out-dir.
The ZIP is only read. Same selection rules as c30_points.py.

Usage: python -I c31_extract_ldd.py --zip <LDD zip> --out-dir ldd/<province>
Prints the .shp path, the field list and the CRS.
"""

from __future__ import annotations

import argparse
import sys
import zipfile
from pathlib import Path

import pyogrio

SHAPEFILE_EXTS = {".shp", ".shx", ".dbf", ".prj", ".cpg", ".sbn", ".sbx", ".qix"}


def decode_name(info: zipfile.ZipInfo) -> str:
    if info.flag_bits & 0x800:
        return info.filename
    raw = info.filename.encode("cp437")
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("cp874", errors="replace")


def pick_shp(zf: zipfile.ZipFile) -> zipfile.ZipInfo:
    shps = [i for i in zf.infolist() if not i.is_dir() and decode_name(i).lower().endswith(".shp")]
    if not shps:
        raise FileNotFoundError("no .shp in ZIP")
    if len(shps) == 1:
        return shps[0]
    for i in shps:
        stem = Path(decode_name(i)).stem.lower()
        if stem == "lu" or any(t in stem for t in ("landuse", "land_use", "lu_", "_lu", "ldd")):
            return i
    raise ValueError("several .shp members and none looks like land use: "
                     + ", ".join(decode_name(i) for i in shps))


def extract(zip_path: Path, out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path) as zf:
        shp = pick_shp(zf)
        parent = str(Path(shp.filename).parent).replace("\\", "/")
        stem = Path(shp.filename).stem.lower()
        result = None
        for info in zf.infolist():
            if info.is_dir():
                continue
            ext = Path(info.filename).suffix.lower()
            if (str(Path(info.filename).parent).replace("\\", "/") != parent
                    or ext not in SHAPEFILE_EXTS or Path(info.filename).stem.lower() != stem):
                continue
            dest = out_dir / f"landuse{ext}"
            dest.write_bytes(zf.read(info))
            if ext == ".shp":
                result = dest
    if result is None:
        raise FileNotFoundError("failed to extract .shp")
    return result


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--zip", type=Path, required=True)
    ap.add_argument("--out-dir", type=Path, required=True)
    a = ap.parse_args(argv)
    shp = extract(a.zip, a.out_dir)
    info = pyogrio.read_info(shp)
    print(f"shp={shp} features={info['features']} crs={info['crs']}")
    print("fields=" + ",".join(info["fields"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
