import os
from datetime import datetime
from docx import Document
from docx.shared import Pt, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn


def add_page_number(run):
    fldChar1 = OxmlElement('w:fldChar')
    fldChar1.set(qn('w:fldCharType'), 'begin')
    instrText = OxmlElement('w:instrText')
    instrText.set(qn('xml:space'), 'preserve')
    instrText.text = "PAGE"
    fldChar2 = OxmlElement('w:fldChar')
    fldChar2.set(qn('w:fldCharType'), 'separate')
    fldChar3 = OxmlElement('w:fldChar')
    fldChar3.set(qn('w:fldCharType'), 'end')
    r = run._r
    r.append(fldChar1)
    r.append(instrText)
    r.append(fldChar2)
    r.append(fldChar3)


def set_paragraph_style(p, font_size=14, bold=False, align=WD_ALIGN_PARAGRAPH.JUSTIFY, space_after=6, line_spacing=1.5, first_line_indent=1.25):
    p.alignment = align
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.line_spacing = line_spacing
    if first_line_indent is not None:
        p.paragraph_format.first_line_indent = Cm(first_line_indent)
    for run in p.runs:
        run.font.name = 'Times New Roman'
        run.font.size = Pt(font_size)
        run.bold = bold


LABELS = {
    "uz": {
        "referat": "REFERAT",
        "mustaqil": "MUSTAQIL ISH",
        "subject": "Fan",
        "topic": "Mavzu",
        "student": "Bajardi",
        "teacher": "Tekshirdi",
        "plan": "REJA:",
        "intro": "KIRISH",
        "conclusion": "XULOSA",
        "refs": "FOYDALANILGAN ADABIYOTLAR",
        "year": "yil"
    },
    "ru": {
        "referat": "РЕФЕРАТ",
        "mustaqil": "САМОСТОЯТЕЛЬНАЯ РАБОТА",
        "subject": "Дисциплина",
        "topic": "Тема",
        "student": "Выполнил(а)",
        "teacher": "Проверил(а)",
        "plan": "ПЛАН:",
        "intro": "ВВЕДЕНИЕ",
        "conclusion": "ЗАКЛЮЧЕНИЕ",
        "refs": "СПИСОК ИСПОЛЬЗОВАННОЙ ЛИТЕРАТУРЫ",
        "year": "год"
    },
    "en": {
        "referat": "TERM PAPER",
        "mustaqil": "INDEPENDENT WORK",
        "subject": "Subject",
        "topic": "Topic",
        "student": "Prepared by",
        "teacher": "Checked by",
        "plan": "OUTLINE:",
        "intro": "INTRODUCTION",
        "conclusion": "CONCLUSION",
        "refs": "REFERENCES",
        "year": "year"
    }
}


