import os
import json
import time
import re
from google import genai
from dotenv import load_dotenv

load_dotenv()

_CACHED_MODELS: list[str] | None = None


def get_client():
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY topilmadi!")
    return genai.Client(api_key=api_key)


def _get_available_models(client) -> list[str]:
    global _CACHED_MODELS
    if _CACHED_MODELS:
        return _CACHED_MODELS

    preferred = [
        "gemini-2.5-flash",
        "gemini-3.5-flash",
        "gemini-3.8-flash",
        "gemini-2.5-flash-lite",
        "gemini-3.5-flash-lite",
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
    _CACHED_MODELS = ordered if ordered else preferred
    return _CACHED_MODELS


def _call_gemini_with_retry(prompt: str, max_retries: int = 2) -> str:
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
                    time.sleep(1.5 * (attempt + 1))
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
    university: str = "",
    faculty: str = "",
    teacher: str = "",
    lang: str = "O'zbek",
) -> dict:
    content_slides = max(4, slide_count - 1)
    prompt = f"""
Sen akademik va professional taqdimotlar tayyorlovchi ekspertsan.
Mavzu: "{topic}"
Taqdimot tili: {lang} (BARCHA sarlavha, matn va eslatmalar faqat {lang} tilida bo'lsin!)
Asosiy mazmunli slaydlar soni: {content_slides} ta (1-slayd alohida Titul varaq bo'ladi).

Har bir slaydda:
- "heading": Aniq va ilmiy sarlavha ({lang} tilida)
- "bullets": 5 ta BATAFSIL, mazmunli va ilmiy asoslangan fikr (har biri 12-20 so'zdan iborat to'liq gap bo'lsin)
- "image_query": Ushbu slayd mavzusiga mos rasm topish uchun INGLIZ TILIDA 2 ta eng asosiy kalit so'z (masalan: "Cybersecurity", "Artificial intelligence", "Solar energy", "Computer network")
- "note": Slayd pastki qismi uchun muhim fakt ({lang} tilida)

Faqat quyidagi JSON formatida javob qaytar:
{{
  "title": "{topic}",
  "university": "{university}",
  "faculty": "{faculty}",
  "author": "{author}",
  "teacher": "{teacher}",
  "lang": "{lang}",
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
      "image_query": "English keyword",
      "note": "Muhim ilmiy fakt"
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
    batch_size = 20
    remaining = count
    previous_list = list(exclude_questions) if exclude_questions else []

    while remaining > 0:
        current_batch = min(batch_size, remaining)
        current_titles = [q["question"] for q in all_questions] + previous_list
        avoid_block = ""
        if current_titles:
            sample_avoid = current_titles[-40:]
            avoid_block = (
                "\nMUHIM: Quyidagi savollarni MUTLAQO takrorlama, matnning boshqa qismlaridan yangi savollar tuz:\n"
                + "\n".join(f"- {q}" for q in sample_avoid)
            )

        prompt = f"""
Quyidagi matn asosida {lang} tilida {current_batch} ta chuqur va mantiqiy test savoli tuz (savollar va javob variantlari faqat {lang} tilida bo'lsin).
Har bir savolda 4 ta variant (A, B, C, D) va bitta to'g'ri javob indeksi (0, 1, 2 yoki 3) bo'lsin.
Variantlar 95 belgidan, savol 280 belgidan oshmasin.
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

    return all_questions[:count]