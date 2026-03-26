import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps import get_db, require_role
from app.models.user import User
from app.services import audit_service, paid_ads_engine

router = APIRouter(prefix="/ads", tags=["paid-ads"])


@router.get("/platform-accounts")
async def list_platform_accounts(
    platform: Optional[str] = Query(None),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
):
    return await paid_ads_engine.list_ad_platform_accounts(session, platform=platform)


@router.post("/platform-accounts", status_code=201)
async def create_platform_account(
    data: dict,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
):
    account = await paid_ads_engine.create_ad_platform_account(session, **data)
    await audit_service.write_audit_log(
        session, action="create_ad_platform_account", resource_type="ad_platform_account",
        resource_id=str(account.id), user_id=current_user.id,
        details={"platform": account.platform, "name": account.account_name},
    )
    return account


@router.post("/promote/{post_id}")
async def promote_winner(
    post_id: uuid.UUID,
    data: dict,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    ad_platform_account_id = data.get("ad_platform_account_id")
    if not ad_platform_account_id:
        raise HTTPException(400, "ad_platform_account_id is required")
    campaign = await paid_ads_engine.promote_winner_to_ad(
        session, post_id,
        uuid.UUID(ad_platform_account_id),
        daily_budget=data.get("daily_budget", 20.0),
        target_roas=data.get("target_roas", 3.0),
        targeting=data.get("targeting"),
    )
    await audit_service.write_audit_log(
        session, action="promote_winner_to_ad", resource_type="ad_campaign",
        resource_id=str(campaign.id), user_id=current_user.id,
        details={"post_id": str(post_id), "budget": campaign.daily_budget},
    )
    return campaign


@router.get("/campaigns")
async def list_campaigns(
    platform: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=200),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator", "analyst")),
):
    return await paid_ads_engine.list_campaigns(session, platform=platform, status=status, limit=limit)


@router.get("/campaigns/{campaign_id}")
async def get_campaign(
    campaign_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator", "analyst")),
):
    return await paid_ads_engine.get_campaign(session, campaign_id)


@router.patch("/campaigns/{campaign_id}/status")
async def update_status(
    campaign_id: uuid.UUID,
    data: dict,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    new_status = data.get("status")
    if not new_status:
        raise HTTPException(400, "status is required")
    campaign = await paid_ads_engine.update_campaign_status(session, campaign_id, new_status)
    await audit_service.write_audit_log(
        session, action="update_campaign_status", resource_type="ad_campaign",
        resource_id=str(campaign_id), user_id=current_user.id,
        details={"new_status": new_status},
    )
    return campaign


@router.post("/campaigns/{campaign_id}/spend")
async def record_spend(
    campaign_id: uuid.UUID,
    data: dict,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator")),
):
    data["campaign_id"] = campaign_id
    return await paid_ads_engine.record_spend(session, **data)


@router.get("/campaigns/{campaign_id}/roas")
async def evaluate_roas(
    campaign_id: uuid.UUID,
    lookback_days: int = Query(7, ge=1, le=90),
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator", "analyst")),
):
    return await paid_ads_engine.evaluate_campaign_roas(session, campaign_id, lookback_days)


@router.post("/auto-manage")
async def auto_manage(
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
):
    results = await paid_ads_engine.auto_manage_campaigns(session)
    await audit_service.write_audit_log(
        session, action="auto_manage_campaigns", resource_type="ad_campaign",
        resource_id="all", user_id=current_user.id,
        details={"campaigns_processed": len(results)},
    )
    return results


@router.get("/summary")
async def ads_summary(
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin", "operator", "analyst")),
):
    return await paid_ads_engine.get_ads_summary(session)
