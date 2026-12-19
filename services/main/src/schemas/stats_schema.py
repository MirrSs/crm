from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime


class UserStatsItem(BaseModel):
    user_id: int
    user_name: Optional[str] = None
    deals_count: int = 0
    deals_amount: float = 0.0
    leads_count: int = 0
    activities_count: int = 0


class UserStatsResponse(BaseModel):
    start: datetime
    end: datetime
    items: List[UserStatsItem]


class FunnelStageItem(BaseModel):
    stage_id: int
    stage_name: Optional[str] = None
    is_closed_won: bool = False
    is_closed_lost: bool = False
    deals_count: int = 0
    deals_amount: float = 0.0
    win_rate: float = 0.0
    avg_deal_size: float = 0.0


class FunnelStatsResponse(BaseModel):
    start: datetime
    end: datetime
    pipeline_id: Optional[int] = None
    items: List[FunnelStageItem]
