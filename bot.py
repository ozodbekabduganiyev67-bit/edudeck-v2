import os
import io
import asyncio
import logging
from aiohttp import web
from dotenv import load_dotenv
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import (
    ReplyKeyboardMarkup,
    KeyboardButton,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    FSInputFile,
)

from generate_slides import generate_presentation_data, generate_quiz_questions
from pptx_builder import build_pptx

load_dotenv()
logging.basicConfig(level=logging.INFO)

BOT_TOKEN = os.getenv("BOT_TOKEN")
if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN topilmadi! .env yoki Render Environment bo'limini tekshiring.")

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher(storage=MemoryStorage())


class SlideState(StatesGroup):
    waiting_topic = State()
    waiting_author = State()
    waiting_count = State()
    waiting_theme = State()


class QuizState(StatesGroup):
    waiting_text = State()
    waiting_count = State()


def main_menu_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📊 Taqdimot yaratish (PPTX)")],
            [KeyboardButton(text="📝 Test (Quiz) tuzish")],
            [KeyboardButton(text="ℹ️ Yordam")],
        ],
        resize_keyboard=True,
    )


def count_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="6 slayd", callback_data="scount_6"),
                InlineKeyboardButton(text="8 slayd", callback_data="scount_8"),
                InlineKeyboardButton(text="10 slayd", callback_data="scount_10"),
            ],
            [
                InlineKeyboardButton(text="12 slayd", callback_data="scount_12"),
                InlineKeyboardButton(text="15 slayd", callback_data="scount_15"),
            ],
        ]
    )


def theme_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🌌 To'q ko'k (Navy)", callback_data="theme_navy")],
            [InlineKeyboardButton(text="🌲 Zumrad yashil (Emerald)", callback_data="theme_emerald")],
            [InlineKeyboardButton(text="☀️ Oq klassik (Light)", callback_data="theme_light")],
        ]
    )


def quiz_count_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="10 ta savol", callback_data="qcount_10"),
                InlineKeyboardButton(text="15 ta savol", callback_data="qcount_15"),
            ],
            [
                InlineKeyboardButton(text="20 ta savol", callback_data="qcount_20"),
                InlineKeyboardButton(text="30 ta savol", callback_data="qcount_30"),
            ],
        ]
    )


@dp.message(CommandStart())
async def cmd_start(message: types.Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "👋 Assalomu alaykum! **EduDeckAI** botiga xush kelibsiz.\n\n"
        "Men sizga bir necha soniyada:\n"
        "• 📊 Professional **PowerPoint (.pptx)** taqdimot tayyorlab beraman;\n"
        "• 📝 Matn yoki **PDF** fayldan avtomatik **Test (Quiz)** tuzib beraman.\n\n"
        "Kerakli bo'limni tanlang:",
        reply_markup=main_menu_kb(),
        parse_mode="Markdown",
    )


@dp.message(F.text == "ℹ️ Yordam")
async def cmd_help(message: types.Message):
    await message.answer(
        "📌 **Qo'llanma:**\n"
        "1. **Taqdimot yaratish** — mavzu va muallif ismini kiriting, slaydlar soni va dizaynni tanlang.\n"
        "2. **Test tuzish** — istalgan ma'ruza matni, TXT yoki **PDF** faylni yuboring, bot interaktiv viktorina (Quiz) yaratadi.",
        parse_mode="Markdown",
    )


# --- TAQDIMOT YARATISH ---
@dp.message(F.text == "📊 Taqdimot yaratish (PPTX)")
async def start_slides(message: types.Message, state: FSMContext):
    await state.clear()
    await state.set_state(SlideState.waiting_topic)
    await message.answer("✍️ Taqdimot mavzusini yozing:")


@dp.message(SlideState.waiting_topic)
async def process_topic(message: types.Message, state: FSMContext):
    if not message.text or len(message.text.strip()) < 3:
        await message.answer("⚠️ Iltimos, taqdimot mavzusini matn ko'rinishida yozing.")
        return
    await state.update_data(topic=message.text.strip())
    await state.set_state(SlideState.waiting_author)
    await message.answer("👤 Muallif ism-familiyasini yozing (yoki o'tkazib yuborish uchun `-` yuboring):")


@dp.message(SlideState.waiting_author)
async def process_author(message: types.Message, state: FSMContext):
    author = ""
    if message.text and message.text.strip() != "-":
        author = message.text.strip()
    await state.update_data(author=author)
    await state.set_state(SlideState.waiting_count)
    await message.answer("📑 Nechta slayd kerak?", reply_markup=count_kb())


@dp.callback_query(SlideState.waiting_count, F.data.startswith("scount_"))
async def process_slide_count(callback: types.CallbackQuery, state: FSMContext):
    count = int(callback.data.split("_")[1])
    await state.update_data(slide_count=count)
    await state.set_state(SlideState.waiting_theme)
    await callback.message.edit_text("🎨 Taqdimot dizaynini (rangini) tanlang:", reply_markup=theme_kb())
    await callback.answer()


