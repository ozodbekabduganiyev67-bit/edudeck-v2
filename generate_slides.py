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


def _to_paragraph_str(val) -> str:
    if isinstance(val, list):
        return "\n".join(str(x).strip() for x in val if str(x).strip())
    if isinstance(val, str):
        return val.strip()
    return str(val or "")


async def generate_presentation_data(
    topic: str,
    slide_count: int = 8,
    language: str = None,
    lang: str = None,
    author: str = "",
    **kwargs,
) -> dict:
    final_lang = language or lang or "uz"
    prompt = f"""
Siz professional akademik va biznes taqdimotlar tuzuvchi ekspertsiz.
Mavzu: "{topic}"
Til kodi: {final_lang} (uz=O'zbek, ru=Rus, en=Ingliz)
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
    final_lang = language or lang or "uz"
    prompt = f"""
Mavzu: "{topic}"
Til kodi: {final_lang} (uz=O'zbek, ru=Rus, en=Ingliz)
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
    **kwargs,
) -> dict:
    final_lang = language or lang or "uz"
    lang_names = {"uz": "O'zbek", "ru": "Rus", "en": "Ingliz"}
    lang_label = lang_names.get(final_lang, final_lang)
    doc_label = "REFERAT" if str(doc_type).lower() == "referat" else "MUSTAQIL ISH"
    chapters_count = 3 if int(page_count) >= 10 else 2
    paragraphs_per_chapter = 6 if int(page_count) >= 12 else 5

    prompt = f"""
Siz oliy ta'lim muassasalari (OTM) talabalari uchun chuqur ilmiy-akademik {doc_label} yozuvchi professorsiz.
Mavzu: "{topic}"
Hujjat turi: {doc_label}
Maqsadli hajm: taxminan {page_count} bet (Times New Roman 14, 1.5 interval).
Til: {lang_label}

Faqat quyidagi JSON strukturada to'liq akademik matn qaytaring:
{{
  "title": "{topic}",
  "introduction": [
    "Kirish 1-xatboshi (mavzuning dolzarbligi, 100-140 so'z)...",
    "Kirish 2-xatboshi (ishning maqsadi va vazifalari, 100-140 so'z)...",
    "Kirish 3-xatboshi (tadqiqot ob'ekti, predmeti va nazariy ahamiyati, 90-120 so'z)..."
  ],
  "chapters": [
    {{
      "heading": "Mavzuning nazariy va metodologik asoslari",
      "content": [
        "1-xatboshi (keng ilmiy tahlil, ta'riflar, 110-150 so'z)...",
        "2-xatboshi (tarixiy rivojlanish va olimlar qarashlari, 110-150 so'z)...",
        "3-xatboshi (chuqur tahlil va misollar, 110-150 so'z)...",
        "4-xatboshi (qiyosiy tahlil va dalillar, 110-150 so'z)...",
        "5-xatboshi (bob bo'yicha oraliq xulosalar, 100-130 so'z)..."
      ]
    }}
  ],
  "conclusion": [
    "Xulosa 1-xatboshi (asosiy ilmiy xulosalar, 100-140 so'z)...",
    "Xulosa 2-xatboshi (amaliy taklif va tavsiyalar, 100-140 so'z)..."
  ],
  "references": [
    "O'zbekiston Respublikasi Prezidentining qaror va farmonlari yoki asosiy darslik (muallif, nomi, shahar, nashriyot, yil, betlar).",
    "Ikkinchi manba (muallif, nomi, shahar, nashriyot, yil).",
    "Uchinchi manba...",
    "To'rtinchi manba...",
    "Beshinchi manba...",
    "Oltinchi manba (rasmiy ilmiy veb-sayt)."
  ]
}}

Qat'iy talablar:
- "chapters" ro'yxatida aniq {chapters_count} ta bob bo'lsin.
- Har bir bobda "heading" (bob nomi, oldiga '1-bob' deb yozmang, chunki dastur o'zi raqamlaydi) va "content" (kamida {paragraphs_per_chapter} ta keng, ilmiy xatboshi, har biri 110-150 so'z) bo'lsin.
- "references" ro'yxatidagi manbalar oldiga "1.", "2." deb raqam qo'ymang, dastur o'zi raqamlaydi.
- Barcha matnlar faqat {lang_label} tilida, ilmiy-akademik uslubda yozilsin.
"""
    raw_data = await _call_gemini_json(prompt)

    normalized_chapters = []
    for ch in raw_data.get("chapters", []):
        heading = ch.get("heading") or ch.get("chapter_title") or ch.get("title") or "Asosiy qism"
        if "content" in ch:
            content_str = _to_paragraph_str(ch["content"])
        elif "sections" in ch:
            parts = []
            for sec in ch["sections"]:
                sec_t = sec.get("section_title", "")
                if sec_t:
                    parts.append(sec_t)
                parts.append(_to_paragraph_str(sec.get("paragraphs") or sec.get("content") or ""))
            content_str = "\n".join(p for p in parts if p)
        else:
            content_str = _to_paragraph_str(ch.get("paragraphs", ""))
        normalized_chapters.append({"heading": heading, "content": content_str})

    clean_refs = []
    for ref in raw_data.get("references", []):
        r_str = re.sub(r"^\d+[\.\)]\s*", "", str(ref).strip())
        if r_str:
            clean_refs.append(r_str)

    return {
        "title": raw_data.get("title", topic),
        "introduction": _to_paragraph_str(raw_data.get("introduction", "")),
        "chapters": normalized_chapters,
        "conclusion": _to_paragraph_str(raw_data.get("conclusion", "")),
        "references": clean_refs,
    }