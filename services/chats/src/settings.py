import os

ENVIROMENT = os.getenv("ENVIROMENT")

# Chats-specific Postgres config (falls back to generic POSTGRES_* vars)
POSTGRES_USER = os.getenv("CHATS_POSTGRES_USER", os.getenv("POSTGRES_USER", "dev"))
POSTGRES_PASSWORD = os.getenv("CHATS_POSTGRES_PASSWORD", os.getenv("POSTGRES_PASSWORD", "1010"))
POSTGRES_DB = os.getenv("CHATS_POSTGRES_DB", os.getenv("POSTGRES_DB", "chats-db"))
POSTGRES_HOST = os.getenv("CHATS_POSTGRES_HOST", os.getenv("POSTGRES_HOST", "chats-db"))
POSTGRES_PORT = os.getenv("CHATS_POSTGRES_PORT", os.getenv("POSTGRES_PORT", "5432"))

DATABASE_URL = f"postgresql+asyncpg://{POSTGRES_USER}:{POSTGRES_PASSWORD}@{POSTGRES_HOST}:{POSTGRES_PORT}/{POSTGRES_DB}"
