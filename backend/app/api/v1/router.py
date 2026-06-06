from fastapi import APIRouter

from app.api.v1.admin import router as admin_router
from app.api.v1.analytics import router as analytics_router
from app.api.v1.auth import router as auth_router
from app.api.v1.billing import router as billing_router
from app.api.v1.calendly import router as calendly_router
from app.api.v1.crm import router as crm_router
from app.api.v1.engagement import router as engagement_router
from app.api.v1.integrations_status import router as integrations_status_router
from app.api.v1.intelligence import router as intelligence_router
from app.api.v1.network import router as network_router
from app.api.v1.playbooks import router as playbooks_router
from app.api.v1.scoring import router as scoring_router
from app.api.v1.signals import router as signals_router

v1_router = APIRouter()
v1_router.include_router(auth_router)
v1_router.include_router(admin_router)
v1_router.include_router(signals_router)
v1_router.include_router(scoring_router)
v1_router.include_router(engagement_router)
v1_router.include_router(analytics_router)
v1_router.include_router(crm_router)
v1_router.include_router(billing_router)
v1_router.include_router(calendly_router)
v1_router.include_router(integrations_status_router)
v1_router.include_router(intelligence_router)
v1_router.include_router(playbooks_router)
v1_router.include_router(network_router)
