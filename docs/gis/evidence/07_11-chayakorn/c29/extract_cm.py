"""Extract only the LU_* landuse layer of the Chiang Mai LDD zip (cp874 names, no UTF-8 flag) into an output folder."""
import sys, zipfile, pathlib
src, out = sys.argv[1], pathlib.Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
with zipfile.ZipFile(src) as z:
    for info in z.infolist():
        raw = info.filename.encode('utf-8') if info.flag_bits & 0x800 else info.filename.encode('cp437')
        base = pathlib.PurePosixPath(raw.decode('cp874', errors='replace')).name
        if base.startswith('LU_') and base.isascii():
            (out / base).write_bytes(z.read(info)); print(base, info.file_size)
