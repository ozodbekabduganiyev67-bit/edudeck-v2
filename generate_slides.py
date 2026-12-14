import os
import json
import re
import asyncio
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
if not GEMINI_API_KEY:
    raise ValueError("GEMINI_API_KEY .env faylida yoki server muhitida topilmadi!")

client = genai.Client(api_key=GEMINI_API_KEY)


def get_working_models() -> list[str]:
    priority = [
        "gemini-3.5-flash-lite",
        "gemini-3.5-flash",
        "gemini-3.8-flash",
        "gemini-3.0-flash",
        "gemini-2.5-flash-lite",
        "gemini-2.5-flash",
    ]
    try:
        available = []
        for m in client.models.list():
            name = m.name.replace("models/", "")
            if (
                "flash" in name
                and "tts" not in name
                and "image" not in name
                and "audio" not in name
                and "thinking" not in name
            ):
                available.append(name)
        ordered = [p for p in priority if p in available]
        for a in available:
            if a not in ordered:
                ordered.append(a)
        return ordered if ordered else priority
    except Exception:
        return priority


MODELS_TO_TRY = get_working_models()


def _clean_json_text(raw: str) -> str:
    text = raw.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    return text.strip()


def _call_gemini_json_sync(prompt: str):
    last_error = None
    for model_name in MODELS_TO_TRY:
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    temperature=0.7,
                ),
            )
            cleaned = _clean_json_text(response.text)
            return json.loads(cleaned)
        except Exception as e:
            last_error = e
            continue
    raise RuntimeError(f"Gemini API xatosi: {last_error}")


async def _call_gemini_json(prompt: str):
    return await asyncio.to_thread(_call_gemini_json_sync, prompt)


async def generate_presentation_data(
    topic: str,
    slide_count: int = 8,
    language: str = None,
    lang: str = None,
    author: str = "",
    **kwargs,
) -> dict:
    final_lang = language or lang or "O'zbek"
    prompt = f"""
Siz professional akademik va biznes taqdimotlar tuzuvchi ekspertsiz.
Mavzu: "{topic}"
Til: {final_lang}
Slaydlar soni: {slide_count} ta (1-slayd titul varaq, oxirgi slayd xulosa va savol-javob).

Faqat quyidagi JSON formatida javob qaytaring (hech qanday qo'shimcha izohsiz):
{{
  "title": "Taqdimotning asosiy sarlavhasi",
  "subtitle": "Qisqacha tavsif yoki ostsarlavha",
  "slides": [
    {{
      "title": "Slayd sarlavhasi",
      "bullets": [
        "1-asosiy fikr (aniq va mazmunli, 12-18 so'z)",
        "2-asosiy fikr (aniq va mazmunli, 12-18 so'z)",
        "3-asosiy fikr (aniq va mazmunli, 12-18 so'z)",
        "4-asosiy fikr (aniq va mazmunli, 12-18 so'z)"
      ],
      "image_keyword": "slayd mavzusiga mos 2-3 so'zli inglizcha kalit so'z"
    }}
  ]
}}

Talablar:
- "slides" ro'yxatida jami {slide_count - 1} ta kontent slaydi bo'lsin (chunki 1-slayd titul bo'ladi).
- Barcha matnlar sof, ravon {final_lang} tilida yozilsin.
- Har bir slaydda 3-5 ta mazmunli punkt bo'lsin.
"""
    data = await _call_gemini_json(prompt)
    if author:
        data["author"] = author
    return data


async def generate_quiz_questions(
    topic: str,
    count: int = 10,
    language: str = None,
    lang: str = None,
    **kwargs,
) -> list[dict]:
    final_lang = language or lang or "O'zbek"
    prompt = f"""
Mavzu: "{topic}"
Til: {final_lang}
Savollar soni: {count} ta test savoli.

Faqat quyidagi JSON massiv formatida javob qaytaring:
[
  {{
    "question": "Savol matni?",
    "options": ["A variant", "B variant", "C variant", "D variant"],
    "correct_index": 0,
    "explanation": "Qisqacha izoh"
  }}
]

Talablar:
- Har bir savolda aniq 4 ta variant ("options") bo'lsin.
- "correct_index" 0 dan 3 gacha butun son bo'lsin.
- Barcha matnlar {final_lang} tilida yozilsin.
"""
    data = await _call_gemini_json(prompt)
    if isinstance(data, dict) and "questions" in data:
        return data["questions"]
    return data


