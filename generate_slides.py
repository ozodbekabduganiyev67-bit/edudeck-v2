async def generate_academic_work(topic: str, doc_type: str = "referat", lang: str = "uz", pages: str = "8-10") -> dict:
    lang_map = {"uz": "O'zbek tilida", "ru": "На русском языке", "en": "In English"}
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

    Javobni FAQAT quyidagi JSON formatida qaytar (hech qanday qo'shimcha izoh yoki markdown belgisiz):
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

    models_to_try = ["gemini-2.5-flash", "gemini-2.0-flash"]
    last_error = None

    for model_name in models_to_try:
        try:
            response = await client.aio.models.generate_content(
                model=model_name,
                contents=prompt,
                config={"response_mime_type": "application/json"}
            )
            raw_text = response.text.strip()
            if raw_text.startswith("```"):
                raw_text = raw_text.strip("`").replace("json\n", "", 1).strip()
            return json.loads(raw_text)
        except Exception as e:
            last_error = e
            continue

    raise RuntimeError(f"AI generatsiya xatosi: {last_error}")