@dp.callback_query(SlideState.waiting_theme, F.data.startswith("theme_"))
async def process_slide_theme(callback: types.CallbackQuery, state: FSMContext):
    theme = callback.data.split("_")[1]
    data = await state.get_data()
    await state.clear()
    await callback.answer()

    status_msg = await callback.message.edit_text("⏳ AI taqdimot matnini va slaydlarni tayyorlamoqda, biroz kuting...")
    file_path = None
    try:
        slides_json = await asyncio.to_thread(
            generate_presentation_data,
            data["topic"],
            data["slide_count"],
            data.get("author", ""),
        )
        file_path = await asyncio.to_thread(build_pptx, slides_json, theme)
        doc = FSInputFile(file_path)
        await callback.message.answer_document(
            doc,
            caption=f"✅ **Taqdimot tayyor!**\n📌 Mavzu: {data['topic']}",
            parse_mode="Markdown",
        )
        await status_msg.delete()
    except Exception as e:
        await status_msg.edit_text(f"❌ Xatolik yuz berdi: {e}")
    finally:
        if file_path and os.path.exists(file_path):
            try:
                os.remove(file_path)
            except Exception:
                pass


# --- TEST (QUIZ) TUZISH ---
@dp.message(F.text == "📝 Test (Quiz) tuzish")
async def start_quiz(message: types.Message, state: FSMContext):
    await state.clear()
    await state.set_state(QuizState.waiting_text)
    await message.answer(
        "📄 Test tuzish uchun matn yuboring yoki **PDF / TXT** fayl tashlang:"
    )


@dp.message(QuizState.waiting_text)
async def process_quiz(message: types.Message, state: FSMContext):
    text = ""
    if message.document:
        doc = message.document
        file_name = (doc.file_name or "").lower()
        if not (file_name.endswith(".pdf") or file_name.endswith(".txt")):
            await message.answer("⚠️ Iltimos, faqat **PDF** yoki **TXT** fayl, yoxud oddiy matn yuboring.")
            return
        wait_msg = await message.answer("⏳ Fayl o'qilmoqda...")
        try:
            file_info = await bot.get_file(doc.file_id)
            bio = io.BytesIO()
            await bot.download_file(file_info.file_path, bio)
            bio.seek(0)
            if file_name.endswith(".pdf"):
                from pypdf import PdfReader
                reader = PdfReader(bio)
                pages_text = [p.extract_text() or "" for p in reader.pages[:40]]
                text = "\n".join(pages_text).strip()
            else:
                text = bio.read().decode("utf-8", errors="ignore").strip()
            await wait_msg.delete()
        except Exception as e:
            await wait_msg.edit_text(f"❌ Faylni o'qishda xatolik: {e}")
            return
    elif message.text:
        text = message.text.strip()
    elif message.caption:
        text = message.caption.strip()
    else:
        await message.answer("⚠️ Iltimos, matn yoki **PDF** fayl yuboring.")
        return

    if len(text) < 60:
        await message.answer("⚠️ Matn juda qisqa! Kamida 3–4 gapdan iborat matn yoki matnli PDF yuboring.")
        return

    await state.update_data(source_text=text)
    await state.set_state(QuizState.waiting_count)
    await message.answer(
        f"✅ Matn qabul qilindi ({len(text)} belgi).\n\nNechta test savoli tuzay?",
        reply_markup=quiz_count_kb(),
    )


@dp.callback_query(QuizState.waiting_count, F.data.startswith("qcount_"))
async def process_quiz_count(callback: types.CallbackQuery, state: FSMContext):
    count = int(callback.data.split("_")[1])
    data = await state.get_data()
    await state.clear()
    await callback.answer()

    status_msg = await callback.message.edit_text(f"⏳ AI {count} ta test savoli tuzmoqda, kuting...")
    try:
        questions = await asyncio.to_thread(generate_quiz_questions, data["source_text"], count)
        if not questions:
            await status_msg.edit_text("❌ Test savollarini tuzib bo'lmadi, matnni tekshirib qayta urinib ko'ring.")
            return

        await status_msg.edit_text(f"✅ {len(questions)} ta test tayyor! Yuborilmoqda...")
        for idx, q in enumerate(questions, start=1):
            options = [str(opt)[:100] for opt in q.get("options", [])[:4]]
            if len(options) < 2:
                continue
            correct_id = int(q.get("correct_index", 0))
            if correct_id < 0 or correct_id >= len(options):
                correct_id = 0
            q_text = f"{idx}. {q.get('question', '')}"[:300]

            await callback.message.answer_poll(
                question=q_text,
                options=options,
                type="quiz",
                correct_option_id=correct_id,
                is_anonymous=False,
            )
            await asyncio.sleep(0.4)

        await callback.message.answer("🎉 Barcha test savollari yuborildi!", reply_markup=main_menu_kb())
    except Exception as e:
        await status_msg.edit_text(f"❌ Xatolik yuz berdi: {e}")


# --- RENDER UCHUN WEB SERVER ---
async def handle_health(request):
    return web.Response(text="EduDeckAI Bot is running!")


async def start_web_server():
    app = web.Application()
    app.router.add_get("/", handle_health)
    app.router.add_head("/", handle_health)
    runner = web.AppRunner(app)
    await runner.setup()
    port = int(os.environ.get("PORT", 10000))
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()


async def main():
    await start_web_server()
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())