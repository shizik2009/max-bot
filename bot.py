import asyncio
import aiosqlite
import logging
from flask import Flask, request, jsonify
import requests
import os

BOT_TOKEN = "f9LHodD0cOIv4Bc-sKEFOJC3TJG7U-r1pyC5-HAOugar7eO3_drI3JqRxqF-C2BKZ-luscJaE_m28PWl1t2i"
ADMIN_ID = 5441886169
DB_NAME = "users.db"
API_URL = "https://api.max.ru/v1"

app = Flask(__name__)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class UserState:
    def __init__(self):
        self.states = {}
        self.data = {}
    
    def get(self, user_id):
        return self.states.get(str(user_id))
    
    def set(self, user_id, state):
        self.states[str(user_id)] = state
    
    def clear(self, user_id):
        uid = str(user_id)
        if uid in self.states:
            del self.states[uid]
        if uid in self.data:
            del self.data[uid]
    
    def save_data(self, user_id, key, value):
        uid = str(user_id)
        if uid not in self.data:
            self.data[uid] = {}
        self.data[uid][key] = value
    
    def get_data(self, user_id):
        uid = str(user_id)
        return self.data.get(uid, {})

user_manager = UserState()


def send_message(chat_id, text, reply_markup=None):
    """Отправка сообщения через API MAX"""
    url = f"{API_URL}/messages.send"
    data = {
        "chat_id": chat_id,
        "text": text
    }
    if reply_markup:
        data["inline_keyboard_markup"] = reply_markup
    
    headers = {"Authorization": f"Bearer {BOT_TOKEN}"}
    
    try:
        response = requests.post(url, json=data, headers=headers, timeout=10)
        if response.status_code == 200:
            return response.json()
        else:
            logger.error(f"Error sending message: {response.text}")
    except Exception as e:
        logger.error(f"Exception sending message: {e}")
    
    return None


def main_menu():
    """Главное меню"""
    return [
        [{"text": "📋 Регистрация", "callback_data": "register"}],
        [{"text": "👤 Мой профиль", "callback_data": "profile"}],
        [{"text": "✏️ Изменить данные", "callback_data": "edit"}],
        [{"text": "ℹ️ Помощь", "callback_data": "help"}]
    ]


def back_button():
    """Кнопка назад"""
    return [
        [{"text": "⬅️ Назад", "callback_data": "back"}]
    ]


def edit_menu():
    """Меню редактирования"""
    return [
        [{"text": "Имя", "callback_data": "edit_first"}],
        [{"text": "Фамилия", "callback_data": "edit_last"}],
        [{"text": "Возраст", "callback_data": "edit_age"}],
        [{"text": "Город", "callback_data": "edit_city"}],
        [{"text": "⬅️ Назад", "callback_data": "back"}]
    ]


async def init_db():
    """Инициализация базы данных"""
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            telegram_id INTEGER UNIQUE,
            first_name TEXT,
            last_name TEXT,
            age INTEGER,
            city TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """)
        await db.commit()
    logger.info("Database initialized")


async def add_user(telegram_id, first_name, last_name, age, city):
    async with aiosqlite.connect(DB_NAME) as db:
        await db.execute("""
        INSERT OR REPLACE INTO users (telegram_id, first_name, last_name, age, city)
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


@app.route('/webhook', methods=['POST'])
def webhook():
    update = request.json
    
    if not update:
        return jsonify({"ok": True})
    
    # Запускаем асинхронную обработку в фоне
    asyncio.create_task(process_update(update))
    
    return jsonify({"ok": True})


