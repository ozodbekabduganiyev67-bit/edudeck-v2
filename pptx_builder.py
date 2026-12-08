import os
import io
import uuid
import requests
from PIL import Image
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE

THEMES = {
    "navy": {
        "bg": RGBColor(15, 23, 42),
        "card": RGBColor(30, 41, 59),
        "border": RGBColor(56, 189, 248),
        "accent": RGBColor(56, 189, 248),
        "gold": RGBColor(250, 204, 21),
        "title": RGBColor(255, 255, 255),
        "text": RGBColor(226, 232, 240),
        "muted": RGBColor(148, 163, 184),
    },
    "emerald": {
        "bg": RGBColor(6, 78, 59),
        "card": RGBColor(4, 120, 87),
        "border": RGBColor(110, 231, 183),
        "accent": RGBColor(167, 243, 208),
        "gold": RGBColor(253, 224, 71),
        "title": RGBColor(255, 255, 255),
        "text": RGBColor(236, 253, 245),
        "muted": RGBColor(167, 243, 208),
    },
    "light": {
        "bg": RGBColor(241, 245, 249),
        "card": RGBColor(255, 255, 255),
        "border": RGBColor(37, 99, 235),
        "accent": RGBColor(29, 78, 216),
        "gold": RGBColor(180, 83, 9),
        "title": RGBColor(15, 23, 42),
        "text": RGBColor(30, 41, 59),
        "muted": RGBColor(100, 116, 139),
    },
}


def _set_bg(slide, color: RGBColor):
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = color


def _fetch_topic_image(query: str, out_dir: str) -> str | None:
    if not query:
        return None
    headers = {"User-Agent": "EduDeckAI/2.0 (Educational Presentation Builder)"}
    try:
        # 1-manba: Wikimedia Commons API (bepul, kalitsiz, yuqori sifatli rasmlar)
        search_url = "https://commons.wikimedia.org/w/api.php"
        params = {
            "action": "query",
            "format": "json",
            "generator": "search",
            "gsrsearch": f"filetype:bitmap {query}",
            "gsrnamespace": 6,
            "gsrlimit": 5,
            "prop": "imageinfo",
            "iiprop": "url",
            "iiurlwidth": 800,
        }
        resp = requests.get(search_url, params=params, headers=headers, timeout=8)
        if resp.status_code == 200:
            pages = resp.json().get("query", {}).get("pages", {})
            for page in pages.values():
                info = page.get("imageinfo", [{}])[0]
                img_url = info.get("thumburl") or info.get("url")
                if img_url and any(img_url.lower().endswith(ext) for ext in (".jpg", ".jpeg", ".png")):
                    img_resp = requests.get(img_url, headers=headers, timeout=8)
                    if img_resp.status_code == 200 and len(img_resp.content) > 5000:
                        img = Image.open(io.BytesIO(img_resp.content)).convert("RGB")
                        img_path = os.path.join(out_dir, f"img_{uuid.uuid4().hex[:8]}.jpg")
                        img.save(img_path, "JPEG", quality=88)
                        return img_path
    except Exception:
        pass
    return None


