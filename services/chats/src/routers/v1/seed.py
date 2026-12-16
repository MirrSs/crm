from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from datetime import datetime, timedelta

from db.postgres.db import get_session
from models.channel import Channel, Conversation, Message

seed_router = APIRouter(tags=["seed"])


@seed_router.post("/seed/", status_code=status.HTTP_201_CREATED)
async def seed_test_data(session: AsyncSession = Depends(get_session)):
    """Seed the chats database with test channels, conversations, and messages."""
    channel_count = (await session.execute(select(func.count(Channel.id)))).scalar() or 0

    channels = []
    if channel_count == 0:
        channel_data = [
            {"name": "WhatsApp", "type": "whatsapp", "active": True},
            {"name": "Telegram", "type": "telegram", "active": True},
            {"name": "Website Chat", "type": "web", "active": True},
            {"name": "Email Support", "type": "email", "active": False},
        ]
        for data in channel_data:
            ch = Channel(**data)
            session.add(ch)
            channels.append(ch)
        await session.flush()
    else:
        result = await session.execute(select(Channel).limit(4))
        channels = result.scalars().all()

    conv_count = (await session.execute(select(func.count(Conversation.id)))).scalar() or 0

    if conv_count == 0:
        now = datetime.utcnow()
        conversations = []
        conv_data = [
            {"channel_id": channels[0].id, "customer_id": "cust-001", "title": "Order status inquiry"},
            {"channel_id": channels[0].id, "customer_id": "cust-002", "title": "Refund request"},
            {"channel_id": channels[1].id, "customer_id": "cust-003", "title": "Pricing question"},
            {"channel_id": channels[2].id, "customer_id": "cust-004", "title": "Technical support"},
        ]
        for data in conv_data:
            conv = Conversation(**data, last_message_at=now - timedelta(hours=2), unread=2)
            session.add(conv)
            conversations.append(conv)
        await session.flush()

        messages = [
            (conversations[0], "in", "Hi, where is my order?"),
            (conversations[0], "out", "Hello! Could you share your order number?"),
            (conversations[0], "in", "It's #12345."),
            (conversations[1], "in", "I want a refund for my last purchase."),
            (conversations[1], "out", "Sure, I'll look into that for you."),
            (conversations[2], "in", "Do you have enterprise pricing?"),
            (conversations[3], "in", "The chat widget is not loading."),
        ]
        for conv, direction, text in messages:
            msg = Message(
                conversation_id=conv.id,
                direction=direction,
                text=text,
                created_at=now - timedelta(hours=2),
            )
            session.add(msg)

    await session.commit()
    return {"seeded": True}
