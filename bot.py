import os
import io
import uuid
import asyncio
import logging
from generate_slides import generate_academic_work
from docx_builder import build_academic_docx
from aiohttp import web
from dotenv import load_dotenv
from fpdf import FPDF
from PIL import Image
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
    raise ValueError("BOT_TOKEN topilmadi!")

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher(storage=MemoryStorage())

USER_QUIZ_SESSIONS: dict[int, dict] = {}
POLL_ANSWERS: dict[str, dict] = {}


class SlideState(StatesGroup):
    waiting_lang = State()
    waiting_topic = State()
    waiting_university = State()
    waiting_faculty = State()
    waiting_author = State()
    waiting_teacher = State()
    waiting_count = State()
    waiting_theme = State()


class QuizState(StatesGroup):
    waiting_lang = State()
    waiting_text = State()
    waiting_count = State()


class ImgPdfState(StatesGroup):
    collecting_images = State()


def main_menu_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📊 Taqdimot yaratish (PPTX)")],
            [KeyboardButton(text="📝 Test (Quiz) tuzish"), KeyboardButton(text="🖼️ Rasmni PDF qilish")],
            [KeyboardButton(text="ℹ️ Yordam")],
[KeyboardButton(text="📄 Referat / Mustaqil ish")],
        ],
        resize_keyboard=True,
    )


def skip_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="⏭️ O'tkazib yuborish")],
            [KeyboardButton(text="❌ Bekor qilish")],
        ],
        resize_keyboard=True,
    )


def img_pdf_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="✅ PDF yaratish")],
            [KeyboardButton(text="❌ Bekor qilish")],
        ],
        resize_keyboard=True,
    )


def lang_kb(prefix: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="🇺🇿 O'zbek tili", callback_data=f"{prefix}_O'zbek"),
                InlineKeyboardButton(text="🇷🇺 Rus tili", callback_data=f"{prefix}_Rus"),
                InlineKeyboardButton(text="🇬🇧 Ingliz tili", callback_data=f"{prefix}_Ingliz"),
            ]
        ]
    )


def count_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="8 slayd", callback_data="scount_8"),
                InlineKeyboardButton(text="10 slayd", callback_data="scount_10"),
                InlineKeyboardButton(text="12 slayd", callback_data="scount_12"),
            ],
            [
                InlineKeyboardButton(text="15 slayd", callback_data="scount_15"),
                InlineKeyboardButton(text="18 slayd", callback_data="scount_18"),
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
                InlineKeyboardButton(text="15 ta savol", callback_data="qcount_15"),
                InlineKeyboardButton(text="20 ta savol", callback_data="qcount_20"),
                InlineKeyboardButton(text="25 ta savol", callback_data="qcount_25"),
            ],
            [
                InlineKeyboardButton(text="30 ta savol", callback_data="qcount_30"),
                InlineKeyboardButton(text="35 ta savol", callback_data="qcount_35"),
                InlineKeyboardButton(text="40 ta savol", callback_data="qcount_40"),
            ],
        ]
    )


def quiz_finish_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="📊 Natijalarni ko'rish", callback_data="quiz_results")],
            [InlineKeyboardButton(text="🔄 Qayta boshlash (Yangi test)", callback_data="quiz_restart")],
        ]
    )


@dp.message(CommandStart())
async def cmd_start(message: types.Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "👋 Assalomu alaykum! **EduDeckAI** mukammal o'quv yordamchisiga xush kelibsiz.\n\n"
        "Imkoniyatlarimiz:\n"
        "• 📊 **Mukammal Taqdimot (PPTX)** — Titul varaq, chuqur ma'lumotlar va mavzuga mos rasmlar bilan;\n"
        "• 📝 **Aqlli Test (Quiz)** — Matn yoki PDF'dan **15 tadan 40 tagacha** test, natijalar tahlili va qayta boshlash;\n"
        "• 🖼️ **Rasmni PDF qilish** — bir nechta rasmlarni bitta sifatli PDF hujjatga birlashtirish.\n\n"
        "Kerakli bo'limni tanlang:",
        reply_markup=main_menu_kb(),
        parse_mode="Markdown",
    )


