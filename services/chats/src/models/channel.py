from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Text, Boolean
from sqlalchemy.orm import relationship
from sqlalchemy.sql.functions import now

from models.base_model import BaseModel


class Channel(BaseModel):
    __tablename__ = "channels"

    name = Column(String(255), nullable=False)
    type = Column(String(64), nullable=False)
    active = Column(Boolean, default=True, nullable=False)

    conversations = relationship("Conversation", back_populates="channel", cascade="all, delete-orphan")


class Conversation(BaseModel):
    __tablename__ = "conversations"

    channel_id = Column(Integer, ForeignKey("channels.id", ondelete="CASCADE"), nullable=False, index=True)
    customer_id = Column(String(255), nullable=False, index=True)
    title = Column(String(255), nullable=True)
    last_message_at = Column(DateTime, nullable=True)
    unread = Column(Integer, default=0, nullable=False)

    channel = relationship("Channel", back_populates="conversations")
    messages = relationship("Message", back_populates="conversation", cascade="all, delete-orphan")


class Message(BaseModel):
    __tablename__ = "messages"

    conversation_id = Column(Integer, ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False, index=True)
    direction = Column(String(16), nullable=False)  # 'in' or 'out'
    text = Column(Text, nullable=True)

    conversation = relationship("Conversation", back_populates="messages")
