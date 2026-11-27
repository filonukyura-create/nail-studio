
import asyncio
import hashlib
import hmac
import json
import os
import sqlite3
from urllib.parse import parse_qsl

from aiogram import Bot, Dispatcher, F, types
from aiogram.filters import CommandStart
from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
    ReplyKeyboardRemove,
    WebAppInfo,
)
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

BOT_TOKEN = os.getenv("BOT_TOKEN", "")
MASTER_CHAT_ID = int(os.getenv("MASTER_CHAT_ID", "0"))
WEBAPP_URL = "https://" + "filonukyura-create.github.io/nail-studio/?v=1"

SERVICES = {
    1: {"name": "Маникюр с покрытием гель-лак", "price": 55, "duration": "1 ч 30 мин"},
    2: {"name": "Наращивание ногтей", "price": 80, "duration": "2 ч 30 мин"},
    3: {"name": "Педикюр с покрытием", "price": 65, "duration": "1 ч 30 мин"},
    4: {"name": "Комби-маникюр без покрытия", "price": 35, "duration": "1 ч"},
    5: {"name": "Снятие + укрепление + уход", "price": 45, "duration": "1 ч 15 мин"},
}

ALL_SLOTS = ["10:00", "12:30", "15:00", "17:30", "19:30"]

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()
app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def init_db():
    with sqlite3.connect("nails.db") as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS clients (
                user_id INTEGER PRIMARY KEY,
                name TEXT,
                phone TEXT,
                visits INTEGER DEFAULT 0
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS bookings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                service_name TEXT,
                price INTEGER,
                date_str TEXT,
                time_str TEXT,
                comment TEXT,
                status TEXT DEFAULT 'pending'
            )
        """)


def verify_telegram_data(init_data: str) -> dict:
    parsed = dict(parse_qsl(init_data))
    received_hash = parsed.pop("hash", None)
    if not received_hash:
        raise HTTPException(status_code=401, detail="No hash")

    data_check = "\n".join(f"{k}={v}" for k, v in sorted(parsed.items()))
    secret_key = hmac.new(b"WebAppData", BOT_TOKEN.encode(), hashlib.sha256).digest()
    calculated_hash = hmac.new(secret_key, data_check.encode(), hashlib.sha256).hexdigest()

    if calculated_hash != received_hash:
        raise HTTPException(status_code=403, detail="Invalid signature")
    return json.loads(parsed["user"])


def main_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💅 Записаться онлайн", web_app=WebAppInfo(url=WEBAPP_URL))]
    ])


@dp.message(CommandStart())
async def cmd_start(message: types.Message):
    with sqlite3.connect("nails.db") as conn:
        row = conn.execute("SELECT phone, visits FROM clients WHERE user_id = ?", (message.from_user.id,)).fetchone()

    if row and row[0]:
        await message.answer(
            f"Рада видеть вас снова, {message.from_user.first_name}! 💅\n"
            f"Ваших визитов: *{row[1]}* (каждый 5-й визит — скидка 20%).\n\n"
            f"Выберите удобное окошко в приложении 👇",
            parse_mode="Markdown",
            reply_markup=main_kb()
        )
    else:
        kb = ReplyKeyboardMarkup(
            keyboard=[[KeyboardButton(text="📱 Поделиться контактом для записи", request_contact=True)]],
            resize_keyboard=True,
            one_time_keyboard=True
        )
        await message.answer(
            "Добро пожаловать в студию маникюра *«Nail Art»*! 💅\n\n"
            "Отправьте ваш номер телефона, чтобы открыть календарь свободных окошек и получить карту постоянного клиента:",
            parse_mode="Markdown",
            reply_markup=kb
        )


@dp.message(F.contact)
async def handle_contact(message: types.Message):
    if message.contact.user_id != message.from_user.id:
        return
    with sqlite3.connect("nails.db") as conn:
        conn.execute(
            "INSERT OR REPLACE INTO clients (user_id, name, phone, visits) VALUES (?, ?, ?, COALESCE((SELECT visits FROM clients WHERE user_id = ?), 0))",
            (message.from_user.id, message.from_user.full_name, message.contact.phone_number, message.from_user.id)
        )
    await message.answer("✅ Номер сохранён! Теперь можно выбрать услугу и время.", reply_markup=ReplyKeyboardRemove())
    await message.answer("Нажмите кнопку ниже, чтобы открыть расписание 👇", reply_markup=main_kb())


@app.get("/api/slots")
async def get_slots(date: str):
    with sqlite3.connect("nails.db") as conn:
        rows = conn.execute(
            "SELECT time_str FROM bookings WHERE date_str = ? AND status != 'cancelled'",
            (date,)
        ).fetchall()
    busy = {r[0] for r in rows}
    free_slots = [s for s in ALL_SLOTS if s not in busy]
    return {"date": date, "free_slots": free_slots}


@app.post("/api/book")
async def create_booking(request: Request):
    data = await request.json()
    user = verify_telegram_data(data.get("initData", ""))
    user_id = user["id"]
    service_id = int(data.get("serviceId", 0))
    date_str = str(data.get("date", ""))
    time_str = str(data.get("time", ""))
    comment = str(data.get("comment", "")).strip()

    if service_id not in SERVICES or not date_str or time_str not in ALL_SLOTS:
        raise HTTPException(status_code=400, detail="Invalid booking data")

    srv = SERVICES[service_id]
    with sqlite3.connect("nails.db") as conn:
        exists = conn.execute(
            "SELECT id FROM bookings WHERE date_str = ? AND time_str = ? AND status != 'cancelled'",
            (date_str, time_str)
        ).fetchone()
        if exists:
            return {"ok": False, "error": "Это время только что заняли. Выберите другое окошко."}

        conn.execute(
            "INSERT OR IGNORE INTO clients (user_id, name, phone, visits) VALUES (?, ?, ?, 0)",
            (user_id, user.get("first_name", "Клиент"), "")
        )
        c_row = conn.execute("SELECT name, phone FROM clients WHERE user_id = ?", (user_id,)).fetchone()
        cur = conn.execute(
            "INSERT INTO bookings (user_id, service_name, price, date_str, time_str, comment) VALUES (?, ?, ?, ?, ?, ?)",
            (user_id, srv["name"], srv["price"], date_str, time_str, comment)
        )
        booking_id = cur.lastrowid

    c_name, c_phone = c_row if c_row else (user.get("first_name", "Клиент"), "не указан")
    target_master = MASTER_CHAT_ID if MASTER_CHAT_ID != 0 else user_id

    await bot.send_message(
        chat_id=user_id,
        text=(
            f"⏳ *Заявка №{booking_id} отправлена мастеру!*\n\n"
            f"• Услуга: *{srv['name']}*\n"
            f"• Дата и время: *{date_str} в {time_str}*\n"
            f"• Стоимость: *{srv['price']} BYN*\n\n"
            f"Мастер подтвердит запись в ближайшее время — вам придёт уведомление."
        ),
        parse_mode="Markdown"
    )

    master_kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Подтвердить запись", callback_data=f"ok_book:{booking_id}")],
        [InlineKeyboardButton(text="❌ Отменить / Окошко занято", callback_data=f"no_book:{booking_id}")]
    ])
    note_line = f"\n• Пожелания: {comment}" if comment else ""
    await bot.send_message(
        chat_id=target_master,
        text=(
            f"💅 *НОВАЯ ЗАПИСЬ №{booking_id}*\n\n"
            f"• Клиент: {c_name} ({c_phone})\n"
            f"• Услуга: *{srv['name']}* ({srv['price']} BYN)\n"
            f"• Когда: *{date_str} в {time_str}*{note_line}"
        ),
        parse_mode="Markdown",
        reply_markup=master_kb
    )
    return {"ok": True, "booking_id": booking_id}


@dp.callback_query(F.data.startswith("ok_book:"))
async def cb_ok_book(call: types.CallbackQuery):
    booking_id = int(call.data.split(":")[1])
    with sqlite3.connect("nails.db") as conn:
        row = conn.execute("SELECT user_id, service_name, price, date_str, time_str, status FROM bookings WHERE id = ?", (booking_id,)).fetchone()
        if not row or row[5] == "confirmed":
            return
        user_id, srv_name, price, date_str, time_str, _ = row
        conn.execute("UPDATE bookings SET status = 'confirmed' WHERE id = ?", (booking_id,))
        conn.execute("UPDATE clients SET visits = visits + 1 WHERE user_id = ?", (user_id,))
        v_row = conn.execute("SELECT visits FROM clients WHERE user_id = ?", (user_id,)).fetchone()

    visits = v_row[0] if v_row else 1
    await call.message.edit_text(call.message.text + "\n\n✅ *ЗАПИСЬ ПОДТВЕРЖДЕНА*")
    await bot.send_message(
        chat_id=user_id,
        text=(
            f"🎉 *Ваша запись подтверждена!*\n\n"
            f"• Услуга: *{srv_name}*\n"
            f"• Ждём вас: *{date_str} в {time_str}*\n"
            f"• Адрес студии: г. Барановичи, ул. Советская, 75 (каб. 12)\n"
            f"• Накоплено визитов: *{visits} из 5*"
        ),
        parse_mode="Markdown",
        reply_markup=main_kb()
    )


@dp.callback_query(F.data.startswith("no_book:"))
async def cb_no_book(call: types.CallbackQuery):
    booking_id = int(call.data.split(":")[1])
    with sqlite3.connect("nails.db") as conn:
        row = conn.execute("SELECT user_id, date_str, time_str FROM bookings WHERE id = ?", (booking_id,)).fetchone()
        conn.execute("UPDATE bookings SET status = 'cancelled' WHERE id = ?", (booking_id,))
    await call.message.edit_text(call.message.text + "\n\n❌ *ЗАПИСЬ ОТМЕНЕНА*")
    if row:
        await bot.send_message(
            chat_id=row[0],
            text=f"😔 К сожалению, окошко *{row[1]} в {row[2]}* недоступно. Выберите, пожалуйста, другое время в меню 👇",
            parse_mode="Markdown",
            reply_markup=main_kb()
        )


@app.on_event("startup")
async def on_startup():
    init_db()
await bot.delete_webhook(drop_pending_updates=True)
asyncio.create_task(dp.start_polling(bot))
if name == "main":
    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", 8000)))
