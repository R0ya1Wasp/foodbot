import sqlite3
import aiosqlite
from dataclasses import dataclass
from typing import Optional

DB_PATH = "users.db"

@dataclass
class UserSettings:
    user_id: int
    city: str = "moskva"
    radius_km: int = 100
    last_check: Optional[str] = None

async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                city TEXT DEFAULT 'moskva',
                radius_km INTEGER DEFAULT 100,
                last_check TEXT
            )
        """)
        await db.commit()

async def get_user(user_id: int) -> UserSettings:
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT city, radius_km, last_check FROM users WHERE user_id = ?", (user_id,)) as cursor:
            row = await cursor.fetchone()
            if row:
                return UserSettings(user_id, row[0], row[1], row[2])
            await db.execute("INSERT INTO users (user_id) VALUES (?)", (user_id,))
            await db.commit()
            return UserSettings(user_id)

async def update_city(user_id: int, city: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE users SET city = ? WHERE user_id = ?", (city, user_id))
        await db.commit()

async def update_radius(user_id: int, radius: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE users SET radius_km = ? WHERE user_id = ?", (radius, user_id))
        await db.commit()
