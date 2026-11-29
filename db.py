"""Un singur loc pentru baza de date SQLite. Ține setările per server (guild)."""
from pathlib import Path

import aiosqlite

DB_PATH = Path(__file__).parent / "bot.sqlite"


async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS guild_settings (
                guild_id           INTEGER PRIMARY KEY,
                welcome_channel_id INTEGER,
                welcome_message    TEXT,
                leave_channel_id   INTEGER,
                leave_message      TEXT
            )
            """
        )
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS verify_messages (
                message_id INTEGER PRIMARY KEY,
                guild_id   INTEGER NOT NULL,
                role_id    INTEGER NOT NULL
            )
            """
        )
        await db.commit()


# ---------- guild_settings ----------

async def get_settings(guild_id: int) -> dict:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM guild_settings WHERE guild_id = ?", (guild_id,)
        ) as cur:
            row = await cur.fetchone()
            return dict(row) if row else {}


async def set_setting(guild_id: int, column: str, value):
    # column e controlat de noi în cod (nu de user), deci e safe aici.
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            f"""
            INSERT INTO guild_settings (guild_id, {column}) VALUES (?, ?)
            ON CONFLICT(guild_id) DO UPDATE SET {column} = excluded.{column}
            """,
            (guild_id, value),
        )
        await db.commit()


# ---------- verify_messages ----------

async def add_verify_message(message_id: int, guild_id: int, role_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT OR REPLACE INTO verify_messages (message_id, guild_id, role_id) VALUES (?, ?, ?)",
            (message_id, guild_id, role_id),
        )
        await db.commit()


async def get_verify_role(message_id: int) -> int | None:
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT role_id FROM verify_messages WHERE message_id = ?", (message_id,)
        ) as cur:
            row = await cur.fetchone()
            return row[0] if row else None
