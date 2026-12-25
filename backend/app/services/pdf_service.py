"""PDF generation service.

Priority 1: LibreOffice headless conversion directly from the generated DOCX (pixel-perfect).
Priority 2: Template-mirrored ReportLab PDF using the REAL extracted UBDTCE logo images
            from `UBDTCE_MCA_Course_File_Blank_Template.docx` so PDFs always work and preserve
            institutional logos, headers, borders, tables, bar chart, and signature footer.
"""

from __future__ import annotations

import io
from pathlib import Path
import shutil
import subprocess
from typing import Any, Dict, List, Optional, Tuple
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    HRFlowable,
    Image as RLImage,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.core.config import settings
from app.services.chart_service import generate_result_analysis_chart
from app.services.docx_template_engine import (
    _compute_cie_and_weak_bright,
    _file_to_image_paths,
    extract_template_logos,
)
from app.services.ubdtce_sections import UBDTCE_SECTIONS


def find_libreoffice() -> Optional[str]:
    for cand in [
        settings.LIBREOFFICE_CMD,
        "soffice",
        "libreoffice",
        r"C:\Program Files\LibreOffice\program\soffice.exe",
        r"C:\Program Files (x86)\LibreOffice\program\soffice.exe",
    ]:
        if not cand:
            continue
        p = Path(cand)
        if p.exists():
            return str(p)
        resolved = shutil.which(cand)
        if resolved:
            return resolved
    return None


def convert_docx_via_libreoffice(docx_path: str, pdf_path: str) -> bool:
    soffice = find_libreoffice()
    if not soffice:
        return False
    out_dir = Path(pdf_path).parent
    out_dir.mkdir(parents=True, exist_ok=True)
    try:
        res = subprocess.run(
            [soffice, "--headless", "--convert-to", "pdf", "--outdir", str(out_dir), str(docx_path)],
            capture_output=True,
            text=True,
            timeout=90,
        )
        produced = out_dir / (Path(docx_path).stem + ".pdf")
        if res.returncode == 0 and produced.exists():
            if produced.resolve() != Path(pdf_path).resolve():
                shutil.move(str(produced), str(pdf_path))
            return True
    except Exception:
        return False
    return False


# ---------------------------------------------------------------------------
# ReportLab UBDTCE Template Mirror (uses EXACT original logos!)
# ---------------------------------------------------------------------------

def _rl_styles() -> Dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "college": ParagraphStyle("college", fontName="Times-Bold", fontSize=14, leading=17, alignment=TA_CENTER, textColor=colors.black),
        "subtitle": ParagraphStyle("subtitle", fontName="Times-Roman", fontSize=8.5, leading=11, alignment=TA_CENTER, textColor=colors.black),
        "dept": ParagraphStyle("dept", fontName="Times-Bold", fontSize=11, leading=14, alignment=TA_CENTER, textColor=colors.black),
        "sec_title": ParagraphStyle("sec_title", fontName="Times-Bold", fontSize=12.5, leading=15, alignment=TA_CENTER, spaceBefore=6, spaceAfter=6),
        "h2": ParagraphStyle("h2", fontName="Times-Bold", fontSize=10.5, leading=13, spaceBefore=8, spaceAfter=3),
        "body": ParagraphStyle("body", fontName="Times-Roman", fontSize=9.5, leading=12.5, alignment=TA_LEFT),
        "body_j": ParagraphStyle("body_j", fontName="Times-Roman", fontSize=9.5, leading=13, alignment=TA_JUSTIFY),
        "meta": ParagraphStyle("meta", fontName="Times-Bold", fontSize=9.5, leading=13),
        "cell": ParagraphStyle("cell", fontName="Times-Roman", fontSize=8, leading=10, alignment=TA_LEFT),
        "cell_c": ParagraphStyle("cell_c", fontName="Times-Roman", fontSize=8, leading=10, alignment=TA_CENTER),
        "cell_b": ParagraphStyle("cell_b", fontName="Times-Bold", fontSize=8, leading=10, alignment=TA_CENTER),
        "sig": ParagraphStyle("sig", fontName="Times-Roman", fontSize=9, leading=11, alignment=TA_CENTER),
    }


def _p(text: Any, style: ParagraphStyle) -> Paragraph:
    return Paragraph(escape("" if text is None else str(text)).replace("\n", "<br/>"), style)


def _header_block(logos: Dict[str, bytes], st: Dict[str, ParagraphStyle], dept: str) -> List[Any]:
    left_img = RLImage(io.BytesIO(logos["left"]), width=0.72 * inch, height=0.72 * inch) if "left" in logos else _p("", st["cell_c"])
    right_img = RLImage(io.BytesIO(logos["right"]), width=0.72 * inch, height=0.72 * inch) if "right" in logos else _p("", st["cell_c"])
    center = [
        _p("University B.D.T. College of Engineering", st["college"]),
        _p("Davangere-577004, Karnataka", st["college"]),
        _p("(A Constituent College of Visvesvaraya Technological University, Belagavi-590018)", st["subtitle"]),
    ]
    tbl = Table([[left_img, center, right_img]], colWidths=[0.95 * inch, 5.1 * inch, 0.95 * inch])
    tbl.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("LINEBELOW", (0, 0), (-1, 0), 1.0, colors.black),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 6),
        ("TOPPADDING", (0, 0), (-1, 0), 0),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
    ]))
    dept_tbl = Table([[_p(dept or "DEPARTMENT OF MASTER OF COMPUTER APPLICATIONS", st["dept"])]], colWidths=[7.0 * inch])
    dept_tbl.setStyle(TableStyle([
        ("LINEBELOW", (0, 0), (-1, 0), 0.75, colors.black),
        ("TOPPADDING", (0, 0), (-1, 0), 4),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 4),
    ]))
    return [tbl, dept_tbl, Spacer(1, 8)]


