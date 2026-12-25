"""Read an uploaded LDD package's CRS and Thai text encoding so the officer need not choose them.

Runs in the API right after the ZIP passed ``gis_ldd_storage.preflight_zip``. It only
fills in what the request left as ``auto``; the native worker still checks the CRS
against the ``.prj`` and decodes every text field, so a wrong guess here is rejected
there exactly as a wrong manual choice is today (CRS_MISMATCH / ENCODING_INVALID).
Pure Python, no GDAL: the API image has no native GIS libraries.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import PurePosixPath
import re
import struct
import zipfile

from gis_worker import ldd_policy as policy

SUPPORTED_CRS = ('EPSG:32647', 'EPSG:32648', 'EPSG:4326')
_MAX_PRJ = 65536          # same ceiling the worker applies to .prj
_AUTHORITY = re.compile(r'AUTHORITY\s*\[\s*"EPSG"\s*,\s*"?(\d{4,6})"?\s*\]\s*\]\s*$', re.I)
_UTM_ZONE = re.compile(r'UTM[\s_]*zone[\s_]*(\d{1,2})\s*([NS])', re.I)
# The datum name, not the spheroid: another datum can sit on the WGS 84 spheroid.
_WGS84 = re.compile(r'DATUM\s*\[\s*"(?:D_)?WGS[\s_]*(?:19)?84"', re.I)


@dataclass(frozen=True)
class Declarations:
    crs: str | None        # one of SUPPORTED_CRS, or None when it cannot be told from the .prj
    encoding: str | None   # 'utf-8' / 'cp874' detected from the .dbf, None when not needed or unknown
    has_cpg: bool          # a .cpg exists: leave 'auto' so the worker reads it (incl. "ANSI 874")


def crs_from_wkt(text: str) -> str | None:
    """EPSG code of an LDD .prj (ESRI or OGC WKT), limited to the CRSs the system accepts.

    A trailing EPSG authority wins; otherwise a WGS 84 UTM 47N/48N name or a bare WGS 84
    geographic CRS. Anything else (other datums such as Indian 1975, other zones) is None.
    """
    if not text:
        return None
    horizontal = policy.horizontal_wkt(text) or text
    match = _AUTHORITY.search(horizontal.strip())
    if match:
        code = f'EPSG:{match.group(1)}'
        return code if code in SUPPORTED_CRS else None
    if not _WGS84.search(horizontal):
        return None
    if horizontal.lstrip().upper().startswith('PROJCS'):
        zone = _UTM_ZONE.search(horizontal)
        if zone and zone.group(2).upper() == 'N' and zone.group(1) in ('47', '48'):
            return f'EPSG:326{zone.group(1)}'
        return None
    if horizontal.lstrip().upper().startswith('GEOGCS'):
        return 'EPSG:4326'
    return None


def _text_fields(dbf: bytes) -> tuple[int, int, int, list[tuple[int, int]]] | None:
    """(record count, header length, record length, [(offset, width) of C fields]) or None."""
    if len(dbf) < 32:
        return None
    count, header_len, record_len = struct.unpack_from('<IHH', dbf, 4)
    fields, descriptor, offset = [], 32, 1
    while descriptor + 32 <= header_len and descriptor < len(dbf) and dbf[descriptor] != 13:
        width = dbf[descriptor + 16]
        if chr(dbf[descriptor + 11]) == 'C':
            fields.append((offset, width))
        descriptor += 32
        offset += width
    if offset != record_len or header_len + count * record_len > len(dbf):
        return None
    return count, header_len, record_len, fields


def encoding_from_dbf(dbf: bytes) -> str | None:
    """'utf-8' if every text value decodes as UTF-8, else 'cp874' if every one decodes as
    Windows-874, else None. Same strict per-field decoding the worker does afterwards."""
    layout = _text_fields(dbf)
    if layout is None:
        return None
    count, header_len, record_len, fields = layout
    for codec in ('utf-8', 'cp874'):
        try:
            for i in range(count):
                base = header_len + i * record_len
                for start, width in fields:
                    dbf[base + start:base + start + width].decode(codec, errors='strict')
        except UnicodeError:
            continue
        return codec
    return None


def declarations(source) -> Declarations:
    """Inspect the land-use layer of an (already preflighted) ZIP file object."""
    with zipfile.ZipFile(source) as archive:
        members = {item.filename: item for item in archive.infolist() if not item.is_dir()}
        layer = policy.select_land_use_layer(list(members))
        if layer is None:
            return Declarations(None, None, False)
        stem = str(PurePosixPath(layer).with_suffix('')).casefold()

        def member(suffix):
            for name, item in members.items():
                if name.casefold() == stem + suffix:
                    return item
            return None

        prj, cpg, dbf = member('.prj'), member('.cpg'), member('.dbf')
        crs = None
        if prj is not None and prj.file_size <= _MAX_PRJ:
            crs = crs_from_wkt(archive.read(prj).decode('utf-8-sig', errors='replace'))
        if cpg is not None:
            return Declarations(crs, None, True)
        encoding = encoding_from_dbf(archive.read(dbf)) if dbf is not None else None
        return Declarations(crs, encoding, False)