async def process_update(update):
    try:
        if "message" in update:
            msg = update["message"]
            chat_id = msg["chat"]["id"]
            text = msg.get("body", {}).get("text", "")
            
            logger.info(f"Message from {chat_id}: {text}")
            
            if text == "/start":
                send_message(chat_id, "Добро пожаловать!\n\nВыберите действие:", main_menu())
            
            elif user_manager.get(chat_id):
                state = user_manager.get(chat_id)
                data = user_manager.get_data(chat_id)
                
                if state == "waiting_first_name":
                    user_manager.save_data(chat_id, "first_name", text)
                    user_manager.set(chat_id, "waiting_last_name")
                    send_message(chat_id, "Введите вашу фамилию", back_button())
                
                elif state == "waiting_last_name":
                    user_manager.save_data(chat_id, "last_name", text)
                    user_manager.set(chat_id, "waiting_age")
                    send_message(chat_id, "Введите возраст", back_button())
                
                elif state == "waiting_age":
                    if not text.isdigit():
                        send_message(chat_id, "Возраст должен быть числом", back_button())
                        return
                    user_manager.save_data(chat_id, "age", int(text))
                    user_manager.set(chat_id, "waiting_city")
                    send_message(chat_id, "Введите город", back_button())
                
                elif state == "waiting_city":
                    data = user_manager.get_data(chat_id)
                    await add_user(
                        chat_id,
                        data.get("first_name", ""),
                        data.get("last_name", ""),
                        data.get("age", 0),
                        text
                    )
                    user_manager.clear(chat_id)
                    send_message(chat_id, "Регистрация завершена!", main_menu())
                
                elif state == "waiting_edit_value":
                    field = data.get("edit_field")
                    await update_field(chat_id, field, text)
                    user_manager.clear(chat_id)
                    send_message(chat_id, "Данные обновлены", main_menu())
        
        elif "callback_query" in update:
            cb = update["callback_query"]
            chat_id = cb["message"]["chat"]["id"]
            data = cb.get("payload", {}).get("data", "")
            
            logger.info(f"Callback from {chat_id}: {data}")
            
            if data == "back":
                user_manager.clear(chat_id)
                send_message(chat_id, "Главное меню", main_menu())
            
            elif data == "help":
                text = "Команды бота:\n\n/start — главное меню\n/register — регистрация\n/profile — профиль\n/edit — изменить данные"
                send_message(chat_id, text, back_button())
            
            elif data == "register":
                user_manager.set(chat_id, "waiting_first_name")
                send_message(chat_id, "Введите ваше имя", back_button())
            
            elif data == "profile":
                user = await get_user(chat_id)
                
                menu = [
                    [{"text": "✏️ Изменить", "callback_data": "edit"}],
                    [{"text": "⬅️ Назад", "callback_data": "back"}]
                ]
                
                if not user:
                    send_message(chat_id, "Вы не зарегистрированы", menu)
                    return
                
                first, last, age, city = user
                text = (
                    "Ваш профиль\n\n"
                    f"Имя: {first}\n"
                    f"Фамилия: {last}\n"
                    f"Возраст: {age}\n"
                    f"Город: {city}"
                )
                send_message(chat_id, text, menu)
            
            elif data == "edit":
                send_message(chat_id, "Что изменить?", edit_menu())
            
            elif data.startswith("edit_"):
                field_map = {
                    "edit_first": "first_name",
                    "edit_last": "last_name",
                    "edit_age": "age",
                    "edit_city": "city"
                }
                if data in field_map:
                    user_manager.save_data(chat_id, "edit_field", field_map[data])
                    user_manager.set(chat_id, "waiting_edit_value")
                    send_message(chat_id, "Введите новое значение", back_button())
    
    except Exception as e:
        logger.error(f"Error processing update: {e}")


@app.route('/set_webhook', methods=['GET'])
def set_webhook():
    """Устанавливаем вебхук"""
    webhook_url = request.host_url.rstrip('/') + '/webhook'
    response = requests.post(
        f"{API_URL}/bots.setWebhook",
        json={"url": webhook_url},
        headers={"Authorization": f"Bearer {BOT_TOKEN}"}
    )
    return jsonify(response.json())


async def main():
    await init_db()
    logger.info("🚀 Bot webhook server started")


if __name__ == "__main__":
    asyncio.run(main())
    app.run(host='0.0.0.0', port=8080)