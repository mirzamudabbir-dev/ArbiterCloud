from fastapi import APIRouter

from app.api.v1 import auth, carbon, catalog, mode, workloads

router = APIRouter(prefix="/api/v1")
router.include_router(auth.router)
router.include_router(mode.router)
router.include_router(catalog.router)
router.include_router(carbon.router)
router.include_router(workloads.router)
