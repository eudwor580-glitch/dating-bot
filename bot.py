 asyncio
import aiosqlite
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import (
    Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton,
    LabeledPrice, PreCheckoutQuery
)
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from datetime import datetime, timedelta

# ================= НАСТРОЙКИ =================
TOKEN = 9179715915:AAGY60BNjTCMKNFD0ZOEYr4UT0b7EhQwxLM
ADMIN_ID =     8858183798         # твой telegram ID (узнать: @userinfobot)
PREMIUM_PRICE_STARS = 150         # цена премиума в звёздах
PREMIUM_DAYS = 30                 # срок действия

bot = Bot(TOKEN)
dp = Dispatcher(storage=MemoryStorage())

# ================= БАЗА ДАННЫХ =================
async def init_db():
    async with aiosqlite.connect("dating.db") as db:
        await db.execute("""CREATE TABLE IF NOT EXISTS users(
            tg_id INTEGER PRIMARY KEY,
            name TEXT, age INTEGER, gender TEXT, looking TEXT,
            city TEXT, bio TEXT, photo TEXT,
            premium_until TEXT DEFAULT NULL,
            premium_filter TEXT DEFAULT NULL,
            banned INTEGER DEFAULT 0,
            charge_id TEXT DEFAULT NULL
        )""")
        await db.execute("""CREATE TABLE IF NOT EXISTS likes(
            from_id INTEGER, to_id INTEGER,
            PRIMARY KEY(from_id, to_id)
        )""")
        await db.execute("""CREATE TABLE IF NOT EXISTS reports(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            from_id INTEGER, to_id INTEGER, reason TEXT
        )""")
        await db.commit()

async def get_user(tg_id):
    async with aiosqlite.connect("dating.db") as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute("SELECT * FROM users WHERE tg_id=?", (tg_id,))
        return await cur.fetchone()

def is_premium(user_row):
    """Проверка активен ли премиум."""
    if not user_row["premium_until"]:
        return False
    try:
        return datetime.fromisoformat(user_row["premium_until"]) > datetime.now()
    except Exception:
        return False

# ================= СОСТОЯНИЯ =================
class Reg(StatesGroup):
    name = State(); age = State(); gender = State()
    looking = State(); city = State(); bio = State(); photo = State()

# ================= КЛАВИАТУРЫ =================
def gender_kb():
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="👦 Парень", callback_data="g_male"),
        InlineKeyboardButton(text="👧 Девушка", callback_data="g_female")
    ]])

def looking_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="👧 Девушек", callback_data="l_female")],
        [InlineKeyboardButton(text="👦 Парней", callback_data="l_male")],
        [InlineKeyboardButton(text="🤝 Всех", callback_data="l_all")]
    ])

def main_menu_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔍 Искать", callback_data="find")],
        [InlineKeyboardButton(text="👤 Мой профиль", callback_data="me"),
         InlineKeyboardButton(text="⭐ Премиум", callback_data="premium_info")]
    ])

def profile_kb(target_id):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="❤️ Лайк", callback_data=f"like_{target_id}"),
         InlineKeyboardButton(text="👎 Пропустить", callback_data="skip")],
        [InlineKeyboardButton(text="🚩 Жалоба", callback_data=f"report_{target_id}")]
    ])

def premium_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"⭐ Купить за {PREMIUM_PRICE_STARS} Stars",
                              callback_data="pay_premium")],
        [InlineKeyboardButton(text="🎯 Настроить фильтр (премиум)",
                              callback_data="set_filter")]
    ])

def filter_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="👧 Только девушки", callback_data="pf_female")],
        [InlineKeyboardButton(text="👦 Только парни", callback_data="pf_male")],
        [InlineKeyboardButton(text="❌ Сбросить фильтр", callback_data="pf_none")]
    ])

# ================= СТАРТ / РЕГИСТРАЦИЯ =================
@dp.message(Command("start"))
async def start(m: Message, state: FSMContext):
    u = await get_user(m.from_user.id)
    if u:
        if u["banned"]:
            await m.answer("🚫 Ты заблокирован.")
            return
        await m.answer("С возвращением! 👋", reply_markup=main_menu_kb())
        return
    await m.answer("Привет! Давай создадим анкету.\n\nКак тебя зовут?")
    await state.set_state(Reg.name)

@dp.message(Reg.name)
async def r_name(m: Message, state: FSMContext):
    await state.update_data(name=m.text[:30])
    await m.answer("Сколько тебе лет? (только 18+)")
    await state.set_state(Reg.age)

@dp.message(Reg.age)
async def r_age(m: Message, state: FSMContext):
    if not m.text.isdigit() or not (18 <= int(m.text) <= 99):
        await m.answer("Введи число от 18 до 99.")
        return
    await state.update_data(age=int(m.text))
    await m.answer("Твой пол?", reply_markup=gender_kb())
    await state.set_state(Reg.gender)

@dp.callback_query(Reg.gender, F.data.startswith("g_"))
async def r_gender(c: CallbackQuery, state: FSMContext):
    await state.update_data(gender=c.data[2:])
    await c.message.edit_text("Кого ищешь?", reply_markup=looking_kb())
    await state.set_state(Reg.looking)