def _meta_block(data: Dict[str, Any], st: Dict[str, ParagraphStyle], extra_right: Optional[List[Tuple[str, str]]] = None) -> List[Any]:
    sem_sec = f"{data.get('semester', '')} {data.get('section', '')}".strip()
    left_lines = [
        f"Course Teacher : {data.get('faculty_name', '')}",
        f"Semester & Section : {sem_sec}",
        f"Course Code : {data.get('subject_code', '')}",
        f"Course Title : {data.get('subject_name', '')}",
    ]
    if extra_right:
        rows = []
        for i in range(max(len(left_lines), len(extra_right))):
            lv = _p(left_lines[i], st["meta"]) if i < len(left_lines) else _p("", st["meta"])
            rv = _p(f"{extra_right[i][0]}: {extra_right[i][1]}", st["meta"]) if i < len(extra_right) else _p("", st["meta"])
            rows.append([lv, rv])
        t = Table(rows, colWidths=[4.3 * inch, 2.7 * inch])
        t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 1), ("BOTTOMPADDING", (0, 0), (-1, -1), 1)]))
        return [t, Spacer(1, 8)]
    return [_p(line, st["meta"]) for line in left_lines] + [Spacer(1, 8)]


def _sig_block(st: Dict[str, ParagraphStyle]) -> List[Any]:
    t = Table(
        [[
            _p("Signature of the Faculty Member", st["sig"]),
            _p("Signature of the CIE Coordinator", st["sig"]),
            _p("Signature of the Chairman / HOD", st["sig"]),
        ]],
        colWidths=[2.33 * inch, 2.34 * inch, 2.33 * inch],
    )
    t.setStyle(TableStyle([("TOPPADDING", (0, 0), (-1, 0), 22), ("ALIGN", (0, 0), (-1, -1), "CENTER")]))
    return [t]


def _styled_table(rows: List[List[Any]], col_widths: List[float], header_rows: int = 1, repeat_rows: int = 1) -> Table:
    t = Table(rows, colWidths=col_widths, repeatRows=repeat_rows)
    t.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.6, colors.black),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("BACKGROUND", (0, 0), (-1, header_rows - 1), colors.HexColor("#F1F5F9")),
        ("TOPPADDING", (0, 0), (-1, -1), 3.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]))
    return t


