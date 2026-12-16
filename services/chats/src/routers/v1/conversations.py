from fastapi import APIRouter, Depends, HTTPException, status
from typing import List, Optional, Literal
from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc
from pydantic import BaseModel

from db.postgres.db import get_session
from db.transaction import transaction
from models.channel import Channel, Conversation, Message


class ConversationSchema(BaseModel):
    id: int
    channel_id: int
    customer_id: str
    title: Optional[str] = None
    last_message_at: Optional[datetime] = None
    unread: int = 0

    class Config:
        from_attributes = True


class MessageSchema(BaseModel):
    id: int
    conversation_id: int
    direction: str
    text: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class MessageCreate(BaseModel):
    text: Optional[str] = None
    direction: Literal['in', 'out'] = 'out'


class ConversationsList(BaseModel):
    conversations: List[ConversationSchema]


class MessagesList(BaseModel):
    messages: List[MessageSchema]


router = APIRouter(prefix="/conversations", tags=["conversations"])


@router.get("/", response_model=ConversationsList)
async def list_conversations(channel_id: Optional[int] = None, session: AsyncSession = Depends(get_session)):
    stmt = select(Conversation).order_by(desc(Conversation.last_message_at), desc(Conversation.id))
    if channel_id is not None:
        stmt = stmt.where(Conversation.channel_id == channel_id)
    result = await session.execute(stmt)
    conversations = result.scalars().all()
    return {"conversations": conversations}


@router.post("/", response_model=ConversationSchema, status_code=status.HTTP_201_CREATED)
async def create_conversation(channel_id: int, customer_id: str, title: Optional[str] = None,
                              session: AsyncSession = Depends(get_session)):
    channel = await session.get(Channel, channel_id)
    if not channel:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Channel not found")
    conversation = Conversation(
        channel_id=channel_id,
        customer_id=customer_id,
        title=title,
        last_message_at=None,
        unread=0,
    )
    async with transaction(session):
        session.add(conversation)
        await session.flush()
        await session.refresh(conversation)
    return conversation


@router.get("/{conversation_id}/messages/", response_model=MessagesList)
async def list_messages(conversation_id: int, session: AsyncSession = Depends(get_session)):
    conversation = await session.get(Conversation, conversation_id)
    if not conversation:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found")
    stmt = select(Message).where(Message.conversation_id == conversation_id).order_by(Message.created_at.asc(), Message.id.asc())
    result = await session.execute(stmt)
    messages = result.scalars().all()
    return {"messages": messages}


@router.post("/{conversation_id}/messages/", response_model=MessageSchema, status_code=status.HTTP_201_CREATED)
async def send_message(conversation_id: int, payload: MessageCreate,
                       session: AsyncSession = Depends(get_session)):
    conversation = await session.get(Conversation, conversation_id)
    if not conversation:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found")

    message = Message(
        conversation_id=conversation_id,
        direction=payload.direction,
        text=payload.text,
        created_at=datetime.utcnow(),
    )
    async with transaction(session):
        session.add(message)
        await session.flush()
        await session.refresh(message)

        conversation.last_message_at = message.created_at
        conversation.unread = (conversation.unread or 0) + 1
        await session.flush()

    return message