@dp.message(F.text == "❌ Bekor qilish")
async def global_cancel(message: types.Message, state: FSMContext):
    data = await state.get_data()
    for p in data.get("images", []):
        if os.path.exists(p):
            try:
                os.remove(p)
            except Exception:
                pass
    await state.clear()
    await message.answer("❌ Jarayon bekor qilindi.", reply_markup=main_menu_kb())


@dp.message(F.text == "ℹ️ Yordam")
async def cmd_help(message: types.Message):
    await message.answer(
        "📌 **Qo'llanma:**\n\n"
        "1. **📊 Taqdimot yaratish:** Tilni tanlang, mavzu va titul ma'lumotlarini kiriting (keraksizini **⏭️ O'tkazib yuborish** tugmasi bilan o'tkazing).\n"
        "2. **📝 Test (Quiz) tuzish:** Tilni tanlang, matn yoki PDF yuboring (15–40 ta savol).\n"
        "3. **🖼️ Rasmni PDF qilish:** Bir nechta rasm yuboring va **✅ PDF yaratish** tugmasini bosing.",
        parse_mode="Markdown",
    )


# ==================== 1. RASMNI PDF QILISH ====================
@dp.message(F.text == "🖼️ Rasmni PDF qilish")
async def start_img_pdf(message: types.Message, state: FSMContext):
    await state.clear()
    await state.set_state(ImgPdfState.collecting_images)
    await state.update_data(images=[])
    await message.answer(
        "🖼️ PDF ga aylantirmoqchi bo'lgan rasmlaringizni yuboring (1 tadan 30 tagacha).\n"
        "Barcha rasmlarni yuborib bo'lgach, pastdagi **✅ PDF yaratish** tugmasini bosing:",
        reply_markup=img_pdf_kb(),
        parse_mode="Markdown",
    )


@dp.message(ImgPdfState.collecting_images, F.photo)
async def collect_photo(message: types.Message, state: FSMContext):
    os.makedirs("generated", exist_ok=True)
    photo = message.photo[-1]
    file_info = await bot.get_file(photo.file_id)
    bio = io.BytesIO()
    await bot.download_file(file_info.file_path, bio)
    bio.seek(0)

    img = Image.open(bio).convert("RGB")
    img_path = os.path.join("generated", f"scan_{uuid.uuid4().hex[:8]}.jpg")
    img.save(img_path, "JPEG", quality=92)

    data = await state.get_data()
    images = data.get("images", [])
    images.append(img_path)
    await state.update_data(images=images)
    await message.answer(f"✅ {len(images)}-rasm qo'shildi. Yana rasm yuboring yoki **✅ PDF yaratish** ni bosing.", parse_mode="Markdown")


@dp.message(ImgPdfState.collecting_images, F.text == "✅ PDF yaratish")
async def build_images_pdf(message: types.Message, state: FSMContext):
    data = await state.get_data()
    images = data.get("images", [])
    if not images:
        await message.answer("⚠️ Hali birorta ham rasm yubormadingiz! Avval rasm yuboring.")
        return

    wait_msg = await message.answer("⏳ Rasmlar bitta PDF faylga birlashtirilmoqda...")
    pdf_path = os.path.join("generated", f"EduDeck_Images_{uuid.uuid4().hex[:8]}.pdf")
    try:
        pdf = FPDF(unit="mm", format="A4")
        for img_p in images:
            if not os.path.exists(img_p):
                continue
            with Image.open(img_p) as im:
                w_px, h_px = im.size
            pdf.add_page()
            page_w, page_h = 190.0, 277.0
            ratio = min(page_w / w_px, page_h / h_px)
            new_w, new_h = w_px * ratio, h_px * ratio
            x = (210.0 - new_w) / 2
            y = (297.0 - new_h) / 2
            pdf.image(img_p, x=x, y=y, w=new_w, h=new_h)

        pdf.output(pdf_path)
        await message.answer_document(
            FSInputFile(pdf_path),
            caption=f"✅ **PDF tayyor!** ({len(images)} ta sahifa)",
            reply_markup=main_menu_kb(),
            parse_mode="Markdown",
        )
        await wait_msg.delete()
    except Exception as e:
        await wait_msg.edit_text(f"❌ Xatolik yuz berdi: {e}")
    finally:
        for p in images + [pdf_path]:
            if os.path.exists(p):
                try:
                    os.remove(p)
                except Exception:
                    pass
        await state.clear()


