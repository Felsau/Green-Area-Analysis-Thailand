"""Analysis package — รวม endpoint ย่อย (districts / urban / timeseries / context /
cooling / custom-area / landuse / access / sufficiency) เป็น `router` เดียว เพื่อให้ maps/__init__.py
mount ได้เหมือน analysis.py เดิม.
"""
from fastapi import APIRouter

from . import districts, urban, timeseries, context, cooling, custom, landuse, access, sufficiency

router = APIRouter()
router.include_router(districts.router)
router.include_router(urban.router)
router.include_router(timeseries.router)
router.include_router(context.router)
router.include_router(cooling.router)
router.include_router(custom.router)
router.include_router(landuse.router)
router.include_router(access.router)
router.include_router(sufficiency.router)
