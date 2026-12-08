import os
import uuid
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN

THEMES = {
    "navy": {
        "bg": RGBColor(15, 23, 42),
        "card": RGBColor(30, 41, 59),
        "accent": RGBColor(56, 189, 248),
        "title": RGBColor(255, 255, 255),
        "text": RGBColor(226, 232, 240),
    },
    "emerald": {
        "bg": RGBColor(6, 78, 59),
        "card": RGBColor(4, 120, 87),
        "accent": RGBColor(167, 243, 208),
        "title": RGBColor(255, 255, 255),
        "text": RGBColor(236, 253, 245),
    },
    "light": {
        "bg": RGBColor(248, 250, 252),
        "card": RGBColor(255, 255, 255),
        "accent": RGBColor(37, 99, 235),
        "title": RGBColor(15, 23, 42),
        "text": RGBColor(51, 65, 85),
    },
}

def _set_bg(slide, color: RGBColor):
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = color

def build_pptx(data: dict, theme_name: str = "navy", out_dir: str = "generated") -> str:
    os.makedirs(out_dir, exist_ok=True)
    theme = THEMES.get(theme_name, THEMES["navy"])

    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank_layout = prs.slide_layouts[6]

    # 1-slayd: Muqova
    cover = prs.slides.add_slide(blank_layout)
    _set_bg(cover, theme["bg"])

    title_box = cover.shapes.add_textbox(Inches(1.0), Inches(2.1), Inches(11.3), Inches(1.8))
    tf = title_box.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    run = p.add_run()
    run.text = data.get("title", "Taqdimot")
    run.font.size = Pt(42)
    run.font.bold = True
    run.font.color.rgb = theme["title"]

    sub_box = cover.shapes.add_textbox(Inches(1.5), Inches(4.0), Inches(10.3), Inches(1.0))
    stf = sub_box.text_frame
    stf.word_wrap = True
    sp = stf.paragraphs[0]
    sp.alignment = PP_ALIGN.CENTER
    srun = sp.add_run()
    srun.text = data.get("subtitle", "")
    srun.font.size = Pt(22)
    srun.font.color.rgb = theme["accent"]

    author = data.get("author", "")
    if author:
        auth_box = cover.shapes.add_textbox(Inches(1.5), Inches(5.4), Inches(10.3), Inches(0.8))
        atf = auth_box.text_frame
        ap = atf.paragraphs[0]
        ap.alignment = PP_ALIGN.CENTER
        arun = ap.add_run()
        arun.text = f"Tayyorladi: {author}"
        arun.font.size = Pt(18)
        arun.font.color.rgb = theme["text"]

    # Asosiy slaydlar
    slides = data.get("slides", [])
    for idx, item in enumerate(slides, start=2):
        slide = prs.slides.add_slide(blank_layout)
        _set_bg(slide, theme["bg"])

        h_box = slide.shapes.add_textbox(Inches(0.8), Inches(0.6), Inches(11.7), Inches(1.0))
        htf = h_box.text_frame
        htf.word_wrap = True
        hp = htf.paragraphs[0]
        hrun = hp.add_run()
        hrun.text = f"{idx - 1}. {item.get('heading', '')}"
        hrun.font.size = Pt(30)
        hrun.font.bold = True
        hrun.font.color.rgb = theme["accent"]

        b_box = slide.shapes.add_textbox(Inches(1.0), Inches(1.8), Inches(11.3), Inches(4.5))
        btf = b_box.text_frame
        btf.word_wrap = True
        bullets = item.get("bullets", [])
        for i, b in enumerate(bullets):
            bp = btf.paragraphs[0] if i == 0 else btf.add_paragraph()
            bp.space_after = Pt(14)
            brun = bp.add_run()
            brun.text = f"•  {b}"
            brun.font.size = Pt(21)
            brun.font.color.rgb = theme["text"]

        note = item.get("note", "")
        if note:
            n_box = slide.shapes.add_textbox(Inches(1.0), Inches(6.5), Inches(11.3), Inches(0.6))
            ntf = n_box.text_frame
            ntf.word_wrap = True
            np = ntf.paragraphs[0]
            nrun = np.add_run()
            nrun.text = f"Eslatma: {note}"
            nrun.font.size = Pt(14)
            nrun.font.italic = True
            nrun.font.color.rgb = theme["accent"]

    file_path = os.path.join(out_dir, f"EduDeck_{uuid.uuid4().hex[:8]}.pptx")
    prs.save(file_path)
    return file_path