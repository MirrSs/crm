from fastapi import APIRouter, Depends, HTTPException, status
from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel

from db.postgres.db import get_session
from db.transaction import transaction
from models.channel import Channel


class ChannelSchema(BaseModel):
    id: int
    name: str
    type: str
    active: bool

    class Config:
        from_attributes = True


class ChannelCreate(BaseModel):
    name: str
    type: str
    active: bool = True


class ChannelsList(BaseModel):
    channels: List[ChannelSchema]


router = APIRouter(prefix="/channels", tags=["channels"])


@router.get("/", response_model=ChannelsList)
async def list_channels(session: AsyncSession = Depends(get_session)):
    result = await session.execute(select(Channel).order_by(Channel.id.desc()))
    channels = result.scalars().all()
    return {"channels": channels}


@router.post("/", response_model=ChannelSchema, status_code=status.HTTP_201_CREATED)
async def create_channel(payload: ChannelCreate, session: AsyncSession = Depends(get_session)):
    channel = Channel(name=payload.name, type=payload.type, active=payload.active)
    async with transaction(session):
        session.add(channel)
        await session.flush()
        await session.refresh(channel)
    return channel


@router.get("/{channel_id}/", response_model=Optional[ChannelSchema])
async def get_channel(channel_id: int, session: AsyncSession = Depends(get_session)):
    channel = await session.get(Channel, channel_id)
    if not channel:
        return None
    return channel
