"""Cache readiness for one place and year — the admin "is it ready?" check.

Before a user test the admin needs to know, for the province / district / year the
testers will open, which results are already computed with the current logic and
which will make the first visitor wait for Google Earth Engine. Until now that took a
developer reading Supabase by hand.

Each dataset below names the cache table the real endpoint reads, the freshness rule
that endpoint applies (the same function or version constant, so the two cannot drift
apart silently), and the endpoint that recomputes it. Warming a row means calling that
endpoint once; nothing here writes to the database.

Status values are facts, not verdicts: "ready" = the endpoint would serve this row,
"stale" = a row exists but the endpoint would discard and recompute it, "missing" = no
row for this place and year.
"""
from urllib.parse import quote, urlencode

from dependencies import (CURRENT_CACHE_VERSION, RECOMMEND_CACHE_VERSION, computed_before_year_end,
                          monthly_row_outdated)
from ldd import ldd_row_usable, ldd_source_for
from routers.ndvi.compute import _is_stale


def _version_at_least(current, default=1):
    return lambda row: (row.get("cache_version") or default) >= current


# key, Thai label, province table, district table, district column style, freshness
# (province, district), endpoint path builders (province, district)
# district style "table" = separate district_* table, "column" = same table, district NULL
# for the province row.
DATASETS = [
    {
        "key": "ndvi_annual", "label": "NDVI และพื้นที่สีเขียวรายปี (รวมเรือนยอดไม้)",
        "tables": ("ndvi_annual", "district_ndvi_annual"), "district_style": "table",
        "fresh": (lambda r: not _is_stale(r, require_validation=True),
                  lambda r: not _is_stale(r)),
        "paths": ("/ndvi/{p}", "/ndvi/{p}/districts/{d}"),
    },
    {
        "key": "ndvi_monthly", "label": "NDVI รายเดือน",
        "tables": ("ndvi_monthly", "district_ndvi_monthly"), "district_style": "table",
        "fresh": (_version_at_least(CURRENT_CACHE_VERSION),) * 2,
        "paths": ("/ndvi/{p}/monthly", "/ndvi/{p}/districts/{d}/monthly"),
    },
    {
        "key": "lst_annual", "label": "อุณหภูมิพื้นผิว (LST) รายปี",
        "tables": ("province_lst_annual", "district_lst_annual"), "district_style": "table",
        "fresh": (_version_at_least(CURRENT_CACHE_VERSION),) * 2,
        "paths": ("/lst/{p}", "/lst/{p}/districts/{d}"),
    },
    {
        "key": "lst_monthly", "label": "อุณหภูมิพื้นผิว (LST) รายเดือน",
        "tables": ("province_lst_monthly", "district_lst_monthly"), "district_style": "table",
        "fresh": (_version_at_least(CURRENT_CACHE_VERSION),) * 2,
        "paths": ("/lst/{p}/monthly", "/lst/{p}/districts/{d}/monthly"),
    },
    {
        "key": "urban", "label": "ค่าเฉพาะเขตเมือง (ใช้จัดอันดับ m²/คน)",
        "tables": ("urban_ndvi_annual", "urban_ndvi_annual"), "district_style": "column",
        "fresh": (_version_at_least(CURRENT_CACHE_VERSION),) * 2,
        "paths": ("/analysis/urban-subset/{p}", "/analysis/urban-subset/{p}?district_name={d}"),
    },
    {
        "key": "access_300m", "label": "ประชากรในระยะ 300 ม. จากต้นไม้",
        "tables": ("access_300m", "access_300m"), "district_style": "column",
        "fresh": (_version_at_least(CURRENT_CACHE_VERSION),) * 2,
        "paths": ("/analysis/access-300m/{p}", "/analysis/access-300m/{p}?district_name={d}"),
    },
    {
        "key": "recommend", "label": "จุดแนะนำปลูกต้นไม้",
        "tables": ("planting_recommendations", "planting_recommendations"), "district_style": "column",
        "fresh": (_version_at_least(RECOMMEND_CACHE_VERSION, default=0),) * 2,
        "paths": ("/recommend/{p}", "/recommend/{p}/districts/{d}"),
    },
]


def _warm_path(template: str, province: str, district: str | None, year: int) -> str:
    path, _, query = template.partition("?")
    path = path.replace("{p}", quote(province, safe="")).replace("{d}", quote(district or "", safe=""))
    params = {"year": year}
    if query:  # only "district_name={d}" today
        params["district_name"] = district
    return f"{path}?{urlencode(params)}"


def dataset_status(ds: dict, level: int, row: dict | None, province: str) -> str:
    if row is None:
        return "missing"
    # recommendation points saved before this province had LDD are recomputed on the next visit
    if ds["key"] == "recommend" and not ldd_row_usable(row, ldd_source_for(province)):
        return "stale"
    # access_300m uses fixed WorldCover/WorldPop epochs, not the year's imagery
    outdated = monthly_row_outdated if ds["key"].endswith("_monthly") else computed_before_year_end
    unfinished = ds["key"] != "access_300m" and outdated(row)
    return "ready" if ds["fresh"][level](row) and not unfinished else "stale"


def cache_status(read_row, province: str, year: int, district: str | None = None) -> list[dict]:
    """Status of every dataset for one place and year.

    read_row(table, province, district_or_None, year, district_style) returns the cached
    row or None. It is injected so tests need no Supabase.
    level 0 = province rows, level 1 = district rows (only when a district is given).
    """
    out = []
    levels = [(0, None)] + ([(1, district)] if district else [])
    for level, dist in levels:
        for ds in DATASETS:
            row = read_row(ds["tables"][level], province, dist, year, ds["district_style"])
            out.append({
                "level": "district" if level else "province",
                "key": ds["key"], "label": ds["label"], "table": ds["tables"][level],
                "status": dataset_status(ds, level, row, province),
                "cache_version": row.get("cache_version") if row else None,
                "cached_at": row.get("created_at") if row else None,
                "warm_path": _warm_path(ds["paths"][level], province, dist, year),
            })
    return out