# ==================== 2. TAQDIMOT YARATISH ====================
@dp.message(F.text == "📊 Taqdimot yaratish (PPTX)")
async def start_slides(message: types.Message, state: FSMContext):
    await state.clear()
    await state.set_state(SlideState.waiting_lang)
    await message.answer("🌐 Taqdimot **tilini** tanlang:", reply_markup=lang_kb("slang"), parse_mode="Markdown")


@dp.callback_query(SlideState.waiting_lang, F.data.startswith("slang_"))
async def process_slide_lang(callback: types.CallbackQuery, state: FSMContext):
    lang = callback.data.split("_", 1)[1]
    await state.update_data(lang=lang)
    await state.set_state(SlideState.waiting_topic)
    await callback.answer()
    await callback.message.answer(f"✅ Tanlangan til: **{lang}**\n\n✍️ Endi taqdimot **mavzusini** yozing:", parse_mode="Markdown")


@dp.message(SlideState.waiting_topic)
async def process_topic(message: types.Message, state: FSMContext):
    if not message.text or len(message.text.strip()) < 3:
        await message.answer("⚠️ Iltimos, taqdimot mavzusini yozing.")
        return
    await state.update_data(topic=message.text.strip())
    await state.set_state(SlideState.waiting_university)
    await message.answer(
        "🏛️ Titul varaq uchun **Universitet (OTM) nomini** yozing\n*(yoki **⏭️ O'tkazib yuborish** tugmasini bosing)*:",
        reply_markup=skip_kb(),
        parse_mode="Markdown",
    )


@dp.message(SlideState.waiting_university)
async def process_uni(message: types.Message, state: FSMContext):
    uni = "" if message.text == "⏭️ O'tkazib yuborish" else (message.text or "").strip()
    await state.update_data(university=uni)
    await state.set_state(SlideState.waiting_faculty)
    await message.answer(
        "🎓 **Fakultet yoki yo'nalish nomini** yozing:",
        reply_markup=skip_kb(),
        parse_mode="Markdown",
    )


@dp.message(SlideState.waiting_faculty)
async def process_faculty(message: types.Message, state: FSMContext):
    fac = "" if message.text == "⏭️ O'tkazib yuborish" else (message.text or "").strip()
    await state.update_data(faculty=fac)
    await state.set_state(SlideState.waiting_author)
    await message.answer(
        "👤 **Tayyorladi** (Talaba ism-familiyasi va guruhini yozing):",
        reply_markup=skip_kb(),
        parse_mode="Markdown",
    )


@dp.message(SlideState.waiting_author)
async def process_author(message: types.Message, state: FSMContext):
    author = "" if message.text == "⏭️ O'tkazib yuborish" else (message.text or "").strip()
    await state.update_data(author=author)
    await state.set_state(SlideState.waiting_teacher)
    await message.answer(
        "👨‍🏫 **Qabul qildi** (O'qituvchi ism-familiyasini yozing):",
        reply_markup=skip_kb(),
        parse_mode="Markdown",
    )


@dp.message(SlideState.waiting_teacher)
async def process_teacher(message: types.Message, state: FSMContext):
    teacher = "" if message.text == "⏭️ O'tkazib yuborish" else (message.text or "").strip()
    await state.update_data(teacher=teacher)
    await state.set_state(SlideState.waiting_count)
    await message.answer("📑 Nechta slayd kerak (Titul varaq bilan birga)?", reply_markup=count_kb())


@dp.callback_query(SlideState.waiting_count, F.data.startswith("scount_"))
async def process_slide_count(callback: types.CallbackQuery, state: FSMContext):
    count = int(callback.data.split("_")[1])
    await state.update_data(slide_count=count)
    await state.set_state(SlideState.waiting_theme)
    await callback.message.edit_text("🎨 Taqdimot dizaynini tanlang:", reply_markup=theme_kb())
    await callback.answer()