def _render_section_story(section_no: int, data: Dict[str, Any], logos: Dict[str, bytes], st: Dict[str, ParagraphStyle], temp_dir: Path) -> List[Any]:
    dept = data.get("department") or settings.DEFAULT_DEPARTMENT
    sec_data = data.get("sections_data") or {}
    syllabus = sec_data.get("syllabus") or {}
    materials = sec_data.get("materials") or {}
    timetable = sec_data.get("timetable") or {}
    lesson_plan = sec_data.get("lesson_plan") or {}
    students = sec_data.get("students") or []
    ia1_paper = sec_data.get("ia1_paper") or {}
    ia1_scheme = sec_data.get("ia1_scheme") or {}
    ia2_paper = sec_data.get("ia2_paper") or {}
    ia2_scheme = sec_data.get("ia2_scheme") or {}
    assignment1 = sec_data.get("assignment1") or {}
    assignment2 = sec_data.get("assignment2") or {}
    cocurricular = sec_data.get("cocurricular") or {}
    attendance = sec_data.get("attendance") or {}
    result_analysis = sec_data.get("result_analysis") or {}
    copo = sec_data.get("copo") or {}
    attachments = sec_data.get("attachments") or {}
    cie_marks_in = sec_data.get("cie_marks") or {}
    marks_map = ({r["usn"]: r for r in cie_marks_in if r.get("usn")} if isinstance(cie_marks_in, list) else cie_marks_in)
    computed_marks, bright, weak = _compute_cie_and_weak_bright(students, marks_map)
    cos = syllabus.get("course_outcomes") or copo.get("course_outcomes") or []
    matrix = copo.get("matrix") or {}

    story: List[Any] = _header_block(logos, st, dept)
    term = (data.get("term_type") or "ODD").upper()
    ay = data.get("academic_year") or ""
    sem = data.get("semester") or ""
    sec = data.get("section") or ""

    if section_no == 0:
        story.append(_p("COURSE FILE", ParagraphStyle("cf", fontName="Times-Bold", fontSize=16, alignment=TA_CENTER, spaceAfter=12, spaceBefore=6)))
        rows = [
            [_p("Faculty Name:", st["meta"]), _p(data.get("faculty_name", ""), st["body"])],
            [_p("Academic Year / Batch:", st["meta"]), _p(f"{ay} / Batch: {data['batch']}" if data.get("batch") else ay, st["body"])],
            [_p("Semester:", st["meta"]), _p(f"{term} ({sem}) {sec}".strip(), st["body"])],
            [_p("Subject :", st["meta"]), _p(data.get("subject_name", ""), st["body"])],
            [_p("Code :", st["meta"]), _p(data.get("subject_code", ""), st["body"])],
            [_p("Course Code:", st["meta"]), _p(data.get("sub_code") or data.get("subject_code", ""), st["body"])],
        ]
        story.append(_styled_table(rows, [2.1 * inch, 4.9 * inch], header_rows=0, repeat_rows=0))
        story.append(Spacer(1, 14))
        story.append(_p("Contents of the Course File", st["sec_title"]))
        idx_rows = [[_p("Sl.No.", st["cell_b"]), _p("Contents", st["cell_b"])]]
        for s in UBDTCE_SECTIONS[1:]:
            idx_rows.append([_p(f"{s['section_no']}.", st["cell_c"]), _p(s["title"], st["cell"])])
        story.append(_styled_table(idx_rows, [0.7 * inch, 6.3 * inch]))

    elif section_no == 1:
        story.append(_p("Institute: Vision and Mission", st["sec_title"]))
        story.append(_p("VISION OF THE INSTITUTE", st["h2"]))
        story.append(_p("To be a center of excellence in engineering education and research with an emphasis on regional and social needs.", st["body_j"]))
        story.append(Spacer(1, 10))
        story.append(_p("MISSION STATEMENT OF THE INSTITUTE", st["h2"]))
        story.append(_p("M1: TO impart quality technical education through practice based teaching learning process in the present and emerging technological scenario.", st["body_j"]))
        story.append(Spacer(1, 6))
        story.append(_p("M2: To inculcate employability skills, research culture, entrepreneurship, and human values.", st["body_j"]))
        story.extend(_sig_block(st))

    elif section_no == 2:
        story.append(_p("Department: Vision, Mission, PEOs, PSOs and POs", st["sec_title"]))
        box_rows = [
            [_p("VISION OF THE DEPARTMENT", st["cell_b"])],
            [_p("To serve as a catalyst for developing globally competent, pioneering computer professionals, researchers, inventors, and entrepreneurs, thereby achieving success and adding value to society.", st["body_j"])],
            [_p("MISSION OF THE DEPARTMENT", st["cell_b"])],
            [_p("M1: To facilitate comprehensive development of an individual by establishing a progressive environment that encourages critical thinking, dynamism, and invention, thereby transforming them into globally competitive professionals.\n\nM2: To provide adequate platforms to develop innovative abilities, practice ethical principles and cultivate as enduring learners.\n\nM3: To enable students to develop competencies necessary for proficiently practicing their professions in response to the evolving demands of society.", st["body_j"])],
        ]
        story.append(_styled_table(box_rows, [7.0 * inch], header_rows=0, repeat_rows=0))
        story.append(_p("PROGRAM EDUCATIONAL OBJECTIVES (PEOs)", st["h2"]))
        for peo in [
            "• To excel in identifying, comprehending, developing, analyzing, and resolving a diverse array of problems within the domain of Computer Applications.",
            "• To equip students with diverse computer abilities, including the analysis, design, and creation of innovative software solutions to fulfil industry requirements.",
            "• To inspire students to work toward lifelong learning, collaborate on projects, and become professional scientists in computing.",
        ]:
            story.append(_p(peo, st["body_j"]))
        story.append(_p("PROGRAM SPECIFIC OUTCOMES (PSOs)", st["h2"]))
        for pso in [
            "• Analyze, create, develop, and optimize solutions using advanced web technologies, C++, Unix and shell programming, database management systems, Java, and Dot Net platforms.",
            "• To solve technical problems, apply ideas from fundamental computer science fields such as data structures, database management systems, operating systems, computer architecture, and software engineering.",
        ]:
            story.append(_p(pso, st["body_j"]))
        story.extend(_sig_block(st))

    elif section_no == 3:
        story.append(_p("Calendar of Events: University, Institute, Department/Program", st["sec_title"]))
        cal_imgs = _file_to_image_paths(attachments["calendar_image"], temp_dir, "cal_pdf") if attachments.get("calendar_image") else []
        if cal_imgs:
            for ip in cal_imgs:
                story.append(RLImage(ip, width=6.7 * inch, height=7.6 * inch, kind="proportional"))
                story.append(Spacer(1, 6))
        else:
            story.append(Spacer(1, 40))
            story.append(_p("[Upload Scanned Copy / PDF of University, Institute & Department Calendar of Events]", st["cell_c"]))
            story.append(Spacer(1, 40))
        story.extend(_sig_block(st))

    elif section_no == 4:
        story.append(_p(f"Time-Table: Class Time Table & Individual Faculty Time-Table ({term} {ay})", st["sec_title"]))
        story.extend(_meta_block(data, st))
        days = ["MON", "TUE", "WED", "THU", "FRI", "SAT"]
        hdr = [_p(h, st["cell_b"]) for h in ["DAY", "10.00-11.00", "11.00-11.15", "11.15-12.15", "12.15-2.00", "2.00-3.00", "3.00-4.00", "4.00-5.00"]]
        grid_map = {(e.get("row"), e.get("col")): e.get("value", "") for e in (timetable.get("faculty_grid") or [])}
        rows = [hdr]
        for di, dname in enumerate(days, start=1):
            rows.append([
                _p(dname, st["cell_b"]),
                _p(grid_map.get((di, 1), ""), st["cell_c"]),
                _p("BREAK", st["cell_c"]),
                _p(grid_map.get((di, 3), ""), st["cell_c"]),
                _p("LUNCH", st["cell_c"]),
                _p(grid_map.get((di, 5), ""), st["cell_c"]),
                _p(grid_map.get((di, 6), ""), st["cell_c"]),
                _p(grid_map.get((di, 7), ""), st["cell_c"]),
            ])
        story.append(_p("Individual Faculty Time-Table", st["h2"]))
        story.append(_styled_table(rows, [0.75 * inch, 0.95 * inch, 0.72 * inch, 0.95 * inch, 0.72 * inch, 0.97 * inch, 0.97 * inch, 0.97 * inch]))
        story.extend(_sig_block(st))

    elif section_no == 5:
        story.append(_p("Course Syllabus", st["sec_title"]))
        story.extend(_meta_block(data, st))
        ltp = data.get("ltp", "3:0:0")
        info = [
            [_p(data.get("subject_name", "Course Title"), st["cell_b"]), "", "", ""],
            [_p("Course Code", st["cell_b"]), _p(data.get("subject_code", ""), st["cell_c"]), _p("CIE Marks", st["cell_b"]), _p(data.get("cie_marks_max", 50), st["cell_c"])],
            [_p("Teaching Hours/Week", st["cell_b"]), _p(ltp, st["cell_c"]), _p("SEE Marks", st["cell_b"]), _p(data.get("see_marks_max", 50), st["cell_c"])],
            [_p("Total Hours of Pedagogy", st["cell_b"]), _p(data.get("total_hours", 40), st["cell_c"]), _p("Total Marks", st["cell_b"]), _p(int(data.get("cie_marks_max", 50) or 50) + int(data.get("see_marks_max", 50) or 50), st["cell_c"])],
            [_p("Credits", st["cell_b"]), _p(data.get("credits", 3), st["cell_c"]), _p("Exam Hours", st["cell_b"]), _p(str(data.get("exam_hours", 3)).zfill(2), st["cell_c"])],
        ]
        itbl = Table(info, colWidths=[1.8 * inch, 1.7 * inch, 1.8 * inch, 1.7 * inch])
        itbl.setStyle(TableStyle([
            ("GRID", (0, 0), (-1, -1), 0.6, colors.black),
            ("SPAN", (0, 0), (3, 0)),
            ("BACKGROUND", (0, 0), (3, 0), colors.HexColor("#F1F5F9")),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ]))
        story.append(itbl)
        story.append(Spacer(1, 6))
        if syllabus.get("objectives"):
            story.append(_p("Course Learning Objectives:", st["h2"]))
            for o in syllabus["objectives"]:
                story.append(_p(f"• {o}", st["body"]))
        for m in (syllabus.get("modules") or []):
            story.append(_p(f"Module-{m.get('module_number')}: {m.get('module_name', '')}", st["h2"]))
            raw = m.get("raw_content") or "; ".join(t if isinstance(t, str) else t.get("title", "") for t in (m.get("topics") or []))
            story.append(_p(raw, st["body_j"]))
        if syllabus.get("textbooks"):
            story.append(_p("Suggested Learning Resources / Books:", st["h2"]))
            for i, b in enumerate(syllabus["textbooks"], 1):
                story.append(_p(f"{i}. {b}", st["body"]))
        if cos:
            story.append(_p("Course Outcomes:", st["h2"]))
            co_rows = [[_p("CO", st["cell_b"]), _p("Description", st["cell_b"]), _p("Bloom Level", st["cell_b"])]]
            for c in cos:
                co_rows.append([_p(c.get("code", ""), st["cell_c"]), _p(c.get("description", ""), st["cell"]), _p(c.get("blooms_level", ""), st["cell_c"])])
            story.append(_styled_table(co_rows, [0.8 * inch, 5.1 * inch, 1.1 * inch]))
        story.extend(_sig_block(st))

    elif section_no == 6:
        story.append(_p("Course Material / Class notes, References, PPTs, Videos, NPTEL / SWAYAM & Web links", st["sec_title"]))
        story.extend(_meta_block(data, st))
        tb = materials.get("textbooks") or syllabus.get("textbooks") or []
        wl = materials.get("video_links") or syllabus.get("web_links") or []
        rows = [
            [_p("1. Lecture Notes\n2. PPTs\n3. Handouts\n4. Reference Materials\n5. Web links", st["cell_b"]), _p(materials.get("resources_summary", "Maintained digitally & in department repository"), st["cell"])],
            [_p("Text Books", st["cell_b"]), _p("\n".join(f"• {b}" for b in tb), st["cell"])],
            [_p("Video / NPTEL / Web Links", st["cell_b"]), _p("\n".join(f"• {w}" for w in wl), st["cell"])],
        ]
        story.append(_styled_table(rows, [2.0 * inch, 5.0 * inch], header_rows=0, repeat_rows=0))
        story.extend(_sig_block(st))

    elif section_no == 7:
        story.append(_p("COURSE LESSON PLAN & WORK DIARY", st["sec_title"]))
        story.extend(_meta_block(data, st, [("Academic Year", f"{ay} : {term}"), ("Sem Start / End", f"{data.get('sem_start_date', '')} to {data.get('sem_end_date', '')}"), ("Credits / Hours", f"{data.get('credits', 3)} / {data.get('total_hours', 40)} hrs")]))
        lp_rows = [[_p(h, st["cell_b"]) for h in ["Sl", "Week", "Date of Plan", "Mod", "Topic(s) Covered", "Methodology", "Exec Date", "CO", "RBT"]]]
        for i, r in enumerate(lesson_plan.get("entries") or [], 1):
            lp_rows.append([
                _p(i, st["cell_c"]),
                _p(r.get("week_no", ""), st["cell_c"]),
                _p(r.get("planned_date", ""), st["cell_c"]),
                _p(r.get("module_no", ""), st["cell_c"]),
                _p(r.get("topic", ""), st["cell"]),
                _p(r.get("methodology", ""), st["cell"]),
                _p(r.get("execution_date", ""), st["cell_c"]),
                _p(r.get("co", ""), st["cell_c"]),
                _p(r.get("rbt_level", ""), st["cell_c"]),
            ])
        story.append(_styled_table(lp_rows, [0.32 * inch, 0.56 * inch, 0.72 * inch, 0.36 * inch, 2.24 * inch, 1.0 * inch, 0.72 * inch, 0.52 * inch, 0.56 * inch]))
        if lesson_plan.get("cca_activities"):
            story.append(_p("Continuous Comprehensive Assessments (CCAs)", st["h2"]))
            cca_r = [[_p(h, st["cell_b"]) for h in ["Sl", "Activity", "Target Date", "Description", "COs", "Marks"]]]
            for i, a in enumerate(lesson_plan["cca_activities"], 1):
                cca_r.append([_p(i, st["cell_c"]), _p(a.get("activity", ""), st["cell"]), _p(a.get("target_date", ""), st["cell_c"]), _p(a.get("description", ""), st["cell"]), _p(a.get("cos", ""), st["cell_c"]), _p(a.get("marks", ""), st["cell_c"])])
            story.append(_styled_table(cca_r, [0.35 * inch, 1.15 * inch, 0.9 * inch, 2.7 * inch, 0.8 * inch, 1.1 * inch]))
        story.extend(_sig_block(st))

    elif section_no == 8:
        story.append(_p("Students List (Semester wise)", st["sec_title"]))
        story.extend(_meta_block(data, st))
        rows = [[_p("Sl.No", st["cell_b"]), _p("USN", st["cell_b"]), _p("Student Name", st["cell_b"])]]
        for i, s in enumerate(students, 1):
            rows.append([_p(i, st["cell_c"]), _p(s.get("usn", ""), st["cell"]), _p(s.get("name", ""), st["cell"])])
        story.append(_styled_table(rows, [0.7 * inch, 1.9 * inch, 4.4 * inch]))
        story.extend(_sig_block(st))

    elif section_no == 9:
        story.append(_p("CIE Question Papers and Scheme of Evaluation", st["sec_title"]))
        for label, p_cfg, s_cfg in [("1st", ia1_paper, ia1_scheme), ("2nd", ia2_paper, ia2_scheme)]:
            story.append(_p(f"{label} INTERNAL ASSESSMENT TEST: {term} SEMESTER {ay}", st["h2"]))
            story.extend(_meta_block(data, st, [("Date", p_cfg.get("date", "")), ("Time", f"{p_cfg.get('start_time', '')} - {p_cfg.get('end_time', '')}"), ("Max Marks", p_cfg.get("max_marks", 25))]))
            q_rows = [[_p(h, st["cell_b"]) for h in ["Q.No", "Question", "Marks", "CO", "Level"]]]
            for i, q in enumerate((p_cfg.get("questions") or [])[:6], 1):
                q_rows.append([_p(i, st["cell_c"]), _p(q.get("question", ""), st["cell"]), _p(q.get("marks", ""), st["cell_c"]), _p(q.get("co", ""), st["cell_c"]), _p(q.get("level", ""), st["cell_c"])])
            story.append(_styled_table(q_rows, [0.5 * inch, 4.6 * inch, 0.65 * inch, 0.65 * inch, 0.6 * inch]))
            story.append(Spacer(1, 8))
            story.append(_p(f"{label} IA — Scheme of Evaluation", st["h2"]))
            sc_rows = [[_p(h, st["cell_b"]) for h in ["Q.No", "Question & Key Evaluation Points", "Marks Split", "Total"]]]
            for i, it in enumerate((s_cfg.get("items") or [])[:6], 1):
                sc_rows.append([_p(i, st["cell_c"]), _p(it.get("evaluation_points", ""), st["cell"]), _p(it.get("split_marks", ""), st["cell_c"]), _p(it.get("total_marks", ""), st["cell_c"])])
            story.append(_styled_table(sc_rows, [0.5 * inch, 4.6 * inch, 1.15 * inch, 0.75 * inch]))
            story.append(Spacer(1, 10))
        story.extend(_sig_block(st))

    elif section_no == 10:
        story.append(_p("CIE Marks and Analysis", st["sec_title"]))
        story.extend(_meta_block(data, st))
        rows = [[_p(h, st["cell_b"]) for h in ["Sl", "USN", "Student Name", "IA-1", "IA-2", "Avg", "Assign", "Proj", "Total", "CIA"]]]
        for i, r in enumerate(computed_marks, 1):
            rows.append([
                _p(i, st["cell_c"]),
                _p(r["usn"], st["cell"]),
                _p(r["name"], st["cell"]),
                _p("" if r["ia1"] is None else f"{r['ia1']:g}", st["cell_c"]),
                _p("" if r["ia2"] is None else f"{r['ia2']:g}", st["cell_c"]),
                _p("" if r["ia_avg"] is None else f"{r['ia_avg']:g}", st["cell_c"]),
                _p("" if r["assignment"] is None else f"{r['assignment']:g}", st["cell_c"]),
                _p("" if r["project_work"] is None else f"{r['project_work']:g}", st["cell_c"]),
                _p("" if r["cca_total"] is None else f"{r['cca_total']:g}", st["cell_c"]),
                _p("" if r["total_cia"] is None else f"{r['total_cia']:g}", st["cell_c"]),
            ])
        story.append(_styled_table(rows, [0.35 * inch, 1.05 * inch, 1.85 * inch, 0.5 * inch, 0.5 * inch, 0.5 * inch, 0.58 * inch, 0.55 * inch, 0.55 * inch, 0.57 * inch]))
        story.extend(_sig_block(st))

    elif section_no == 11:
        story.append(_p("Identification of Weak students and Bright students & Measures taken", st["sec_title"]))
        story.extend(_meta_block(data, st))
        story.append(_p("1. Identification of Weak Students (Scored < 40% / Absent)", st["h2"]))
        if weak:
            w_rows = [[_p(h, st["cell_b"]) for h in ["Sl", "USN", "Student Name", "Total CIA (50)", "%"]]]
            for i, r in enumerate(weak, 1):
                w_rows.append([_p(i, st["cell_c"]), _p(r["usn"], st["cell"]), _p(r["name"], st["cell"]), _p("" if r["total_cia"] is None else f"{r['total_cia']:g}", st["cell_c"]), _p("" if r["percentage"] is None else f"{r['percentage']:g}%", st["cell_c"])])
            story.append(_styled_table(w_rows, [0.5 * inch, 1.4 * inch, 3.0 * inch, 1.1 * inch, 1.0 * inch]))
        else:
            story.append(_p("No students scored below 40% based on entered CIE marks.", st["body"]))
        story.append(_p("2. Identification of Bright Students (Top Performers: ≥ 95% / Total CIA ≥ 48/50)", st["h2"]))
        if bright:
            b_rows = [[_p(h, st["cell_b"]) for h in ["Sl", "USN", "Student Name", "IA-1", "IA-2", "Avg", "Assign", "Proj", "CIA", "%"]]]
            for i, r in enumerate(bright, 1):
                b_rows.append([
                    _p(i, st["cell_c"]), _p(r["usn"], st["cell"]), _p(r["name"], st["cell"]),
                    _p("" if r["ia1"] is None else f"{r['ia1']:g}", st["cell_c"]),
                    _p("" if r["ia2"] is None else f"{r['ia2']:g}", st["cell_c"]),
                    _p("" if r["ia_avg"] is None else f"{r['ia_avg']:g}", st["cell_c"]),
                    _p("" if r["assignment"] is None else f"{r['assignment']:g}", st["cell_c"]),
                    _p("" if r["project_work"] is None else f"{r['project_work']:g}", st["cell_c"]),
                    _p("" if r["total_cia"] is None else f"{r['total_cia']:g}", st["cell_c"]),
                    _p("" if r["percentage"] is None else f"{r['percentage']:g}%", st["cell_c"]),
                ])
            story.append(_styled_table(b_rows, [0.35 * inch, 1.05 * inch, 1.85 * inch, 0.5 * inch, 0.5 * inch, 0.5 * inch, 0.55 * inch, 0.55 * inch, 0.55 * inch, 0.6 * inch]))
        story.extend(_sig_block(st))

    elif section_no == 12:
        story.append(_p("Assignment Questions / Quiz / Seminar Topics / Mini-Project", st["sec_title"]))
        story.extend(_meta_block(data, st))
        for title_a, acfg in [("I ASSIGNMENT QUESTIONS", assignment1), ("II ASSIGNMENT QUESTIONS", assignment2)]:
            story.append(_p(f"{title_a}: {term} SEMESTER ({ay})", st["h2"]))
            rows = [[_p(h, st["cell_b"]) for h in ["Q.No", "Question", "Marks", "Assigned", "Submission", "CO", "Level"]]]
            for i, q in enumerate(acfg.get("questions") or [], 1):
                rows.append([_p(i, st["cell_c"]), _p(q.get("question", ""), st["cell"]), _p(q.get("marks", ""), st["cell_c"]), _p(q.get("assigned_date", ""), st["cell_c"]), _p(q.get("submission_date", ""), st["cell_c"]), _p(q.get("co", ""), st["cell_c"]), _p(q.get("level", ""), st["cell_c"])])
            story.append(_styled_table(rows, [0.45 * inch, 3.05 * inch, 0.55 * inch, 0.85 * inch, 0.85 * inch, 0.62 * inch, 0.63 * inch]))
            story.append(Spacer(1, 8))
        story.extend(_sig_block(st))

    elif section_no == 13:
        story.append(_p("Co-curricular activities related to Course and Measures taken to bridge the gap", st["sec_title"]))
        story.extend(_meta_block(data, st))
        if cocurricular.get("activities"):
            story.append(_p("Co-curricular Activities", st["h2"]))
            rows = [[_p(h, st["cell_b"]) for h in ["Sl", "Activity", "Description", "COs", "POs/PSOs"]]]
            for i, a in enumerate(cocurricular["activities"], 1):
                rows.append([_p(i, st["cell_c"]), _p(a.get("activity", ""), st["cell"]), _p(a.get("description", ""), st["cell"]), _p(a.get("cos", ""), st["cell_c"]), _p(a.get("pos", ""), st["cell_c"])])
            story.append(_styled_table(rows, [0.4 * inch, 1.45 * inch, 3.0 * inch, 0.95 * inch, 1.2 * inch]))
        if cocurricular.get("gaps"):
            story.append(_p("Curriculum Gap Analysis & Measures Taken", st["h2"]))
            rows = [[_p(h, st["cell_b"]) for h in ["Sl", "Identified Gap", "Action Taken", "COs", "POs/PSOs"]]]
            for i, g in enumerate(cocurricular["gaps"], 1):
                rows.append([_p(i, st["cell_c"]), _p(g.get("gap", ""), st["cell"]), _p(g.get("action", ""), st["cell"]), _p(g.get("cos", ""), st["cell_c"]), _p(g.get("pos", ""), st["cell_c"])])
            story.append(_styled_table(rows, [0.4 * inch, 1.45 * inch, 3.0 * inch, 0.95 * inch, 1.2 * inch]))
        story.extend(_sig_block(st))

    elif section_no == 14:
        story.append(_p("University Examination Question Papers / Model Question Papers", st["sec_title"]))
        story.extend(_meta_block(data, st))
        imgs = _file_to_image_paths(attachments["see_paper_image"], temp_dir, "see_pdf") if attachments.get("see_paper_image") else []
        if imgs:
            for ip in imgs:
                story.append(RLImage(ip, width=6.7 * inch, height=7.4 * inch, kind="proportional"))
                story.append(Spacer(1, 6))
        else:
            story.append(Spacer(1, 40))
            story.append(_p("[Upload University SEE Question Paper / Model Question Paper PDF or Image]", st["cell_c"]))
        story.extend(_sig_block(st))

    elif section_no == 15:
        story.append(_p("Student Attendance (i.e. Students Attendance Register)", st["sec_title"]))
        story.extend(_meta_block(data, st))
        cond = int(attendance.get("total_conducted") or 0)
        att_map = attendance.get("records") or {}
        rows = [[_p(h, st["cell_b"]) for h in ["Sl.No", "USN", "Student Name", f"Attended (/{cond})", "Percentage"]]]
        for i, s in enumerate(students, 1):
            usn = s.get("usn", "")
            val = att_map.get(usn)
            pct = f"{round((float(val) / cond) * 100)}%" if (val not in (None, "") and cond > 0) else ""
            rows.append([_p(i, st["cell_c"]), _p(usn, st["cell"]), _p(s.get("name", ""), st["cell"]), _p("" if val is None else val, st["cell_c"]), _p(pct, st["cell_c"])])
        story.append(_styled_table(rows, [0.55 * inch, 1.45 * inch, 2.8 * inch, 1.15 * inch, 1.05 * inch]))
        story.extend(_sig_block(st))

    elif section_no == 16:
        story.append(_p("Result Analysis: CIE and SEE", st["sec_title"]))
        story.extend(_meta_block(data, st))
        counts = {
            "FCD": int(result_analysis.get("fcd", 0) or 0),
            "FC": int(result_analysis.get("fc", 0) or 0),
            "SC": int(result_analysis.get("sc", 0) or 0),
            "Pass": int(result_analysis.get("pass_class", 0) or 0),
            "Fail": int(result_analysis.get("fail", 0) or 0),
        }
        appeared = int(result_analysis.get("appeared", sum(counts.values())) or 0)
        passed = int(result_analysis.get("passed", sum(v for k, v in counts.items() if k != "Fail")) or 0)
        pass_pct = round((passed / appeared) * 100.0, 1) if appeared > 0 else 0.0
        story.append(_p(f"Appeared: {appeared}   |   Passed: {passed}   |   Pass %: {pass_pct:.1f}%", st["meta"]))
        story.append(Spacer(1, 6))
        rows = [[_p(h, st["cell_b"]) for h in ["Class", "No. of Students", "% of Students"]]]
        for k in ["FCD", "FC", "SC", "Pass", "Fail"]:
            pct = round((counts[k] / appeared) * 100.0, 1) if appeared > 0 else 0.0
            rows.append([_p(k, st["cell_b"]), _p(counts[k], st["cell_c"]), _p(f"{pct:.1f}%", st["cell_c"])])
        story.append(_styled_table(rows, [2.0 * inch, 2.5 * inch, 2.5 * inch]))
        story.append(Spacer(1, 10))
        chart_path = temp_dir / "ra_chart_pdf.png"
        generate_result_analysis_chart(counts, str(chart_path))
        story.append(RLImage(str(chart_path), width=6.6 * inch, height=2.85 * inch))
        story.append(Spacer(1, 6))
        story.append(_p("Inference Drawn from Result Analysis:", st["h2"]))
        for idx_l, (lbl, key) in enumerate([
            ("No. of Students Secured FCD", "FCD"),
            ("No. of Students Secured FC", "FC"),
            ("No. of Students Secured SC", "SC"),
            ("No. of Students Secured Pass Class", "Pass"),
            ("No. of Students Failed", "Fail"),
        ], 1):
            story.append(_p(f"{idx_l}) {lbl} = {counts[key]}", st["body"]))
        story.extend(_sig_block(st))

    elif section_no == 17:
        story.append(_p("CO-PO, CO-PSO: Mapping and Attainment", st["sec_title"]))
        story.extend(_meta_block(data, st))
        if cos:
            co_rows = [[_p("CO", st["cell_b"]), _p("Description", st["cell_b"])]]
            for c in cos:
                co_rows.append([_p(c.get("code", ""), st["cell_c"]), _p(c.get("description", ""), st["cell"])])
            story.append(_styled_table(co_rows, [0.8 * inch, 6.2 * inch]))
            story.append(Spacer(1, 8))
        cols = ["PO1", "PO2", "PO3", "PO4", "PO5", "PO6", "PO7", "PO8", "PSO1", "PSO2"]
        m_rows = [[_p("COs", st["cell_b"])] + [_p(c, st["cell_b"]) for c in cols]]
        for i in range(5):
            ck = f"CO{i+1}"
            rm = matrix.get(ck) or {}
            m_rows.append([_p(ck, st["cell_b"])] + [_p(rm.get(c) if rm.get(c) not in (None, "", 0, "0") else "-", st["cell_c"]) for c in cols])
        avg_row = [_p("AVG", st["cell_b"])]
        for c in cols:
            vals = []
            for i in range(5):
                v = (matrix.get(f"CO{i+1}") or {}).get(c)
                try:
                    nv = float(v)
                    if nv > 0:
                        vals.append(nv)
                except Exception:
                    pass
            avg_row.append(_p(f"{round(sum(vals)/len(vals), 2):g}" if vals else "-", st["cell_b"]))
        m_rows.append(avg_row)
        story.append(_p("CO-PO & CO-PSO Correlation Matrix", st["h2"]))
        story.append(_styled_table(m_rows, [0.6 * inch] + [0.64 * inch] * 10))
        if copo.get("justifications"):
            story.append(_p("CO-PO and CO-PSO Justification", st["h2"]))
            jr = [[_p(h, st["cell_b"]) for h in ["CO", "PO/PSO", "Level", "Justification"]]]
            for j in copo["justifications"]:
                jr.append([_p(j.get("co", ""), st["cell_c"]), _p(j.get("po", ""), st["cell_c"]), _p(j.get("level", ""), st["cell_c"]), _p(j.get("justification", ""), st["cell"])])
            story.append(_styled_table(jr, [0.55 * inch, 0.8 * inch, 0.55 * inch, 5.1 * inch]))
        story.extend(_sig_block(st))

    elif section_no == 18:
        story.append(_p("Faculty Appraisal / Students Feedback Report", st["sec_title"]))
        story.extend(_meta_block(data, st))
        imgs = _file_to_image_paths(attachments["feedback_image"], temp_dir, "fb_pdf") if attachments.get("feedback_image") else []
        if imgs:
            for ip in imgs:
                story.append(RLImage(ip, width=6.7 * inch, height=7.4 * inch, kind="proportional"))
                story.append(Spacer(1, 6))
        else:
            story.append(Spacer(1, 40))
            story.append(_p("[Upload Faculty Appraisal / Students Feedback Report Image or PDF]", st["cell_c"]))
        story.extend(_sig_block(st))

    elif section_no == 19:
        story.append(_p("Sample CIE Books, Assignment note books, Lab Manual and Lab Records", st["sec_title"]))
        story.append(_p("(shall be maintained as per the Course, but need not be put in the Course File)", st["cell_c"]))
        story.append(Spacer(1, 8))
        story.extend(_meta_block(data, st))
        items = (sec_data.get("supporting_records") or {}).get("items") or [
            {"record": "Sample CIE Answer Books (Best / Average / Weak)", "maintained": "Maintained", "remarks": "Kept in department archive"},
            {"record": "Sample Assignment Note Books", "maintained": "Maintained", "remarks": "Kept per batch"},
            {"record": "Laboratory Manual", "maintained": "As Applicable", "remarks": "For lab-integrated courses"},
            {"record": "Sample Laboratory Records", "maintained": "As Applicable", "remarks": "For lab-integrated courses"},
        ]
        rows = [[_p(h, st["cell_b"]) for h in ["Sl.No", "Supporting Academic Record", "Status", "Remarks"]]]
        for i, it in enumerate(items, 1):
            rows.append([_p(i, st["cell_c"]), _p(it.get("record", ""), st["cell"]), _p(it.get("maintained", ""), st["cell_c"]), _p(it.get("remarks", ""), st["cell"])])
        story.append(_styled_table(rows, [0.55 * inch, 2.95 * inch, 1.2 * inch, 2.3 * inch]))
        story.extend(_sig_block(st))

    return story


