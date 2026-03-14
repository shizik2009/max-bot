import aiosqlite

DB_NAME = "users.db"


async def init_db():
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            telegram_id INTEGER,
            first_name TEXT,
            last_name TEXT,
            age INTEGER,
            city TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """)
        await db.commit()


async def add_user(telegram_id, first_name, last_name, age, city):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("""
        INSERT INTO users (telegram_id, first_name, last_name, age, city)
        VALUES (?, ?, ?, ?, ?)
        """, (telegram_id, first_name, last_name, age, city))
        await db.commit()


async def get_user(telegram_id):
    async with aiosqlite.connect(DB_NAME) as db:
        cursor = await db.execute("""
        SELECT first_name, last_name, age, city
        FROM users
        WHERE telegram_id = ?
        """, (telegram_id,))
        return await cursor.fetchone()


async def update_field(telegram_id, field, value):
    async with aiosqlite.connect(DB_NAME) as db:
        query = f"UPDATE users SET {field} = ? WHERE telegram_id = ?"
        await db.execute(query, (value, telegram_id))
        await db.commit()


async def count_users():
    async with aiosqlite.connect(DB_NAME) as db:
        cursor = await db.execute("SELECT COUNT(*) FROM users")
        result = await cursor.fetchone()
        return result[0]