@dp.callback_query(SlideState.waiting_theme, F.data.startswith("theme_"))
async def process_slide_theme(callback: types.CallbackQuery, state: FSMContext):
    theme = callback.data.split("_")[1]
    data = await state.get_data()
    await state.clear()
    await callback.answer()

    status_msg = await callback.message.edit_text(
        "⚡ AI titul varaq, ma'lumotlar va mavzuga mos rasmlarni tezkor tayyorlamoqda..."
    )
    file_path = None
    try:
        slides_json = await asyncio.to_thread(
            generate_presentation_data,
            data["topic"],
            data["slide_count"],
            data.get("author", ""),
            data.get("university", ""),
            data.get("faculty", ""),
            data.get("teacher", ""),
            data.get("lang", "O'zbek"),
        )
        file_path = await asyncio.to_thread(build_pptx, slides_json, theme)
        await callback.message.answer_document(
            FSInputFile(file_path),
            caption=(
                f"✅ **Mukammal taqdimot tayyor!**\n"
                f"📌 Mavzu: {data['topic']}\n"
                f"🌐 Til: {data.get('lang', 'O‘zbek')} | 📑 Slaydlar: {data['slide_count']} ta"
            ),
            reply_markup=main_menu_kb(),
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


# ==================== 3. QUIZ (TIL TANLASH + 15-40 TA + NATIJA + QAYTA BOSHLASH) ====================
@dp.message(F.text == "📝 Test (Quiz) tuzish")
async def start_quiz(message: types.Message, state: FSMContext):
    await state.clear()
    await state.set_state(QuizState.waiting_lang)
    await message.answer("🌐 Test savollari qaysi **tilda** tuzilsin?", reply_markup=lang_kb("qlang"), parse_mode="Markdown")


@dp.callback_query(QuizState.waiting_lang, F.data.startswith("qlang_"))
async def process_quiz_lang(callback: types.CallbackQuery, state: FSMContext):
    lang = callback.data.split("_", 1)[1]
    await state.update_data(lang=lang)
    await state.set_state(QuizState.waiting_text)
    await callback.answer()
    await callback.message.edit_text(
        f"✅ Tanlangan til: **{lang}**\n\n"
        "📄 Endi test tuzish uchun **matn yuboring** yoki **PDF / TXT** fayl tashlang:",
        parse_mode="Markdown",
    )


@dp.message(QuizState.waiting_text)
async def process_quiz(message: types.Message, state: FSMContext):
    text = ""
    if message.document:
        doc = message.document
        file_name = (doc.file_name or "").lower()
        if not (file_name.endswith(".pdf") or file_name.endswith(".txt")):
            await message.answer("⚠️ Faqat **PDF** yoki **TXT** fayl, yoxud oddiy matn yuboring.", parse_mode="Markdown")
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
                pages_text = [p.extract_text() or "" for p in reader.pages[:60]]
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
        await message.answer("⚠️ Iltimos, matn yoki **PDF** fayl yuboring.", parse_mode="Markdown")
        return

    if len(text) < 80:
        await message.answer("⚠️ Matn juda qisqa! Kamida 4–5 gapdan iborat matn yoki matnli PDF yuboring.")
        return

    await state.update_data(source_text=text)
    await state.set_state(QuizState.waiting_count)
    await message.answer(
        f"✅ Matn qabul qilindi ({len(text)} belgi).\n\nNechta test savoli tuzay (15–40)?",
        reply_markup=quiz_count_kb(),
    )


async def _send_quiz_session(
    chat_id: int,
    user_id: int,
    status_msg: types.Message,
    source_text: str,
    count: int,
    used_questions: list[str],
    lang: str,
):
    questions = await asyncio.to_thread(generate_quiz_questions, source_text, count, used_questions, lang)
    if not questions:
        await status_msg.edit_text("❌ Test savollarini tuzib bo'lmadi, matnni tekshirib qayta urinib ko'ring.")
        return

    new_used = used_questions + [q.get("question", "") for q in questions]
    USER_QUIZ_SESSIONS[user_id] = {
        "source_text": source_text,
        "count": count,
        "lang": lang,
        "used_questions": new_used,
        "total": len(questions),
        "answered": 0,
        "correct": 0,
    }

    await status_msg.edit_text(f"✅ {len(questions)} ta test tayyor! Savollar yuborilmoqda...")
    for idx, q in enumerate(questions, start=1):
        options = [str(opt)[:100] for opt in q.get("options", [])[:4]]
        if len(options) < 2:
            continue
        correct_id = int(q.get("correct_index", 0))
        if correct_id < 0 or correct_id >= len(options):
            correct_id = 0
        q_text = f"{idx}. {q.get('question', '')}"[:300]

        sent_poll = await bot.send_poll(
            chat_id=chat_id,
            question=q_text,
            options=options,
            type="quiz",
            correct_option_id=correct_id,
            is_anonymous=False,
        )
        if sent_poll.poll:
            POLL_ANSWERS[sent_poll.poll.id] = {
                "user_id": user_id,
                "correct_id": correct_id,
            }
        await asyncio.sleep(0.15)

    await bot.send_message(
        chat_id=chat_id,
        text=(
            f"🎯 **{len(questions)} ta savol yuborildi!**\n\n"
            "Barcha testlarni ishlab bo'lgach, natijangizni ko'rishingiz yoki "
            "xuddi shu mavzudan **boshqacha yangi test** boshlashingiz mumkin:"
        ),
        reply_markup=quiz_finish_kb(),
        parse_mode="Markdown",
    )


@dp.callback_query(QuizState.waiting_count, F.data.startswith("qcount_"))
async def process_quiz_count(callback: types.CallbackQuery, state: FSMContext):
    count = int(callback.data.split("_")[1])
    data = await state.get_data()
    await state.clear()
    await callback.answer()

    status_msg = await callback.message.edit_text(f"⚡ AI {count} ta test savolini tezkor tuzmoqda...")
    try:
        await _send_quiz_session(
            callback.message.chat.id,
            callback.from_user.id,
            status_msg,
            data["source_text"],
            count,
            [],
            data.get("lang", "O'zbek"),
        )
    except Exception as e:
        await status_msg.edit_text(f"❌ Xatolik yuz berdi: {e}")


@dp.poll_answer()
async def handle_poll_answer(poll_answer: types.PollAnswer):
    poll_id = poll_answer.poll_id
    info = POLL_ANSWERS.get(poll_id)
    if not info:
        return
    user_id = info["user_id"]
    session = USER_QUIZ_SESSIONS.get(user_id)
    if not session:
        return

    if poll_answer.option_ids:
        session["answered"] += 1
        if poll_answer.option_ids[0] == info["correct_id"]:
            session["correct"] += 1


@dp.callback_query(F.data == "quiz_results")
async def show_quiz_results(callback: types.CallbackQuery):
    session = USER_QUIZ_SESSIONS.get(callback.from_user.id)
    if not session:
        await callback.answer("Natijalar topilmadi.", show_alert=True)
        return

    total = session["total"]
    answered = session["answered"]
    correct = session["correct"]
    wrong = max(0, answered - correct)
    percent = round((correct / total) * 100, 1) if total > 0 else 0

    if percent >= 86:
        grade = "🏆 A'lo (5)"
    elif percent >= 71:
        grade = "👏 Yaxshi (4)"
    elif percent >= 56:
        grade = "📘 Qoniqarli (3)"
    else:
        grade = "📚 Qayta tayyorlanish kerak (2)"

    await callback.answer()
    await callback.message.answer(
        f"📊 **TEST NATIJALARI**\n\n"
        f"📝 Jami savollar: **{total} ta**\n"
        f"✍️ Ishlangan savollar: **{answered} ta**\n"
        f"✅ To'g'ri javoblar: **{correct} ta**\n"
        f"❌ Noto'g'ri javoblar: **{wrong} ta**\n"
        f"📈 Natija foizi: **{percent}%**\n"
        f"🎓 Baho: **{grade}**",
        reply_markup=quiz_finish_kb(),
        parse_mode="Markdown",
    )


@dp.callback_query(F.data == "quiz_restart")
async def restart_quiz_new_questions(callback: types.CallbackQuery):
    session = USER_QUIZ_SESSIONS.get(callback.from_user.id)
    if not session:
        await callback.answer("Avval matn yoki PDF yuboring.", show_alert=True)
        return

    await callback.answer()
    status_msg = await callback.message.answer(
        f"🔄 Xuddi shu manbadan **{session['count']} ta yangi (boshqacha)** savol tuzilmoqda..."
    )
    try:
        await _send_quiz_session(
            callback.message.chat.id,
            callback.from_user.id,
            status_msg,
            session["source_text"],
            session["count"],
            session["used_questions"],
            session.get("lang", "O'zbek"),
        )
    except Exception as e:
        await status_msg.edit_text(f"❌ Xatolik yuz berdi: {e}")


# ==================== RENDER WEB SERVER ====================
async def handle_health(request):
    return web.Response(text="EduDeckAI Bot is running!")


async def start_web_server():
    app = web.Application()
    app.router.add_get("/", handle_health)
    runner = web.AppRunner(app)
    await runner.setup()
    port = int(os.environ.get("PORT", 10000))
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()

class DocxStates(StatesGroup):
    choosing_type = State()
    waiting_topic = State()
    waiting_subject = State()
    waiting_ministry = State()
    waiting_university = State()
    waiting_faculty = State()
    waiting_student = State()
    waiting_teacher = State()
    choosing_pages = State()


def get_skip_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⏭ O'tkazib yuborish", callback_data="docx_skip")]
    ])