def build_academic_docx(data: dict, metadata: dict, output_path: str) -> str:
    doc = Document()
    lang = metadata.get("lang", "uz")
    lbl = LABELS.get(lang, LABELS["uz"])
    doc_type_key = metadata.get("doc_type", "referat")
    doc_type_title = lbl.get(doc_type_key, lbl["referat"])

    for section in doc.sections:
        section.top_margin = Cm(2)
        section.bottom_margin = Cm(2)
        section.left_margin = Cm(3)
        section.right_margin = Cm(1.5)
        section.different_first_page_header_footer = True

        footer = section.footer
        fp = footer.paragraphs[0]
        fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        frun = fp.add_run()
        frun.font.name = 'Times New Roman'
        frun.font.size = Pt(12)
        add_page_number(frun)

    ministry = metadata.get("ministry", "")
    university = metadata.get("university", "")
    faculty = metadata.get("faculty", "")
    subject = metadata.get("subject", "")
    topic = metadata.get("topic", data.get("title", ""))
    student = metadata.get("student", "")
    teacher = metadata.get("teacher", "")
    year = metadata.get("year", str(datetime.now().year))

    if ministry:
        p = doc.add_paragraph(ministry.upper())
        set_paragraph_style(p, 14, True, WD_ALIGN_PARAGRAPH.CENTER, 4, 1.15, None)
    if university:
        p = doc.add_paragraph(university.upper())
        set_paragraph_style(p, 14, True, WD_ALIGN_PARAGRAPH.CENTER, 4, 1.15, None)
    if faculty:
        p = doc.add_paragraph(faculty)
        set_paragraph_style(p, 14, False, WD_ALIGN_PARAGRAPH.CENTER, 24, 1.15, None)
    else:
        doc.add_paragraph()

    if subject:
        p = doc.add_paragraph(f"{lbl['subject']}: {subject}")
        set_paragraph_style(p, 14, True, WD_ALIGN_PARAGRAPH.CENTER, 24, 1.15, None)

    p_type = doc.add_paragraph(doc_type_title)
    set_paragraph_style(p_type, 24, True, WD_ALIGN_PARAGRAPH.CENTER, 18, 1.15, None)

    p_topic = doc.add_paragraph(f"{lbl['topic']}: «{topic}»")
    set_paragraph_style(p_topic, 16, True, WD_ALIGN_PARAGRAPH.CENTER, 48, 1.3, None)

    if student or teacher:
        info_lines = []
        if student:
            info_lines.append(f"{lbl['student']}: {student}")
        if teacher:
            info_lines.append(f"{lbl['teacher']}: {teacher}")
        p_info = doc.add_paragraph("\n".join(info_lines))
        p_info.paragraph_format.left_indent = Cm(7.5)
        set_paragraph_style(p_info, 14, False, WD_ALIGN_PARAGRAPH.LEFT, 48, 1.3, None)

    p_year = doc.add_paragraph(f"{year} {lbl['year']}")
    set_paragraph_style(p_year, 14, True, WD_ALIGN_PARAGRAPH.CENTER, 0, 1.15, None)

    doc.add_page_break()

    p_plan_h = doc.add_paragraph(lbl["plan"])
    set_paragraph_style(p_plan_h, 15, True, WD_ALIGN_PARAGRAPH.CENTER, 12, 1.5, None)

    p_plan_intro = doc.add_paragraph(f"1. {lbl['intro'].capitalize()}")
    set_paragraph_style(p_plan_intro, 14, False, WD_ALIGN_PARAGRAPH.LEFT, 4, 1.5, 1.25)

    chapters = data.get("chapters", [])
    for idx, ch in enumerate(chapters, start=2):
        p_item = doc.add_paragraph(f"{idx}. {ch.get('heading', '')}")
        set_paragraph_style(p_item, 14, False, WD_ALIGN_PARAGRAPH.LEFT, 4, 1.5, 1.25)

    p_plan_conc = doc.add_paragraph(f"{len(chapters) + 2}. {lbl['conclusion'].capitalize()}")
    set_paragraph_style(p_plan_conc, 14, False, WD_ALIGN_PARAGRAPH.LEFT, 4, 1.5, 1.25)

    p_plan_refs = doc.add_paragraph(f"{len(chapters) + 3}. {lbl['refs'].capitalize()}")
    set_paragraph_style(p_plan_refs, 14, False, WD_ALIGN_PARAGRAPH.LEFT, 18, 1.5, 1.25)

    p_intro_h = doc.add_paragraph(lbl["intro"])
    set_paragraph_style(p_intro_h, 15, True, WD_ALIGN_PARAGRAPH.CENTER, 10, 1.5, None)

    for para in data.get("introduction", "").split("\n"):
        if para.strip():
            p = doc.add_paragraph(para.strip())
            set_paragraph_style(p, 14, False, WD_ALIGN_PARAGRAPH.JUSTIFY, 6, 1.5, 1.25)

    for idx, ch in enumerate(chapters, start=1):
        p_ch_h = doc.add_paragraph(f"{idx}-BOB. {ch.get('heading', '').upper()}")
        p_ch_h.paragraph_format.space_before = Pt(14)
        set_paragraph_style(p_ch_h, 15, True, WD_ALIGN_PARAGRAPH.CENTER, 10, 1.5, None)

        for para in ch.get("content", "").split("\n"):
            if para.strip():
                p = doc.add_paragraph(para.strip())
                set_paragraph_style(p, 14, False, WD_ALIGN_PARAGRAPH.JUSTIFY, 6, 1.5, 1.25)

    p_conc_h = doc.add_paragraph(lbl["conclusion"])
    p_conc_h.paragraph_format.space_before = Pt(14)
    set_paragraph_style(p_conc_h, 15, True, WD_ALIGN_PARAGRAPH.CENTER, 10, 1.5, None)

    for para in data.get("conclusion", "").split("\n"):
        if para.strip():
            p = doc.add_paragraph(para.strip())
            set_paragraph_style(p, 14, False, WD_ALIGN_PARAGRAPH.JUSTIFY, 6, 1.5, 1.25)

    doc.add_page_break()
    p_refs_h = doc.add_paragraph(lbl["refs"])
    set_paragraph_style(p_refs_h, 15, True, WD_ALIGN_PARAGRAPH.CENTER, 12, 1.5, None)

    for idx, ref in enumerate(data.get("references", []), start=1):
        p_ref = doc.add_paragraph(f"{idx}. {ref}")
        set_paragraph_style(p_ref, 14, False, WD_ALIGN_PARAGRAPH.LEFT, 6, 1.5, 1.25)

    doc.save(output_path)
    return output_path