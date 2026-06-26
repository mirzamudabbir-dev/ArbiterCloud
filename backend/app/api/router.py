from fastapi import APIRouter

from app.api.v1 import (
    admin,
    auth,
    billing,
    carbon,
    catalog,
    edge,
    integrations,
    mode,
    policies,
    reporting,
    sse,
    unit_economics,
    validation,
    waitlist,
    workload_groups,
    workloads,
)

router = APIRouter(prefix="/api/v1")
router.include_router(waitlist.router)  # public — no auth, registered first
router.include_router(auth.router)
router.include_router(admin.router)
router.include_router(mode.router)
router.include_router(catalog.router)
router.include_router(carbon.router)
router.include_router(workloads.router)
router.include_router(workload_groups.router)
router.include_router(policies.router)
router.include_router(validation.router)
router.include_router(reporting.router)
router.include_router(sse.router)
router.include_router(unit_economics.router)
router.include_router(edge.router)
router.include_router(integrations.router)
router.include_router(billing.router)