@dp.message(F.text == "📄 Referat / Mustaqil ish")
async def start_docx_flow(message: types.Message, state: FSMContext):
    await state.clear()
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="📑 Referat", callback_data="doctype_referat"),
            InlineKeyboardButton(text="📘 Mustaqil ish", callback_data="doctype_mustaqil")
        ]
    ])
    await message.answer("Qaysi turdagi hujjat tayyorlaymiz?", reply_markup=kb)
    await state.set_state(DocxStates.choosing_type)


@dp.callback_query(DocxStates.choosing_type, F.data.startswith("doctype_"))
async def process_doc_type(callback: types.CallbackQuery, state: FSMContext):
    doc_type = callback.data.split("_")[1]
    await state.update_data(doc_type=doc_type)
    await callback.message.edit_text("✍️ Hujjat **mavzusini** kiriting:")
    await state.set_state(DocxStates.waiting_topic)


@dp.message(DocxStates.waiting_topic)
async def process_docx_topic(message: types.Message, state: FSMContext):
    await state.update_data(topic=message.text.strip())
    await message.answer("📚 **Fan nomini** kiriting:", reply_markup=get_skip_kb())
    await state.set_state(DocxStates.waiting_subject)


@dp.message(DocxStates.waiting_subject)
async def process_docx_subject(message: types.Message, state: FSMContext):
    await state.update_data(subject=message.text.strip())
    await message.answer("🏛 **Vazirlik nomini** kiriting:", reply_markup=get_skip_kb())
    await state.set_state(DocxStates.waiting_ministry)