async def generate_academic_work(
    topic: str,
    doc_type: str = "referat",
    page_count: int = 10,
    language: str = None,
    lang: str = None,
    ministry: str = "",
    university: str = "",
    faculty: str = "",
    author: str = "",
    teacher: str = "",
    **kwargs,
) -> dict:
    final_lang = language or lang or "O'zbek"
    doc_label = "REFERAT" if doc_type.lower() == "referat" else "MUSTAQIL ISH"
    chapters_count = 3 if page_count >= 10 else 2
    paragraphs_per_section = 4 if page_count >= 12 else 3

    prompt = f"""
Siz oliy ta'lim muassasalari (OTM) talabalari uchun chuqur ilmiy-akademik {doc_label} yozuvchi professorsiz.
Mavzu: "{topic}"
Hujjat turi: {doc_label}
Maqsadli hajm: taxminan {page_count} bet (Times New Roman 14, 1.5 interval).
Til: {final_lang}

Faqat quyidagi JSON strukturada to'liq akademik matn qaytaring:
{{
  "title": "{topic}",
  "outline": [
    "Kirish",
    "I bob. ...",
    "II bob. ...",
    "Xulosa",
    "Foydalanilgan adabiyotlar ro'yxati"
  ],
  "introduction": [
    "Kirish 1-xatboshi (mavzuning dolzarbligi, 90-130 so'z)...",
    "Kirish 2-xatboshi (ishning maqsadi va vazifalari, 90-130 so'z)...",
    "Kirish 3-xatboshi (ob'ekti, predmeti va metodlari, 80-110 so'z)..."
  ],
  "chapters": [
    {{
      "chapter_title": "I BOB. MAVZUNING NAZARIY VA METODOLOGIK ASOSLARI",
      "sections": [
        {{
          "section_title": "1.1. ... (mavzuga mos aniq paragraf nomi)",
          "paragraphs": [
            "Batafsil ilmiy tahlil, ta'riflar, olimlar qarashlari va misollar (har bir xatboshi 100-150 so'z)..."
          ]
        }},
        {{
          "section_title": "1.2. ... (ikkinchi paragraf nomi)",
          "paragraphs": [
            "Batafsil ilmiy tahlil (har bir xatboshi 100-150 so'z)..."
          ]
        }}
      ]
    }}
  ],
  "conclusion": [
    "Xulosa 1-xatboshi (umumiy ilmiy xulosalar, 90-130 so'z)...",
    "Xulosa 2-xatboshi (amaliy taklif va tavsiyalar, 90-130 so'z)..."
  ],
  "references": [
    "1. O'zbekiston Respublikasi Prezidentining qaror va farmonlari yoki asosiy darslik (muallif, nomi, shahar, nashriyot, yil, betlar).",
    "2. ...",
    "3. ...",
    "4. ...",
    "5. ...",
    "6. ..."
  ]
}}

Qat'iy talablar:
- "chapters" ichida {chapters_count} ta bob bo'lsin, har bir bobda kamida 2 tadan paragraf (1.1, 1.2, 2.1, 2.2...) bo'lsin.
- Har bir paragrafda kamida {paragraphs_per_section} ta keng, akademik uslubdagi xatboshi (har biri 100-150 so'z) yozilsin, matn qisqa va yuzaki bo'lib qolmasin.
- "outline" ro'yxati barcha bob va paragraf sarlavhalari bilan aniq mos kelsin.
- "references" ro'yxatida mavzuga mos 6-8 ta real ilmiy manba, darslik va internet manzillari keltirilsin.
- Barcha matnlar faqat {final_lang} tilida, ilmiy-akademik uslubda yozilsin.
"""
    data = await _call_gemini_json(prompt)
    data["meta"] = {
        "doc_type": doc_label,
        "ministry": ministry,
        "university": university,
        "faculty": faculty,
        "author": author,
        "teacher": teacher,
        "language": final_lang,
    }
    return data