@dp.callback_query(Reg.looking, F.data.startswith("l_"))
async def r_looking(c: CallbackQuery, state: FSMContext):
    await state.update_data(looking=c.data[2:])
    await c.message.edit_text("Из какого ты города?")
    await state.set_state(Reg.city)

@dp.message(Reg.city)
async def r_city(m: Message, state: FSMContext):
    await state.update_data(city=m.text[:40])
    await m.answer("Пара слов о себе (до 200 символов):")
    await state.set_state(Reg.bio)

@dp.message(Reg.bio)
async def r_bio(m: Message, state: FSMContext):
    await state.update_data(bio=m.text[:200])
    await m.answer("Отправь своё фото (одним фото):")
    await state.set_state(Reg.photo)

@dp.message(Reg.photo, F.photo)
async def r_photo(m: Message, state: FSMContext):
    d = await state.get_data()
    photo = m.photo[-1].file_id
    async with aiosqlite.connect("dating.db") as db:
        await db.execute(
            "INSERT INTO users(tg_id,name,age,gender,looking,city,bio,photo) VALUES(?,?,?,?,?,?,?,?)",
            (m.from_user.id, d["name"], d["age"], d["gender"],
             d["looking"], d["city"], d["bio"], photo))
        await db.commit()
    await state.clear()
    await m.answer("✅ Анкета готова! Жми «Искать».", reply_markup=main_menu_kb())

# ================= ПОИСК =================
async def next_profile(user_id):
    me = await get_user(user_id)
    if not me:
        return None

    looking = me["looking"]
    if looking == "all":
        want = ("male", "female")
    else:
        want = (looking,)

    if is_premium(me) and me["premium_filter"]:
        want = (me["premium_filter"],)

    placeholders = ",".join("?" * len(want))
    q = f"""SELECT * FROM users
            WHERE tg_id != ?
              AND gender IN ({placeholders})
              AND banned = 0
              AND tg_id NOT IN (SELECT to_id FROM likes WHERE from_id=?)
            ORDER BY (premium_until IS NOT NULL) DESC, RANDOM()
            LIMIT 1"""
    async with aiosqlite.connect("dating.db") as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute(q, (user_id, *want, user_id))
        return await cur.fetchone()

@dp.message(Command("find"))
@dp.callback_query(F.data == "find")
async def find(event, ):
    msg = event.message if isinstance(event, CallbackQuery) else event
    if isinstance(event, CallbackQuery):
        await event.answer()

    row = await next_profile(msg.chat.id)
    if not row:
        await msg.answer("Анкеты закончились 😔 Загляни позже.")
        return

    gtxt = "👦" if row["gender"] == "male" else "👧"
    cap = f"{gtxt} <b>{row['name']}</b>, {row['age']}\n🏙 {row['city']}\n\n{row['bio']}"
    await msg.answer_photo(row["photo"], caption=cap, parse_mode="HTML",
                           reply_markup=profile_kb(row["tg_id"]))

# ================= ЛАЙК / СКИП / ЖАЛОБА =================
@dp.callback_query(F.data.startswith("like_"))
async def like(c: CallbackQuery):
    target = int(c.data.split("_")[1])
    async with aiosqlite.connect("dating.db") as db:
        await db.execute("INSERT OR IGNORE INTO likes(from_id,to_id) VALUES(?,?)",
                         (c.from_user.id, target))
        await db.commit()
        cur = await db.execute("SELECT 1 FROM likes WHERE from_id=? AND to_id=?",
                               (target, c.from_user.id))
        mutual = await cur.fetchone()

    await c.message.delete()
    if mutual:
        await c.message.answer(
            f"🎉 <b>Взаимная симпатия!</b>\nНапиши: <a href='tg://user?id={target}'>нажми сюда</a>",
            parse_mode="HTML")
        try:
            await bot.send_message(target,
                f"🎉 У тебя взаимная симпатия! <a href='tg://user?id={c.from_user.id}'>Написать</a>",
                parse_mode="HTML")
        except Exception:
            pass
    else:
        await c.message.answer("❤️ Лайк отправлен. /find — дальше.")

@dp.callback_query(F.data == "skip")
async def skip(c: CallbackQuery):
    await c.message.delete()
    await c.message.answer("Пропущено. /find — следующая анкета.")

@dp.callback_query(F.data.startswith("report_"))
async def report(c: CallbackQuery):
    target = int(c.data.split("_")[1])
    async with aiosqlite.connect("dating.db") as db:
        await db.execute("INSERT INTO reports(from_id,to_id,reason) VALUES(?,?,?)",
                         (c.from_user.id, target, "жалоба из чата"))
        await db.commit()
    await c.message.delete()
    await c.message.answer("🚩 Жалоба отправлена модератору.")
    try:
        await bot.send_message(ADMIN_ID,
            f"🚩 Жалоба от {c.from_user.id} на {target}.\n/ban {target} — забанить")
    except Exception:
        pass