@dp.message(DocxStates.waiting_ministry)
async def process_docx_ministry(message: types.Message, state: FSMContext):
    await state.update_data(ministry=message.text.strip())
    await message.answer("🎓 **Universitet / OTM nomini** kiriting:", reply_markup=get_skip_kb())
    await state.set_state(DocxStates.waiting_university)


@dp.message(DocxStates.waiting_university)
async def process_docx_university(message: types.Message, state: FSMContext):
    await state.update_data(university=message.text.strip())
    await message.answer("🏫 **Fakultet va yo'nalishni** kiriting:", reply_markup=get_skip_kb())
    await state.set_state(DocxStates.waiting_faculty)


@dp.message(DocxStates.waiting_faculty)
async def process_docx_faculty(message: types.Message, state: FSMContext):
    await state.update_data(faculty=message.text.strip())
    await message.answer("👤 **Talaba F.I.Sh. va guruhini** kiriting:", reply_markup=get_skip_kb())
    await state.set_state(DocxStates.waiting_student)


@dp.message(DocxStates.waiting_student)
async def process_docx_student(message: types.Message, state: FSMContext):
    await state.update_data(student=message.text.strip())
    await message.answer("👨‍🏫 **Qabul qiluvchi o'qituvchi F.I.Sh.** ni kiriting:", reply_markup=get_skip_kb())
    await state.set_state(DocxStates.waiting_teacher)