def _build_title_slide(prs, data: dict, theme: dict):
    blank = prs.slide_layouts[6]
    slide = prs.slides.add_slide(blank)
    _set_bg(slide, theme["bg"])

    # Tashqi dekorativ ramka
    frame = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE, Inches(0.45), Inches(0.35), Inches(12.43), Inches(6.8)
    )
    frame.fill.background()
    frame.line.color.rgb = theme["border"]
    frame.line.width = Pt(2.2)

    # Ichki ingichka ramka
    inner_frame = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE, Inches(0.55), Inches(0.45), Inches(12.23), Inches(6.6)
    )
    inner_frame.fill.background()
    inner_frame.line.color.rgb = theme["muted"]
    inner_frame.line.width = Pt(0.75)

    # Yuqori qism: Vazirlik va Universitet
    header_box = slide.shapes.add_textbox(Inches(0.9), Inches(0.65), Inches(11.5), Inches(1.4))
    htf = header_box.text_frame
    htf.word_wrap = True

    p1 = htf.paragraphs[0]
    p1.alignment = PP_ALIGN.CENTER
    r1 = p1.add_run()
    r1.text = "O'ZBEKISTON RESPUBLIKASI OLIY TA'LIM, FAN VA INNOVATSIYALAR VAZIRLIGI"
    r1.font.size = Pt(14)
    r1.font.bold = True
    r1.font.color.rgb = theme["accent"]

    uni = data.get("university") or "Toshkent Axborot Texnologiyalari Universiteti"
    p2 = htf.add_paragraph()
    p2.alignment = PP_ALIGN.CENTER
    p2.space_before = Pt(6)
    r2 = p2.add_run()
    r2.text = uni.upper()
    r2.font.size = Pt(16)
    r2.font.bold = True
    r2.font.color.rgb = theme["title"]

    faculty = data.get("faculty") or ""
    if faculty:
        p3 = htf.add_paragraph()
        p3.alignment = PP_ALIGN.CENTER
        p3.space_before = Pt(4)
        r3 = p3.add_run()
        r3.text = faculty
        r3.font.size = Pt(14)
        r3.font.color.rgb = theme["muted"]

    # Ajratuvchi chiziq
    line1 = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE, Inches(2.5), Inches(2.15), Inches(8.33), Inches(0.03)
    )
    line1.fill.solid()
    line1.fill.fore_color.rgb = theme["border"]
    line1.line.fill.background()

    # Markaziy blok: TAQDIMOT va Mavzu
    center_card = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE, Inches(1.1), Inches(2.4), Inches(11.13), Inches(2.35)
    )
    center_card.fill.solid()
    center_card.fill.fore_color.rgb = theme["card"]
    center_card.line.color.rgb = theme["border"]
    center_card.line.width = Pt(1.5)

    title_box = slide.shapes.add_textbox(Inches(1.35), Inches(2.55), Inches(10.63), Inches(2.05))
    ttf = title_box.text_frame
    ttf.word_wrap = True
    ttf.vertical_anchor = MSO_ANCHOR.MIDDLE

    tp0 = ttf.paragraphs[0]
    tp0.alignment = PP_ALIGN.CENTER
    tr0 = tp0.add_run()
    tr0.text = "TAQDIMOT"
    tr0.font.size = Pt(15)
    tr0.font.bold = True
    tr0.font.color.rgb = theme["gold"]

    tp1 = ttf.add_paragraph()
    tp1.alignment = PP_ALIGN.CENTER
    tp1.space_before = Pt(8)
    tr1 = tp1.add_run()
    tr1.text = f"Mavzu: {data.get('title', '')}"
    tr1.font.size = Pt(28)
    tr1.font.bold = True
    tr1.font.color.rgb = theme["title"]

    # Pastki o'ng blok: Tayyorladi / Qabul qildi
    author = data.get("author") or "Talaba"
    teacher = data.get("teacher") or ""
    meta_box = slide.shapes.add_textbox(Inches(6.2), Inches(4.95), Inches(6.1), Inches(1.3))
    mtf = meta_box.text_frame
    mtf.word_wrap = True

    mp1 = mtf.paragraphs[0]
    mp1.alignment = PP_ALIGN.LEFT
    mr1 = mp1.add_run()
    mr1.text = f"Tayyorladi:  {author}"
    mr1.font.size = Pt(16)
    mr1.font.bold = True
    mr1.font.color.rgb = theme["text"]

    if teacher:
        mp2 = mtf.add_paragraph()
        mp2.space_before = Pt(6)
        mr2 = mp2.add_run()
        mr2.text = f"Qabul qildi:  {teacher}"
        mr2.font.size = Pt(16)
        mr2.font.color.rgb = theme["text"]

    # Eng pastki qator: Yil
    footer_box = slide.shapes.add_textbox(Inches(1.0), Inches(6.4), Inches(11.33), Inches(0.45))
    ftf = footer_box.text_frame
    fp = ftf.paragraphs[0]
    fp.alignment = PP_ALIGN.CENTER
    fr = fp.add_run()
    fr.text = "2026-yil"
    fr.font.size = Pt(14)
    fr.font.bold = True
    fr.font.color.rgb = theme["accent"]