# ================= ПРОФИЛЬ =================
@dp.message(Command("me"))
@dp.callback_query(F.data == "me")
async def me(event):
    msg = event.message if isinstance(event, CallbackQuery) else event
    if isinstance(event, CallbackQuery):
        await event.answer()
    u = await get_user(msg.chat.id)
    if not u:
        await msg.answer("Сначала /start")
        return
    gtxt = "👦" if u["gender"] == "male" else "👧"
    prem = "⭐ Премиум активен" if is_premium(u) else "Бесплатный аккаунт"
    filt = f"\n🎯 Фильтр: {u['premium_filter']}" if u["premium_filter"] else ""
    await msg.answer_photo(u["photo"],
        caption=f"{gtxt} <b>{u['name']}</b>, {u['age']}\n🏙 {u['city']}\n{u['bio']}\n\n{prem}{filt}",
        parse_mode="HTML")

# ================= ПРЕМИУМ =================
@dp.callback_query(F.data == "premium_info")
async def premium_info(c: CallbackQuery):
    u = await get_user(c.from_user.id)
    if is_premium(u):
        await c.message.answer(
            f"⭐ <b>Премиум активен</b> до {u['premium_until'][:10]}\n\n"
            "Что даёт:\n• 🎯 Фильтр «только девушки / только парни»\n• 🚀 Приоритет в выдаче\n",
            parse_mode="HTML", reply_markup=filter_kb())
    else:
        await c.message.answer(
            f"⭐ <b>Премиум</b> — {PREMIUM_PRICE_STARS} Stars на {PREMIUM_DAYS} дней\n\n"
            "• 🎯 Искать ТОЛЬКО девушек или ТОЛЬКО парней\n"
            "• 🚀 Твоя анкета показывается чаще\n",
            parse_mode="HTML", reply_markup=premium_kb())

@dp.callback_query(F.data == "set_filter")
async def set_filter(c: CallbackQuery):
    u = await get_user(c.from_user.id)
    if not is_premium(u):
        await c.answer("Фильтр доступен только с премиумом!", show_alert=True)
        return
    await c.message.answer("Выбери, кого хочешь видеть в поиске:", reply_markup=filter_kb())

@dp.callback_query(F.data.startswith("pf_"))
async def apply_filter(c: CallbackQuery):
    value = c.data[3:]
    if value == "none":
        value = None
    async with aiosqlite.connect("dating.db") as db:
        await db.execute("UPDATE users SET premium_filter=? WHERE tg_id=?", (value, c.from_user.id))
        await db.commit()
    label = {"female": "👧 только девушки", "male": "👦 только парни", None: "❌ сброшен"}[value]
    await c.message.edit_text(f"🎯 Фильтр поиска: {label}")

# ================= ОПЛАТА STARS =================
@dp.callback_query(F.data == "pay_premium")
async def pay(c: CallbackQuery):
    await bot.send_invoice(
        chat_id=c.from_user.id,
        title="Премиум доступ",
        description=f"Фильтр по полу + приоритет в поиске на {PREMIUM_DAYS} дней",
        payload="premium_30d",
        provider_token="",
        currency="XTR",
        prices=[LabeledPrice(label="Премиум", amount=PREMIUM_PRICE_STARS)],
        start_parameter="premium"
    )
    await c.answer()

@dp.pre_checkout_query()
async def pre_checkout(query: PreCheckoutQuery):
    await query.answer(ok=True)

@dp.message(F.successful_payment)
async def on_success(m: Message):
    until = (datetime.now() + timedelta(days=PREMIUM_DAYS)).isoformat()
    charge = m.successful_payment.telegram_payment_charge_id
    async with aiosqlite.connect("dating.db") as db:
        await db.execute("UPDATE users SET premium_until=?, charge_id=? WHERE tg_id=?",
                         (until, charge, m.from_user.id))
        await db.commit()
    await m.answer(f"✅ <b>Премиум активирован!</b> до {until[:10]}\nКнопка «⭐ Премиум» → «Настроить фильтр».",
        parse_mode="HTML")

# ================= АДМИНКА =================
@dp.message(Command("ban"))
async def ban(m: Message):
    if m.from_user.id != ADMIN_ID: return
    parts = m.text.split()
    if len(parts) > 1 and parts[1].isdigit():
        async with aiosqlite.connect("dating.db") as db:
            await db.execute("UPDATE users SET banned=1 WHERE tg_id=?", (int(parts[1]),))
            await db.commit()
        await m.answer(f"🚫 Пользователь {parts[1]} забанен.")

@dp.message(Command("stats"))
async def stats(m: Message):
    if m.from_user.id != ADMIN_ID: return
    async with aiosqlite.connect("dating.db") as db:
        cur = await db.execute("SELECT COUNT(*) FROM users")
        total = (await cur.fetchone())[0]
        cur = await db.execute("SELECT COUNT(*) FROM users WHERE premium_until IS NOT NULL")
        prem = (await cur.fetchone())[0]
    await m.answer(f"📊 Пользователей: {total}\n⭐ Премиум: {prem}")

# ================= MAIN =================
async def main():
    await init_db()
    print("Бот запущен ✅")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