@dp.message(DocxStates.waiting_teacher)
async def process_docx_teacher(message: types.Message, state: FSMContext):
    await state.update_data(teacher=message.text.strip())
    await ask_docx_pages(message, state)


@dp.callback_query(F.data == "docx_skip")
async def skip_docx_step(callback: types.CallbackQuery, state: FSMContext):
    current = await state.get_state()
    await callback.message.delete()
    if current == DocxStates.waiting_subject:
        await callback.message.answer("🏛 **Vazirlik nomini** kiriting:", reply_markup=get_skip_kb())
        await state.set_state(DocxStates.waiting_ministry)
    elif current == DocxStates.waiting_ministry:
        await callback.message.answer("🎓 **Universitet / OTM nomini** kiriting:", reply_markup=get_skip_kb())
        await state.set_state(DocxStates.waiting_university)
    elif current == DocxStates.waiting_university:
        await callback.message.answer("🏫 **Fakultet va yo'nalishni** kiriting:", reply_markup=get_skip_kb())
        await state.set_state(DocxStates.waiting_faculty)
    elif current == DocxStates.waiting_faculty:
        await callback.message.answer("👤 **Talaba F.I.Sh. va guruhini** kiriting:", reply_markup=get_skip_kb())
        await state.set_state(DocxStates.waiting_student)
    elif current == DocxStates.waiting_student:
        await callback.message.answer("👨‍🏫 **Qabul qiluvchi o'qituvchi F.I.Sh.** ni kiriting:", reply_markup=get_skip_kb())
        await state.set_state(DocxStates.waiting_teacher)
    elif current == DocxStates.waiting_teacher:
        await ask_docx_pages(callback.message, state)


async def ask_docx_pages(message: types.Message, state: FSMContext):
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="📄 6–8 bet", callback_data="pages_6-8"),
            InlineKeyboardButton(text="📄 10–12 bet", callback_data="pages_10-12"),
            InlineKeyboardButton(text="📄 15+ bet", callback_data="pages_15+")
        ]
    ])
    await message.answer("📊 Hujjat hajmini tanlang:", reply_markup=kb)
    await state.set_state(DocxStates.choosing_pages)


@dp.callback_query(DocxStates.choosing_pages, F.data.startswith("pages_"))
async def finish_docx_generation(callback: types.CallbackQuery, state: FSMContext):
    pages = callback.data.split("_")[1]
    user_data = await state.get_data()
    lang = user_data.get("lang", "uz")
    topic = user_data.get("topic", "Mavzu")
    doc_type = user_data.get("doc_type", "referat")

    wait_msg = await callback.message.edit_text("⏳ Hujjat matni yozilmoqda va Word formatiga keltirilmoqda (20–40 soniya)...")

    try:
        ai_content = await generate_academic_work(topic=topic, doc_type=doc_type, lang=lang, pages=pages)
        safe_name = "".join(c if c.isalnum() or c in " _-" else "_" for c in topic)[:40].strip()
        os.makedirs("temp_files", exist_ok=True)
        file_path = f"temp_files/{safe_name}_{callback.from_user.id}.docx"

        user_data["lang"] = lang
        build_academic_docx(data=ai_content, metadata=user_data, output_path=file_path)

        doc_file = types.FSInputFile(file_path)
        await callback.message.answer_document(
            document=doc_file,
            caption=f"✅ Tayyor!\n📌 Mavzu: **{topic}**\n📐 Standart: Times New Roman 14, 1.5 interval"
        )
        await wait_msg.delete()
        if os.path.exists(file_path):
            os.remove(file_path)
    except Exception as e:
        await wait_msg.edit_text(f"❌ Xatolik yuz berdi: {str(e)}")
    finally:
        await state.clear()



async def main():
    await start_web_server()
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())