def generate_pdf_from_course_file(
    course_file_data: Dict[str, Any],
    output_path: str,
    docx_path: Optional[str] = None,
    section_no: Optional[int] = None,
) -> Tuple[str, str]:
    """Generate a PDF (returns `(pdf_path, engine_used)`)."""
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    if docx_path and convert_docx_via_libreoffice(docx_path, output_path):
        return str(output_path), "libreoffice"

    logos = extract_template_logos()
    st = _rl_styles()
    temp_dir = Path(settings.TEMP_DIR) / f"pdf_render_{course_file_data.get('id', 'tmp')}"
    temp_dir.mkdir(parents=True, exist_ok=True)

    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=A4,
        leftMargin=0.63 * inch,
        rightMargin=0.63 * inch,
        topMargin=0.38 * inch,
        bottomMargin=0.45 * inch,
        title=f"UBDTCE Course File - {course_file_data.get('subject_code', '')}",
    )
    sections_to_render = [section_no] if section_no is not None else [s["section_no"] for s in UBDTCE_SECTIONS]
    story: List[Any] = []
    for idx, sno in enumerate(sections_to_render):
        if idx > 0:
            story.append(PageBreak())
        story.extend(_render_section_story(sno, course_file_data, logos, st, temp_dir))

    doc.build(story)
    return str(output_path), "reportlab_ubdtce_mirror"