def build_pptx(data: dict, theme_name: str = "navy", out_dir: str = "generated") -> str:
    os.makedirs(out_dir, exist_ok=True)
    theme = THEMES.get(theme_name, THEMES["navy"])
    temp_images = []

    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank_layout = prs.slide_layouts[6]

    # 1. Mukammal Titul varaq
    _build_title_slide(prs, data, theme)

    # 2. Mazmunli slaydlar (matn + rasm)
    slides = data.get("slides", [])
    total_slides = len(slides) + 1

    for idx, item in enumerate(slides, start=2):
        slide = prs.slides.add_slide(blank_layout)
        _set_bg(slide, theme["bg"])

        # Yuqori sarlavha paneli
        top_bar = slide.shapes.add_shape(
            MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.55), Inches(0.4), Inches(12.23), Inches(0.95)
        )
        top_bar.fill.solid()
        top_bar.fill.fore_color.rgb = theme["card"]
        top_bar.line.color.rgb = theme["border"]
        top_bar.line.width = Pt(1.2)

        h_box = slide.shapes.add_textbox(Inches(0.8), Inches(0.5), Inches(10.8), Inches(0.75))
        htf = h_box.text_frame
        htf.word_wrap = True
        hp = htf.paragraphs[0]
        hrun = hp.add_run()
        hrun.text = f"{idx - 1}. {item.get('heading', '')}"
        hrun.font.size = Pt(24)
        hrun.font.bold = True
        hrun.font.color.rgb = theme["accent"]

        # Slayd raqami nishoni
        num_box = slide.shapes.add_textbox(Inches(11.6), Inches(0.55), Inches(1.0), Inches(0.6))
        ntf = num_box.text_frame
        np0 = ntf.paragraphs[0]
        np0.alignment = PP_ALIGN.RIGHT
        nrun0 = np0.add_run()
        nrun0.text = f"{idx}/{total_slides}"
        nrun0.font.size = Pt(16)
        nrun0.font.bold = True
        nrun0.font.color.rgb = theme["gold"]

        # Mavzuga mos rasmni yuklash
        img_path = _fetch_topic_image(item.get("image_query", ""), out_dir)
        if img_path:
            temp_images.append(img_path)

        # Chap tomon: Asosiy ma'lumotlar kartasi
        text_width = Inches(7.75) if img_path else Inches(12.23)
        content_card = slide.shapes.add_shape(
            MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.55), Inches(1.55), text_width, Inches(4.95)
        )
        content_card.fill.solid()
        content_card.fill.fore_color.rgb = theme["card"]
        content_card.line.color.rgb = theme["muted"]
        content_card.line.width = Pt(0.8)

        b_box = slide.shapes.add_textbox(
            Inches(0.8), Inches(1.75), text_width - Inches(0.5), Inches(4.55)
        )
        btf = b_box.text_frame
        btf.word_wrap = True
        bullets = item.get("bullets", [])
        font_sz = Pt(16) if len(bullets) >= 5 else Pt(18)

        for i, b in enumerate(bullets):
            bp = btf.paragraphs[0] if i == 0 else btf.add_paragraph()
            bp.space_after = Pt(11)
            brun = bp.add_run()
            brun.text = f"▪  {b}"
            brun.font.size = font_sz
            brun.font.color.rgb = theme["text"]

        # O'ng tomon: Rasm ramkasi (agar rasm topilgan bo'lsa)
        if img_path and os.path.exists(img_path):
            img_frame = slide.shapes.add_shape(
                MSO_SHAPE.ROUNDED_RECTANGLE, Inches(8.5), Inches(1.55), Inches(4.28), Inches(4.95)
            )
            img_frame.fill.solid()
            img_frame.fill.fore_color.rgb = theme["card"]
            img_frame.line.color.rgb = theme["border"]
            img_frame.line.width = Pt(1.5)

            slide.shapes.add_picture(
                img_path, Inches(8.65), Inches(1.75), width=Inches(3.98), height=Inches(4.55)
            )

        # Pastki eslatma paneli
        note = item.get("note", "")
        if note:
            n_box = slide.shapes.add_textbox(Inches(0.65), Inches(6.65), Inches(12.0), Inches(0.5))
            ntf2 = n_box.text_frame
            ntf2.word_wrap = True
            np2 = ntf2.paragraphs[0]
            nrun2 = np2.add_run()
            nrun2.text = f"💡 {note}"
            nrun2.font.size = Pt(13)
            nrun2.font.italic = True
            nrun2.font.color.rgb = theme["accent"]

    file_path = os.path.join(out_dir, f"EduDeck_{uuid.uuid4().hex[:8]}.pptx")
    prs.save(file_path)

    for p in temp_images:
        if os.path.exists(p):
            try:
                os.remove(p)
            except Exception:
                pass

    return file_path