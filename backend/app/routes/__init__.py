from fastapi import APIRouter

from app.routes.auth import router as auth_router
from app.routes.audit_logs import router as audit_logs_router
from app.routes.settings import router as settings_router
from app.routes.system import router as system_router
from app.routes.trends import router as trends_router
from app.routes.patterns import router as patterns_router
from app.routes.offers import router as offers_router
from app.routes.content import router as content_router
from app.routes.media import router as media_router
from app.routes.accounts import router as accounts_router
from app.routes.distribution import router as distribution_router
from app.routes.posts import router as posts_router
from app.routes.attribution import router as attribution_router
from app.routes.optimization import router as optimization_router
from app.routes.split_tests import router as split_tests_router
from app.routes.offer_rotation import router as offer_rotation_router
from app.routes.posting_optimizer import router as posting_optimizer_router
from app.routes.hook_mutations import router as hook_mutations_router
from app.routes.email_capture import router as email_capture_router
from app.routes.tracking_pixels import router as tracking_pixels_router
from app.routes.multi_offer import router as multi_offer_router
from app.routes.batch_generation import router as batch_generation_router
from app.routes.hook_intelligence import router as hook_intelligence_router
from app.routes.psychology import router as psychology_router
from app.routes.watchlists import router as watchlists_router
from app.routes.avatar import router as avatar_router
from app.routes.funnels import router as funnels_router
from app.routes.cross_platform import router as cross_platform_router
from app.routes.trend_scoring import router as trend_scoring_router
from app.routes.paid_ads import router as paid_ads_router
from app.routes.ltv import router as ltv_router
from app.routes.sms import router as sms_router
from app.routes.fleet import router as fleet_router
from app.routes.postback import router as postback_router
from app.routes.unified_identity import router as unified_identity_router
from app.routes.owned_distribution import router as owned_distribution_router
from app.routes.product_engine import router as product_engine_router
from app.routes.revenue import router as revenue_router
from app.routes.webhooks import router as webhooks_router
from app.routes.automation import router as automation_router
from app.routes.ops_advisor import router as ops_advisor_router
from app.routes.approval_requests import router as approval_requests_router
from app.routes.publisher_bridge import router as publisher_bridge_router

api_router = APIRouter()
api_router.include_router(auth_router)
api_router.include_router(audit_logs_router)
api_router.include_router(settings_router)
api_router.include_router(system_router)
api_router.include_router(trends_router)
api_router.include_router(patterns_router)
api_router.include_router(offers_router)
api_router.include_router(content_router)
api_router.include_router(media_router)
api_router.include_router(accounts_router)
api_router.include_router(distribution_router)
api_router.include_router(posts_router)
api_router.include_router(attribution_router)
api_router.include_router(optimization_router)
api_router.include_router(split_tests_router)
api_router.include_router(offer_rotation_router)
api_router.include_router(posting_optimizer_router)
api_router.include_router(hook_mutations_router)
api_router.include_router(email_capture_router)
api_router.include_router(tracking_pixels_router)
api_router.include_router(multi_offer_router)
api_router.include_router(batch_generation_router)
api_router.include_router(hook_intelligence_router)
api_router.include_router(psychology_router)
api_router.include_router(watchlists_router)
api_router.include_router(avatar_router)
api_router.include_router(funnels_router)
api_router.include_router(cross_platform_router)
api_router.include_router(trend_scoring_router)
api_router.include_router(paid_ads_router)
api_router.include_router(ltv_router)
api_router.include_router(sms_router)
api_router.include_router(fleet_router)
api_router.include_router(postback_router)
api_router.include_router(unified_identity_router)
api_router.include_router(owned_distribution_router)
api_router.include_router(product_engine_router)
api_router.include_router(revenue_router)
api_router.include_router(webhooks_router)
api_router.include_router(automation_router)
api_router.include_router(ops_advisor_router)
api_router.include_router(approval_requests_router)
api_router.include_router(publisher_bridge_router)
