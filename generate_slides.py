import os
import json
import time
import re
from google import genai
from dotenv import load_dotenv

load_dotenv()


def get_client():
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY topilmadi!")
    return genai.Client(api_key=api_key)


def _get_available_models(client) -> list[str]:
    preferred = [
        "gemini-3.8-flash",
        "gemini-3.5-flash",
        "gemini-3.5-flash-lite",
        "gemini-2.5-flash",
        "gemini-2.5-flash-lite",
    ]
    found = []
    try:
        for m in client.models.list():
            name = getattr(m, "name", "") or ""
            short = name.replace("models/", "")
            methods = getattr(m, "supported_generation_methods", []) or []
            if "flash" in short.lower() and (not methods or "generateContent" in methods):
                found.append(short)
    except Exception:
        pass

    ordered = [m for m in preferred if m in found]
    for m in found:
        if m not in ordered:
            ordered.append(m)
    return ordered if ordered else preferred


def _call_gemini_with_retry(prompt: str, max_retries: int = 3) -> str:
    client = get_client()
    models = _get_available_models(client)
    last_err = None

    for model_name in models:
        for attempt in range(max_retries):
            try:
                response = client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                )
                if response and response.text:
                    return response.text
            except Exception as e:
                last_err = e
                err_str = str(e)
                if "404" in err_str or "NOT_FOUND" in err_str:
                    break
                if "503" in err_str or "429" in err_str or "UNAVAILABLE" in err_str:
                    time.sleep(2 * (attempt + 1))
                    continue
                break
    raise RuntimeError(f"Gemini API javob bermadi: {last_err}")


def _clean_json(raw: str) -> str:
    raw = raw.strip()
    raw = re.sub(r"^```(?:json)?\s*", "", raw)
    raw = re.sub(r"\s*```$", "", raw)
    return raw.strip()


def generate_presentation_data(
    topic: str,
    slide_count: int = 10,
    author: str = "",
    university: str = "Toshkent Axborot Texnologiyalari Universiteti",
    faculty: str = "Kiberxavfsizlik fakulteti",
    teacher: str = "",
    lang: str = "O'zbek",
) -> dict:
    content_slides = max(4, slide_count - 1)
    prompt = f"""
Sen akademik va professional taqdimotlar tayyorlovchi ekspertsan.
Mavzu: "{topic}"
Til: {lang}
Asosiy mazmunli slaydlar soni: {content_slides} ta (1-slayd alohida Titul varaq bo'ladi, shuning uchun {content_slides} ta mazmunli slayd yarat: 1-si Reja, o'rtadagilari chuqur tahlil va faktlar, oxirgisi Xulosa va foydalanilgan adabiyotlar).

Har bir slaydda:
- "heading": Aniq va ilmiy sarlavha
- "bullets": 5 ta BATAFSIL, mazmunli va ilmiy asoslangan fikr (har biri 12-22 so'zdan iborat to'liq gap bo'lsin, yuzaki qisqa so'zlar yozma!)
- "image_query": Ushbu slayd mavzusiga mos rasm topish uchun INGLIZ TILIDA 2-4 so'zli aniq qidiruv so'zi (masalan: "cybersecurity network protection", "artificial intelligence brain", "solar energy panels")
- "note": Slayd pastki qismi uchun muhim fakt yoki xulosa

Faqat quyidagi JSON formatida javob qaytar:
{{
  "title": "{topic}",
  "subtitle": "Mavzu bo'yicha kengaytirilgan ilmiy-amaliy taqdimot",
  "university": "{university}",
  "faculty": "{faculty}",
  "author": "{author}",
  "teacher": "{teacher}",
  "slides": [
    {{
      "heading": "Slayd sarlavhasi",
      "bullets": [
        "1-batafsil fikr...",
        "2-batafsil fikr...",
        "3-batafsil fikr...",
        "4-batafsil fikr...",
        "5-batafsil fikr..."
      ],
      "image_query": "english search keywords",
      "note": "Muhim ilmiy fakt yoki izoh"
    }}
  ]
}}
"""
    raw = _call_gemini_with_retry(prompt)
    return json.loads(_clean_json(raw))


def generate_quiz_questions(
    source_text: str,
    count: int = 15,
    exclude_questions: list[str] | None = None,
    lang: str = "O'zbek",
) -> list[dict]:
    count = max(15, min(40, count))
    all_questions = []
    batch_size = 10
    remaining = count
    previous_list = list(exclude_questions) if exclude_questions else []

    while remaining > 0:
        current_batch = min(batch_size, remaining)
        current_titles = [q["question"] for q in all_questions] + previous_list
        avoid_block = ""
        if current_titles:
            sample_avoid = current_titles[-40:]
            avoid_block = (
                "\nMUHIM: Quyidagi oldin tuzilgan savollarni MUTLAQO takrorlama, matnning boshqa qismlaridan yangi va boshqacha savollar tuz:\n"
                + "\n".join(f"- {q}" for q in sample_avoid)
            )

        prompt = f"""
Quyidagi matn asosida {lang} tilida {current_batch} ta chuqur va mantiqiy test savoli tuz.
Har bir savolda 4 ta variant (A, B, C, D) va bitta to'g'ri javob indeksi (0, 1, 2 yoki 3) bo'lsin.
Variantlar uzunligi 95 belgidan oshmasin. Savol matni 280 belgidan oshmasin.
{avoid_block}

Matn:
{source_text[:18000]}

Faqat quyidagi JSON ro'yxat formatida javob ber:
[
  {{
    "question": "Savol matni?",
    "options": ["Variant A", "Variant B", "Variant C", "Variant D"],
    "correct_index": 0
  }}
]
"""
        raw = _call_gemini_with_retry(prompt)
        batch_data = json.loads(_clean_json(raw))
        if isinstance(batch_data, list) and batch_data:
            all_questions.extend(batch_data)
            remaining -= len(batch_data)
        else:
            break
        if remaining > 0:
            time.sleep(1.2)

    return all_questions[:count]