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
        raise ValueError("GEMINI_API_KEY topilmadi! .env yoki Render Environment bo'limini tekshiring.")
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

def generate_presentation_data(topic: str, slide_count: int = 8, author: str = "", lang: str = "O'zbek") -> dict:
    prompt = f"""
Mavzu: "{topic}"
Til: {lang}
Slaydlar soni: {slide_count} ta (1-slayd sarlavha, oxirgi slayd xulosa).
Muallif: {author if author else "Talaba"}

Faqat quyidagi JSON formatida javob qaytar (boshqa matn yozma):
{{
  "title": "Taqdimotning asosiy sarlavhasi",
  "subtitle": "Qisqa izohli sarlavha",
  "author": "{author}",
  "slides": [
    {{
      "heading": "Slayd sarlavhasi",
      "bullets": [
        "1-asosiy fikr (aniq va mazmunli)",
        "2-asosiy fikr",
        "3-asosiy fikr",
        "4-asosiy fikr"
      ],
      "note": "Qisqa qo'shimcha ma'lumot"
    }}
  ]
}}
"""
    raw = _call_gemini_with_retry(prompt)
    return json.loads(_clean_json(raw))

def generate_quiz_questions(source_text: str, count: int = 15, lang: str = "O'zbek") -> list[dict]:
    all_questions = []
    batch_size = 10
    remaining = count

    while remaining > 0:
        current_batch = min(batch_size, remaining)
        existing_q = [q["question"] for q in all_questions]
        avoid_text = f"\nQuyidagi savollarni takrorlama:\n{existing_q}" if existing_q else ""

        prompt = f"""
Quyidagi matn asosida {lang} tilida {current_batch} ta sifatli test savoli tuz.
Har bir savolda 4 ta variant (A, B, C, D) va bitta to'g'ri javob indeksi (0, 1, 2 yoki 3) bo'lsin.
{avoid_text}

Matn:
{source_text[:14000]}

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
        if isinstance(batch_data, list):
            all_questions.extend(batch_data)
            remaining -= len(batch_data)
        else:
            break
        if remaining > 0:
            time.sleep(1.5)

    return all_questions[:count]