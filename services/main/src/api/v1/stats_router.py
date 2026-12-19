from typing import Optional
from fastapi import APIRouter, Depends, Query, Security
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_
from datetime import datetime, date

from db.postgres.db import get_session
from services.auth_service import AuthService
from models.deal_model import Deal
from models.lead_model import Lead
from models.activity_model import Activity
from models.user_model import User
from models.stage_model import Stage
from schemas.stats_schema import (
    UserStatsResponse,
    UserStatsItem,
    FunnelStatsResponse,
    FunnelStageItem,
)


stats_router = APIRouter(tags=["stats"])


@stats_router.get("/stats/users/", response_model=UserStatsResponse)
async def users_stats(
    start: datetime = Query(...),
    end: datetime = Query(...),
    user = Security(AuthService.get_current_user, scopes=["accounts"]),
    session: AsyncSession = Depends(get_session),
) -> UserStatsResponse:
    # Aggregate per owner_user_id
    deals_q = select(
        Deal.owner_user_id.label("owner"),
        func.count(Deal.id),
        func.coalesce(func.sum(Deal.amount), 0),
    ).where(Deal.created_at >= start, Deal.created_at <= end).group_by(Deal.owner_user_id)

    leads_q = select(
        Lead.owner_user_id.label("owner"), func.count(Lead.id)
    ).where(Lead.created_at >= start, Lead.created_at <= end).group_by(Lead.owner_user_id)

    acts_q = select(
        Activity.owner_user_id.label("owner"), func.count(Activity.id)
    ).where(Activity.created_at >= start, Activity.created_at <= end).group_by(Activity.owner_user_id)

    deals_res = (await session.execute(deals_q)).all()
    leads_res = (await session.execute(leads_q)).all()
    acts_res = (await session.execute(acts_q)).all()

    owners = set([r[0] for r in deals_res] + [r[0] for r in leads_res] + [r[0] for r in acts_res])
    items = []
    if owners:
        users = (await session.execute(select(User).where(User.id.in_(owners)))).scalars().all()
        id_to_user = {u.id: u for u in users}
        for owner_id in owners:
            deals_count = next((int(r[1]) for r in deals_res if r[0] == owner_id), 0)
            deals_amount = float(next((r[2] for r in deals_res if r[0] == owner_id), 0) or 0)
            leads_count = next((int(r[1]) for r in leads_res if r[0] == owner_id), 0)
            acts_count = next((int(r[1]) for r in acts_res if r[0] == owner_id), 0)
            user_obj = id_to_user.get(owner_id)
            items.append(
                UserStatsItem(
                    user_id=owner_id or 0,
                    user_name=(user_obj.name if user_obj else None),
                    deals_count=deals_count,
                    deals_amount=deals_amount,
                    leads_count=leads_count,
                    activities_count=acts_count,
                )
            )

    return UserStatsResponse(start=start, end=end, items=items)


@stats_router.get("/stats/funnel/", response_model=FunnelStatsResponse)
async def funnel_stats(
    start: date = Query(...),
    end: date = Query(...),
    pipeline_id: Optional[int] = Query(None),
    user = Security(AuthService.get_current_user, scopes=["accounts"]),
    session: AsyncSession = Depends(get_session),
) -> FunnelStatsResponse:
    where = [
        Deal.account_id == user.account_id,
        Deal.created_at >= datetime.combine(start, datetime.min.time()),
        Deal.created_at <= datetime.combine(end, datetime.max.time()),
    ]
    if pipeline_id is not None:
        where.append(Deal.pipeline_id == pipeline_id)

    # Aggregate per stage
    q = (
        select(
            Deal.stage_id.label("stage_id"),
            func.count(Deal.id).label("deals_count"),
            func.coalesce(func.sum(Deal.amount), 0).label("deals_amount"),
        )
        .where(*where)
        .group_by(Deal.stage_id)
    )
    rows = (await session.execute(q)).all()

    stage_ids = [r[0] for r in rows]
    stages_map = {}
    if stage_ids:
        stages_res = (
            await session.execute(select(Stage).where(Stage.id.in_(stage_ids)))
        ).scalars().all()
        stages_map = {s.id: s for s in stages_res}

    items = []
    total_closed = 0
    total_won = 0
    for stage_id, deals_count, deals_amount in rows:
        stage = stages_map.get(stage_id)
        stage_name = stage.name if stage else None
        is_won = bool(getattr(stage, "is_closed_won", False))
        is_lost = bool(getattr(stage, "is_closed_lost", False))
        deals_amount = float(deals_amount or 0)
        if is_won:
            total_won += 1
        if is_won or is_lost:
            total_closed += 1
        items.append(
            FunnelStageItem(
                stage_id=stage_id,
                stage_name=stage_name,
                is_closed_won=is_won,
                is_closed_lost=is_lost,
                deals_count=int(deals_count),
                deals_amount=deals_amount,
            )
        )

    win_rate = (total_won / total_closed * 100) if total_closed else 0.0
    for item in items:
        item.win_rate = win_rate
        item.avg_deal_size = (item.deals_amount / item.deals_count) if item.deals_count else 0.0

    return FunnelStatsResponse(start=start, end=end, pipeline_id=pipeline_id, items=items)


