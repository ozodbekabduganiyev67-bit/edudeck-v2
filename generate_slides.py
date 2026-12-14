import os
import json
import asyncio
from google import genai
from dotenv import load_dotenv

load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
client = genai.Client(api_key=GEMINI_API_KEY)

MODELS_TO_TRY = ["gemini-3.8-flash", "gemini-2.5-flash"]
_WORKING_MODEL = None


def _clean_json(raw_text: str) -> str:
    text = raw_text.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    return text


async def _call_gemini_json(prompt: str):
    global _WORKING_MODEL
    models = [_WORKING_MODEL] + [m for m in MODELS_TO_TRY if m != _WORKING_MODEL] if _WORKING_MODEL else MODELS_TO_TRY
    last_error = None

    for model_name in models:
        try:
            response = await client.aio.models.generate_content(
                model=model_name,
                contents=prompt,
                config={"response_mime_type": "application/json"}
            )
            cleaned = _clean_json(response.text)
            parsed = json.loads(cleaned)
            _WORKING_MODEL = model_name
            return parsed
        except Exception as e:
            last_error = e
            continue

    raise RuntimeError(f"Gemini API xatosi: {last_error}")


async def generate_presentation_data(topic: str, num_slides: int = 8, lang: str = "uz") -> dict:
    lang_map = {
        "uz": "O'zbek tilida",
        "ru": "На русском языке",
        "en": "In English"
    }
    target_lang = lang_map.get(lang, "O'zbek tilida")

    prompt = f"""
    Sen taqdimot (PowerPoint) tayyorlovchi professional mutaxassissan.
    Mavzu: "{topic}"
    Slaydlar soni: {num_slides} ta (asosiy kontent slaydlari).
    Til: {target_lang}

    Talablar:
    1. Har bir slayd uchun aniq sarlavha ("title"), 3-4 ta qisqa va mazmunli punkt ("bullets") hamda rasm qidirish uchun ingliz tilida 2-3 so'zlik kalit so'z ("image_keyword") berilsin.
    2. Oxirgi slayd xulosa va natijalarga bag'ishlansin.
    3. Javobni FAQAT quyidagi JSON formatida qaytar:
    {{
        "title": "{topic}",
        "subtitle": "Qisqacha tavsif",
        "slides": [
            {{
                "title": "Slayd sarlavhasi",
                "bullets": [
                    "1-punkt matni",
                    "2-punkt matni",
                    "3-punkt matni"
                ],
                "image_keyword": "english search keyword"
            }}
        ]
    }}
    """
    return await _call_gemini_json(prompt)


async def _generate_quiz_batch(source_text: str, count: int, lang: str, batch_num: int) -> list:
    lang_map = {
        "uz": "O'zbek tilida",
        "ru": "На русском языке",
        "en": "In English"
    }
    target_lang = lang_map.get(lang, "O'zbek tilida")

    prompt = f"""
    Quyidagi matn yoki mavzu asosida {count} ta sifatli test savoli tuz (Part {batch_num}).
    Til: {target_lang}

    Matn / Mavzu:
    \"\"\"{source_text[:12000]}\"\"\"

    Talablar:
    1. Har bir savolda 4 ta javob varianti ("options") bo'lsin.
    2. "correct_index" to'g'ri javobning indeksi (0, 1, 2 yoki 3) bo'lsin.
    3. Savollar takrorlanmasin, mantiqiy va tushunarli bo'lsin.
    4. Javobni FAQAT JSON ro'yxat (array) ko'rinishida qaytar:
    [
        {{
            "question": "Savol matni?",
            "options": ["A varianti", "B varianti", "C varianti", "D varianti"],
            "correct_index": 0
        }}
    ]
    """
    result = await _call_gemini_json(prompt)
    if isinstance(result, dict) and "questions" in result:
        return result["questions"]
    return result if isinstance(result, list) else []


async def generate_quiz_questions(source_text: str, total_questions: int = 15, lang: str = "uz") -> list:
    batch_size = 20
    tasks = []
    remaining = total_questions
    batch_num = 1

    while remaining > 0:
        current_count = min(batch_size, remaining)
        tasks.append(_generate_quiz_batch(source_text, current_count, lang, batch_num))
        remaining -= current_count
        batch_num += 1

    batches = await asyncio.gather(*tasks)
    all_questions = []
    for batch in batches:
        all_questions.extend(batch)

    return all_questions[:total_questions]


async def generate_academic_work(topic: str, doc_type: str = "referat", lang: str = "uz", pages: str = "8-10") -> dict:
    lang_map = {
        "uz": "O'zbek tilida",
        "ru": "На русском языке",
        "en": "In English"
    }
    target_lang = lang_map.get(lang, "O'zbek tilida")
    work_name = "Referat" if doc_type == "referat" else "Mustaqil ish"

    if pages == "6-8":
        chapters_count = 3
        words_per_chapter = "350-450"
    elif pages == "10-12":
        chapters_count = 3
        words_per_chapter = "600-750"
    else:
        chapters_count = 4
        words_per_chapter = "750-900"

    prompt = f"""
    Sen oliy ta'lim muassasalari (universitet) talabalari uchun akademik ishlar yozuvchi professional professorsan.
    Mavzu: "{topic}"
    Hujjat turi: {work_name}
    Til: {target_lang}
    Maqsadli hajm: {pages} sahifa.

    Talablar:
    1. Matn chuqur ilmiy, tizimli, tushunarli va akademik uslubda yozilsin.
    2. Kirish qismi (250-300 so'z): mavzuning dolzarbligi, maqsadi va vazifalari yoritilsin.
    3. Asosiy qism: {chapters_count} ta mantiqiy bog'langan bobdan iborat bo'lsin. Har bir bob kamida {words_per_chapter} so'zdan iborat bo'lib, 3-4 ta abzasga (\\n orqali) ajratilsin.
    4. Xulosa qismi (200-250 so'z): asosiy ilmiy xulosalar va takliflar berilsin.
    5. Foydalanilgan adabiyotlar: 6-8 ta real ilmiy kitoblar, darsliklar va ishonchli manbalar ro'yxati keltirilsin.

    Javobni FAQAT quyidagi JSON formatida qaytar:
    {{
        "title": "{topic}",
        "introduction": "Kirish matni...",
        "chapters": [
            {{
                "heading": "1-bob sarlavhasi",
                "content": "1-bobning batafsil matni..."
            }}
        ],
        "conclusion": "Xulosa matni...",
        "references": [
            "Muallif. Kitob nomi. Nashriyot, yil."
        ]
    }}
    """
    return await _call_gemini_json(prompt)