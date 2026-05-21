"""Personal cabinet endpoints — session history, sites, hosting status."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.auth.dependencies import get_current_user
from src.cabinet.schemas import SessionSummary, SiteItem, SubscriptionStatus
from src.database import get_db
from src.survey.flush import flush_dirty_sessions
from src.survey.flow import FLOW
from src.survey.models import (
    DomainRecord,
    GeneratedSiteRecord,
    SurveySessionRecord,
    UserRecord,
)

router = APIRouter(prefix="/cabinet", tags=["cabinet"])


@router.get("/sessions", response_model=list[SessionSummary])
async def list_sessions(
    user: UserRecord = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[SessionSummary]:
    await flush_dirty_sessions()
    result = await db.execute(
        select(SurveySessionRecord)
        .where(SurveySessionRecord.user_id == user.id)
        .order_by(SurveySessionRecord.created_at.desc())
    )
    sessions = result.scalars().all()

    summaries = []
    for s in sessions:
        sites_result = await db.execute(
            select(GeneratedSiteRecord).where(
                GeneratedSiteRecord.session_id == s.id
            )
        )
        sites_count = len(sites_result.scalars().all())
        progress = FLOW[s.current_state].progress if s.current_state in FLOW else 0
        summaries.append(
            SessionSummary(
                session_id=s.id,
                status=s.status,
                created_at=s.created_at,
                sites_count=sites_count,
                progress=progress,
            )
        )
    return summaries


@router.get("/sites", response_model=list[SiteItem])
async def list_sites(
    user: UserRecord = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[SiteItem]:
    sessions_result = await db.execute(
        select(SurveySessionRecord.id).where(
            SurveySessionRecord.user_id == user.id
        )
    )
    session_ids = [row[0] for row in sessions_result.all()]
    if not session_ids:
        return []

    sites_result = await db.execute(
        select(GeneratedSiteRecord)
        .where(GeneratedSiteRecord.session_id.in_(session_ids))
        .order_by(GeneratedSiteRecord.created_at.desc())
    )
    sites = sites_result.scalars().all()

    return [
        SiteItem(
            site_id=s.id,
            session_id=s.session_id,
            variant_number=s.variant_number,
            preview_hash=s.preview_hash,
            is_selected=s.is_selected,
            created_at=s.created_at,
        )
        for s in sites
    ]


@router.get("/subscription", response_model=SubscriptionStatus)
async def get_subscription(
    user: UserRecord = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SubscriptionStatus:
    sessions_result = await db.execute(
        select(SurveySessionRecord.id).where(
            SurveySessionRecord.user_id == user.id
        )
    )
    session_ids = [row[0] for row in sessions_result.all()]
    if not session_ids:
        return SubscriptionStatus(has_active_hosting=False, active_domains=[])

    domains_result = await db.execute(
        select(DomainRecord).where(
            DomainRecord.session_id.in_(session_ids),
            DomainRecord.status == "active",
        )
    )
    active_domains = [d.domain_name for d in domains_result.scalars().all()]

    return SubscriptionStatus(
        has_active_hosting=len(active_domains) > 0,
        active_domains=active_domains,
    )
