"""Original UBDTCE DOCX Template Engine.

Strictly preserves:
- Original college logos (byte-for-byte in word/media/image1.png, image2.png, image4.png)
- Original table borders, cell widths, shading, fonts, paragraph formatting & signatures
- Original page layout & section sequence across all 19 Course File sections

Supports:
1. Placeholder detection (<TAG>, {{tag}}, [Insert ...]) across body, tables, headers, footers.
2. Populating the full Course File (Cover + Sections 1..19) as a single merged DOCX.
3. Slicing and generating ANY individual section (0..19) as a standalone DOCX.
"""

from __future__ import annotations

from copy import deepcopy
from pathlib import Path
import re
from typing import Any, Dict, List, Optional, Tuple
import zipfile

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Inches, Pt, RGBColor
from docx.table import Table, _Cell

from app.core.config import settings
from app.services.chart_service import generate_result_analysis_chart
from app.services.ubdtce_sections import SECTION_MAP, UBDTCE_SECTIONS

PLACEHOLDER_REGEX = re.compile(r"<[^<>]{1,80}>|\{\{[^\{\}]{1,80}\}\}|\[Insert[^\]]{2,100}\]")
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".bmp", ".webp"}


def detect_placeholders(docx_path: str) -> Dict[str, Any]:
    """Scan a DOCX template and classify placeholders across paragraphs, tables, headers, and footers."""
    doc = Document(docx_path)
    text_ph: set[str] = set()
    table_ph: set[str] = set()
    header_ph: set[str] = set()
    footer_ph: set[str] = set()
    image_ph: set[str] = set()
    repeating_tables: List[Dict[str, Any]] = []

    for p in doc.paragraphs:
        for m in PLACEHOLDER_REGEX.findall(p.text):
            if m.lower().startswith("[insert"):
                image_ph.add(m)
            else:
                text_ph.add(m)

    for ti, tbl in enumerate(doc.tables):
        row_sigs = []
        for ri, row in enumerate(tbl.rows):
            row_found = set()
            for cell in row.cells:
                for m in PLACEHOLDER_REGEX.findall(cell.text):
                    if m.lower().startswith("[insert"):
                        image_ph.add(m)
                    else:
                        table_ph.add(m)
                        row_found.add(m)
            if row_found:
                row_sigs.append((ri, frozenset(row_found)))
        if len(row_sigs) >= 2:
            counts: Dict[frozenset, int] = {}
            for _, sig in row_sigs:
                counts[sig] = counts.get(sig, 0) + 1
            if any(c >= 2 for c in counts.values()):
                repeating_tables.append(
                    {
                        "table_index": ti,
                        "rows": len(tbl.rows),
                        "cols": len(tbl.columns),
                        "sample_placeholders": sorted(list(next(iter(counts.keys())))),
                    }
                )

    for sec in doc.sections:
        for p in sec.header.paragraphs:
            header_ph.update(PLACEHOLDER_REGEX.findall(p.text))
        for p in sec.footer.paragraphs:
            footer_ph.update(PLACEHOLDER_REGEX.findall(p.text))

    all_ph = sorted(text_ph | table_ph | header_ph | footer_ph | image_ph)
    return {
        "all_placeholders": all_ph,
        "text_placeholders": sorted(text_ph),
        "table_placeholders": sorted(table_ph),
        "header_placeholders": sorted(header_ph),
        "footer_placeholders": sorted(footer_ph),
        "image_placeholders": sorted(image_ph),
        "repeating_tables": repeating_tables,
        "summary": {
            "total_unique": len(all_ph),
            "paragraphs": len(doc.paragraphs),
            "tables": len(doc.tables),
            "repeating_tables": len(repeating_tables),
        },
    }


def extract_template_logos(docx_path: Optional[str] = None) -> Dict[str, bytes]:
    """Extract the original left/right UBDTCE logo images directly from the master DOCX."""
    src = Path(docx_path or settings.MASTER_TEMPLATE_PATH)
    logos: Dict[str, bytes] = {}
    if not src.exists():
        return logos
    with zipfile.ZipFile(src, "r") as z:
        for key, name in [("left", "word/media/image1.png"), ("right", "word/media/image2.png")]:
            if name in z.namelist():
                logos[key] = z.read(name)
        if "left" not in logos and "word/media/image4.png" in z.namelist():
            logos["left"] = z.read("word/media/image4.png")
    return logos


# ---------------------------------------------------------------------------
# Low-level XML helpers preserving exact run formatting and borders
# ---------------------------------------------------------------------------

def _replace_in_paragraph(paragraph, replacements: Dict[str, str]) -> None:
    """Replace placeholders inside a paragraph safely (single-pass, no infinite loops)."""
    runs = paragraph.runs
    if not runs:
        return
    full_text = "".join(r.text for r in runs)
    if not full_text:
        return

    for key, val in replacements.items():
        val_str = str(val)
        if not key or key not in full_text or key in val_str:
            continue
        # Bounded loop prevents any theoretical infinite loop
        for _ in range(25):
            runs = paragraph.runs
            joined = "".join(r.text for r in runs)
            start = joined.find(key)
            if start == -1:
                break
            end = start + len(key)
            pos = 0
            replaced_first = False
            for r in runs:
                rlen = len(r.text)
                r_start, r_end = pos, pos + rlen
                pos = r_end
                if r_end <= start or r_start >= end:
                    continue
                prefix = r.text[: max(0, start - r_start)]
                suffix = r.text[max(0, end - r_start) :] if r_end > end else ""
                if not replaced_first:
                    r.text = prefix + val_str + suffix
                    replaced_first = True
                else:
                    r.text = prefix + suffix
            full_text = "".join(r.text for r in paragraph.runs)


def _set_cell_text(cell: _Cell, text: str, *, bold: Optional[bool] = None, align: Optional[WD_ALIGN_PARAGRAPH] = None, size_pt: Optional[float] = None) -> None:
    """Update a cell's text while keeping its existing font/size/alignment/style."""
    text_str = "" if text is None else str(text)
    if not cell.paragraphs:
        p = cell.add_paragraph()
        run = p.add_run(text_str)
        run.font.name = "Times New Roman"
        if size_pt:
            run.font.size = Pt(size_pt)
        if bold is not None:
            run.bold = bold
        if align is not None:
            p.alignment = align
        return

    # Preserve first paragraph's first run properties
    p0 = cell.paragraphs[0]
    rpr_copy = None
    if p0.runs and p0.runs[0]._r.rPr is not None:
        rpr_copy = deepcopy(p0.runs[0]._r.rPr)

    # Remove extra paragraphs cleanly
    for extra in cell.paragraphs[1:]:
        extra._element.getparent().remove(extra._element)

    # Clear runs in first paragraph
    for r in list(p0.runs):
        p0._p.remove(r._r)

    lines = text_str.split("\n")
    for li, line in enumerate(lines):
        target_p = p0 if li == 0 else cell.add_paragraph()
        if align is not None:
            target_p.alignment = align
        run = target_p.add_run(line)
        if rpr_copy is not None:
            if run._r.rPr is not None:
                run._r.remove(run._r.rPr)
            run._r.insert(0, deepcopy(rpr_copy))
        else:
            run.font.name = "Times New Roman"
            run.font.size = Pt(size_pt or 10)
        if bold is not None:
            run.bold = bold
        if size_pt is not None:
            run.font.size = Pt(size_pt)


def _clone_and_populate_rows(table: Table, template_row_idx: int, num_header_rows: int, rows_data: List[List[str]], *, col_aligns: Optional[List[WD_ALIGN_PARAGRAPH]] = None, size_pt: Optional[float] = None) -> None:
    """Replace data rows starting at num_header_rows by cloning template_row_idx verbatim."""
    if not rows_data:
        return
    tbl_el = table._tbl
    proto_tr = deepcopy(table.rows[template_row_idx]._tr)

    # Remove existing data rows after header
    existing_trs = list(tbl_el.findall(qn("w:tr")))
    for tr in existing_trs[num_header_rows:]:
        tbl_el.remove(tr)

    for row_vals in rows_data:
        new_tr = deepcopy(proto_tr)
        tbl_el.append(new_tr)
        # Re-read cell wrappers for the newly appended row
        new_row_cells = table.rows[-1].cells
        seen_tcs = set()
        val_idx = 0
        for ci, cell in enumerate(new_row_cells):
            if id(cell._tc) in seen_tcs:
                continue
            seen_tcs.add(id(cell._tc))
            val = row_vals[val_idx] if val_idx < len(row_vals) else ""
            align = col_aligns[val_idx] if col_aligns and val_idx < len(col_aligns) else None
            _set_cell_text(cell, val, align=align, size_pt=size_pt)
            val_idx += 1


def _set_table_borders(table: Table, color: str = "000000", sz: str = "4") -> None:
    tblPr = table._tbl.tblPr
    existing = tblPr.find(qn("w:tblBorders"))
    if existing is not None:
        tblPr.remove(existing)
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'<w:top w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:left w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:bottom w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:right w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:insideH w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:insideV w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f"</w:tblBorders>"
    )
    tblPr.append(borders)


def _replace_paragraph_with_image(paragraph, image_path: str, width_inches: float = 6.2) -> bool:
    """Replace any drawing/placeholder text inside a paragraph with an embedded image."""
    p_path = Path(image_path)
    if not p_path.exists():
        return False
    # Handle PDF by rendering page 1 (or returning False for caller to handle multi-page)
    for child in list(paragraph._p):
        if child.tag != qn("w:pPr"):
            paragraph._p.remove(child)
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run()
    run.add_picture(str(p_path), width=Inches(width_inches))
    return True


def _file_to_image_paths(file_path: str, temp_dir: Path, prefix: str) -> List[str]:
    """Return PNG image paths from an uploaded image or PDF (renders each PDF page)."""
    p = Path(file_path)
    if not p.exists():
        return []
    ext = p.suffix.lower()
    if ext in IMAGE_EXTS:
        return [str(p)]
    if ext == ".pdf":
        import pymupdf

        temp_dir.mkdir(parents=True, exist_ok=True)
        out_paths: List[str] = []
        pdf = pymupdf.open(str(p))
        for pi, page in enumerate(pdf):
            if pi >= 6:  # safety cap for embedded pages
                break
            pix = page.get_pixmap(dpi=160)
            out_file = temp_dir / f"{prefix}_p{pi + 1}.png"
            pix.save(str(out_file))
            out_paths.append(str(out_file))
        pdf.close()
        return out_paths
    return []


def _insert_images_after_paragraph(anchor_p, image_paths: List[str], width_inches: float = 6.2) -> None:
    """Insert one or more image paragraphs right after anchor_p."""
    parent = anchor_p._p.getparent()
    insert_pos = list(parent).index(anchor_p._p)
    # Clear placeholder text
    anchor_p.text = ""
    for idx, img_path in enumerate(image_paths):
        if idx == 0:
            _replace_paragraph_with_image(anchor_p, img_path, width_inches=width_inches)
        else:
            new_p_el = OxmlElement("w:p")
            parent.insert(insert_pos + idx, new_p_el)
            from docx.text.paragraph import Paragraph

            new_p = Paragraph(new_p_el, anchor_p._parent)
            _replace_paragraph_with_image(new_p, img_path, width_inches=width_inches)


def _insert_styled_table_after(anchor_el, headers: List[str], rows: List[List[str]], col_widths_inches: Optional[List[float]] = None, heading: Optional[str] = None, intro: Optional[str] = None):
    """Create and insert a clean Times New Roman bordered table right after anchor_el."""
    parent = anchor_el.getparent()
    idx = list(parent).index(anchor_el) + 1

    if heading:
        hp = OxmlElement("w:p")
        pPr = OxmlElement("w:pPr")
        spacing = parse_xml(f'<w:spacing {nsdecls("w")} w:before="140" w:after="60"/>')
        pPr.append(spacing)
        hp.append(pPr)
        r = OxmlElement("w:r")
        rPr = parse_xml(
            f'<w:rPr {nsdecls("w")}><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman"/>'
            f'<w:b/><w:sz w:val="22"/><w:szCs w:val="22"/></w:rPr>'
        )
        r.append(rPr)
        t = OxmlElement("w:t")
        t.text = heading
        r.append(t)
        hp.append(r)
        parent.insert(idx, hp)
        idx += 1

    if intro:
        ip = OxmlElement("w:p")
        r = OxmlElement("w:r")
        rPr = parse_xml(
            f'<w:rPr {nsdecls("w")}><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman"/>'
            f'<w:sz w:val="20"/><w:szCs w:val="20"/></w:rPr>'
        )
        r.append(rPr)
        t = OxmlElement("w:t")
        t.text = intro
        r.append(t)
        ip.append(r)
        parent.insert(idx, ip)
        idx += 1

    doc_tmp = Document()
    tbl = doc_tmp.add_table(rows=1 + max(1, len(rows)), cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    _set_table_borders(tbl, "000000", "4")

    # Header row
    for ci, h in enumerate(headers):
        cell = tbl.rows[0].cells[ci]
        shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="F1F5F9"/>')
        cell._tc.get_or_add_tcPr().append(shading)
        cell.text = ""
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run(h)
        run.bold = True
        run.font.name = "Times New Roman"
        run.font.size = Pt(9.5)
        if col_widths_inches and ci < len(col_widths_inches):
            cell.width = Inches(col_widths_inches[ci])

    data_rows = rows if rows else [["" for _ in headers]]
    for ri, rdata in enumerate(data_rows):
        for ci in range(len(headers)):
            cell = tbl.rows[ri + 1].cells[ci]
            cell.text = ""
            p = cell.paragraphs[0]
            val = rdata[ci] if ci < len(rdata) else ""
            run = p.add_run(str(val))
            run.font.name = "Times New Roman"
            run.font.size = Pt(9)
            if ci == 0:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            if col_widths_inches and ci < len(col_widths_inches):
                cell.width = Inches(col_widths_inches[ci])

    tbl_el = tbl._tbl
    parent.insert(idx, tbl_el)
    return tbl_el


# ---------------------------------------------------------------------------
# Master Population Engine
# ---------------------------------------------------------------------------

def _build_global_replacements(data: Dict[str, Any]) -> Dict[str, str]:
    """Build single-entry master details map applied uniformly to ALL 19 sections."""
    faculty = data.get("faculty_name", "") or ""
    ay = data.get("academic_year", "") or ""
    term = (data.get("term_type", "ODD") or "ODD").upper()
    sem = data.get("semester", "") or ""
    sec = data.get("section", "") or ""
    sem_sec = f"{sem} {sec}".strip() if (sem or sec) else ""
    odd_sem_sec = f"{term} ({sem}) {sec}".strip() if (sem or sec) else term
    code = data.get("subject_code", "") or ""
    sub_code = data.get("sub_code", "") or code
    title = data.get("subject_name", "") or ""
    short = data.get("short_name", "") or ""
    ltp = data.get("ltp", "3:0:0") or "3:0:0"
    ltp_parts = [p.strip() for p in str(ltp).split(":")] + ["0", "0", "0"]
    credits = str(data.get("credits", 3) or 3)
    hours = str(data.get("total_hours", 40) or 40)
    cie_max = str(data.get("cie_marks_max", 50) or 50)
    see_max = str(data.get("see_marks_max", 50) or 50)
    total_max = str(int(data.get("cie_marks_max", 50) or 50) + int(data.get("see_marks_max", 50) or 50))
    exam_hrs = str(data.get("exam_hours", 3) or 3).zfill(2)
    course_type = data.get("course_type", "PCC") or "PCC"
    sem_start = data.get("sem_start_date", "") or ""
    sem_end = data.get("sem_end_date", "") or ""

    # Both <ANGLE> (native UBDTCE template) and {{mustache}} placeholders supported!
    repl = {
        "<FACULTY NAME>": faculty,
        "<ACADEMIC YEAR : ODD/EVEN>": f"{ay} : {term}" if ay else term,
        "<ACADEMIC YEAR>": ay,
        "<ODD/EVEN (SEM) SECTION>": odd_sem_sec,
        "<ODD/EVEN>": term,
        "<SEM & SECTION>": sem_sec,
        "<SEM>": sem,
        "<SEC>": sec,
        "<COURSE CODE>": code,
        "<SUB CODE>": sub_code,
        "<COURSE TITLE>": title,
        "<SUBJECT NAME>": title,
        "<SHORT>": short,
        "<L:P:SDA>": ltp,
        "<L:T:P>": ltp,
        "<L>": ltp_parts[0],
        "<P>": ltp_parts[2] if len(ltp_parts) > 2 else "0",
        "<T>": ltp_parts[1] if len(ltp_parts) > 1 else "0",
        "<Credits>": credits.zfill(2),
        "<03>": credits.zfill(2),
        "<40>": hours,
        "<50>": cie_max,
        "<100>": total_max,
        "<XX>": hours,
        "<PCC/PEC/OEC>": course_type,
        "<DD.MM.YYYY>": sem_start,
        # Mustache aliases for custom admin-uploaded templates
        "{{college_name}}": settings.DEFAULT_COLLEGE_NAME,
        "{{department}}": data.get("department") or settings.DEFAULT_DEPARTMENT,
        "{{faculty_name}}": faculty,
        "{{academic_year}}": ay,
        "{{semester}}": sem,
        "{{section}}": sec,
        "{{subject_code}}": code,
        "{{subject_name}}": title,
        "{{course_code}}": code,
        "{{credits}}": credits,
        "{{total_hours}}": hours,
        "{{cie_marks}}": cie_max,
        "{{see_marks}}": see_max,
        "{{exam_hours}}": exam_hrs,
    }
    return repl


def _compute_cie_and_weak_bright(students: List[Dict[str, Any]], marks_map: Dict[str, Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Compute IA average, Total CIA, Bright (>=95% / >=48/50), and Weak (<40% / Absent) lists."""
    computed = []
    bright = []
    weak = []
    for st in students:
        usn = str(st.get("usn", "")).strip()
        name = str(st.get("name", "")).strip()
        m = marks_map.get(usn, {})

        ia1 = m.get("ia1")
        ia2 = m.get("ia2")
        assign = m.get("assignment")
        proj = m.get("project_work")

        def _f(v):
            if v is None or str(v).strip() == "":
                return None
            try:
                return float(v)
            except (ValueError, TypeError):
                return None

        v_ia1, v_ia2, v_assign, v_proj = _f(ia1), _f(ia2), _f(assign), _f(proj)
        vals = [x for x in (v_ia1, v_ia2) if x is not None]
        ia_avg = round(sum(vals) / len(vals), 1) if vals else (0.0 if (m.get("ia1") == 0 or m.get("ia2") == 0) else None)
        cca_total = None
        if v_assign is not None or v_proj is not None:
            cca_total = round((v_assign or 0.0) + (v_proj or 0.0), 1)
        total_cia = None
        if ia_avg is not None or cca_total is not None:
            total_cia = round((ia_avg or 0.0) + (cca_total or 0.0), 1)
        pct = round((total_cia / 50.0) * 100.0, 1) if total_cia is not None else None

        row = {
            "usn": usn,
            "name": name,
            "ia1": v_ia1,
            "ia2": v_ia2,
            "ia_avg": ia_avg,
            "assignment": v_assign,
            "project_work": v_proj,
            "cca_total": cca_total,
            "total_cia": total_cia,
            "percentage": pct,
        }
        computed.append(row)
        if total_cia is not None:
            if total_cia >= 48 or (pct is not None and pct >= 95):
                bright.append(row)
            elif total_cia < 20 or (v_ia1 is None and v_ia2 is None):
                weak.append(row)
    return computed, bright, weak


def _populate_document(doc: Document, data: Dict[str, Any], temp_dir: Path) -> None:
    """Populate ALL 19 sections + Cover Page in-place inside the master UBDTCE template."""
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
    cie_marks_input = sec_data.get("cie_marks") or {}
    assignment1 = sec_data.get("assignment1") or {}
    assignment2 = sec_data.get("assignment2") or {}
    cocurricular = sec_data.get("cocurricular") or {}
    attendance = sec_data.get("attendance") or {}
    result_analysis = sec_data.get("result_analysis") or {}
    copo = sec_data.get("copo") or {}
    attachments = sec_data.get("attachments") or {}

    # Normalise marks_map keyed by USN
    marks_map: Dict[str, Dict[str, Any]] = {}
    if isinstance(cie_marks_input, list):
        for r in cie_marks_input:
            if r.get("usn"):
                marks_map[str(r["usn"]).strip()] = r
    elif isinstance(cie_marks_input, dict):
        marks_map = {str(k).strip(): v for k, v in cie_marks_input.items()}

    computed_marks, bright_students, weak_students = _compute_cie_and_weak_bright(students, marks_map)

    repl = _build_global_replacements(data)

    # 1. Global run-preserving replacement across paragraphs & tables (excluding headers logo tables)
    for p in doc.paragraphs:
        _replace_in_paragraph(p, repl)
    for ti, tbl in enumerate(doc.tables):
        # Preserve logo header tables untouched (2x3 tables with logos)
        if len(tbl.rows) == 2 and len(tbl.columns) == 3 and "University B.D.T." in tbl.rows[0].cells[1].text:
            # Allow department line update only if customized
            dept = data.get("department")
            if dept and len(tbl.rows) > 1 and "DEPARTMENT OF" in tbl.rows[1].cells[0].text.upper():
                pass  # preserve exact original formatting
            continue
        for row in tbl.rows:
            seen = set()
            for cell in row.cells:
                if id(cell._tc) in seen:
                    continue
                seen.add(id(cell._tc))
                for p in cell.paragraphs:
                    _replace_in_paragraph(p, repl)

    # Fix Table 18 specific row cells (sem start/end dates & credits/hours)
    if len(doc.tables) > 18:
        t18 = doc.tables[18]
        if data.get("sem_start_date"):
            _set_cell_text(t18.rows[1].cells[3], data["sem_start_date"])
        if data.get("sem_end_date"):
            _set_cell_text(t18.rows[2].cells[3], data["sem_end_date"])
        ltp_val = data.get("ltp", "3:0:0")
        hrs_val = str(data.get("total_hours", 40))
        _set_cell_text(t18.rows[4].cells[1], f"{ltp_val}  ({hrs_val} Hours)")
        _set_cell_text(t18.rows[6].cells[1], hrs_val)
        _set_cell_text(t18.rows[7].cells[1], str(data.get("credits", 3)).zfill(2))
        _set_cell_text(t18.rows[8].cells[1], ltp_val)
        _set_cell_text(t18.rows[8].cells[3], str(data.get("batch", "") or len(students) or ""))

    # Update Syllabus Semester line if present
    sem_txt = data.get("semester", "")
    for p in doc.paragraphs:
        if p.text.strip().startswith("Semester-") and sem_txt:
            _replace_in_paragraph(p, {"Semester- III": f"Semester- {sem_txt}", "Semester-III": f"Semester- {sem_txt}"})

    # 2. Section 3 — Calendar of Events image (replace Body[049] placeholder image if user uploaded one)
    cal_path = attachments.get("calendar_image")
    if cal_path:
        cal_imgs = _file_to_image_paths(cal_path, temp_dir, "calendar")
        if cal_imgs:
            for el in doc.element.body:
                blips = el.xpath('.//*[local-name()="blip"]/@*[local-name()="embed"]')
                if el.tag == qn("w:p") and "rId9" in blips:
                    from docx.text.paragraph import Paragraph

                    _insert_images_after_paragraph(Paragraph(el, doc), cal_imgs, width_inches=6.3)
                    break

    # 3. Section 4 — Class Timetable (T#07, T#08) & Individual Faculty Timetable (T#10, T#11)
    class_grid = timetable.get("class_grid") or []
    if class_grid and len(doc.tables) > 7:
        t7 = doc.tables[7]
        for entry in class_grid:
            r_i, c_i, txt = entry.get("row"), entry.get("col"), entry.get("value", "")
            if isinstance(r_i, int) and isinstance(c_i, int) and 1 <= r_i < len(t7.rows) and 2 <= c_i < len(t7.columns):
                _set_cell_text(t7.rows[r_i].cells[c_i], txt, align=WD_ALIGN_PARAGRAPH.CENTER, size_pt=8)

    class_subjects = timetable.get("class_subjects") or []
    if class_subjects and len(doc.tables) > 8:
        t8_rows = [
            [
                s.get("code", ""),
                s.get("name", ""),
                s.get("short", ""),
                str(s.get("l", "")),
                str(s.get("p", "")),
                str(s.get("t", "")),
                s.get("faculty_a", ""),
                s.get("faculty_b", ""),
                s.get("faculty_c", ""),
            ]
            for s in class_subjects
        ]
        _clone_and_populate_rows(doc.tables[8], template_row_idx=2, num_header_rows=2, rows_data=t8_rows, size_pt=8)

    fac_grid = timetable.get("faculty_grid") or []
    if fac_grid and len(doc.tables) > 10:
        t10 = doc.tables[10]
        for entry in fac_grid:
            r_i, c_i, txt = entry.get("row"), entry.get("col"), entry.get("value", "")
            if isinstance(r_i, int) and isinstance(c_i, int) and 1 <= r_i < len(t10.rows) and 1 <= c_i < len(t10.columns):
                _set_cell_text(t10.rows[r_i].cells[c_i], txt, align=WD_ALIGN_PARAGRAPH.CENTER, size_pt=8.5)

    fac_subjects = timetable.get("faculty_subjects") or []
    if not fac_subjects and data.get("subject_code"):
        ltp_parts = [p.strip() for p in str(data.get("ltp", "3:0:0")).split(":")] + ["0", "0", "0"]
        fac_subjects = [
            {
                "code": data.get("subject_code", ""),
                "name": data.get("subject_name", ""),
                "short": data.get("short_name", ""),
                "l": ltp_parts[0],
                "p": ltp_parts[2],
                "t": ltp_parts[1],
                "section": f"{data.get('semester', '')} {data.get('section', '')}".strip(),
            }
        ]
    if fac_subjects and len(doc.tables) > 11:
        t11_rows = [
            [
                s.get("code", ""),
                s.get("name", ""),
                s.get("short", ""),
                str(s.get("l", "")),
                str(s.get("p", "")),
                str(s.get("t", "")),
                s.get("section", ""),
            ]
            for s in fac_subjects
        ]
        _clone_and_populate_rows(doc.tables[11], template_row_idx=2, num_header_rows=2, rows_data=t11_rows, size_pt=8.5)

    # 4. Section 5 — Course Syllabus (T#13, T#14)
    objectives = syllabus.get("objectives") or []
    modules = syllabus.get("modules") or []
    textbooks = syllabus.get("textbooks") or []
    web_links = syllabus.get("web_links") or []
    cos = syllabus.get("course_outcomes") or copo.get("course_outcomes") or []
    matrix = copo.get("matrix") or {}

    if len(doc.tables) > 13:
        t13 = doc.tables[13]
        if objectives:
            obj_text = "Course Learning Objectives:\n" + "\n".join(f"• {o}" for o in objectives)
            _set_cell_text(t13.rows[5].cells[0], obj_text, size_pt=10)
        for mod_no in range(1, 6):
            mod = next((m for m in modules if int(m.get("module_number", 0)) == mod_no), None)
            if mod:
                m_hdr_row = 6 + (mod_no - 1) * 2
                m_body_row = m_hdr_row + 1
                m_name = mod.get("module_name", "").strip()
                m_topics = mod.get("topics") or []
                m_text = mod.get("raw_content", "").strip()
                if not m_text:
                    body_txt = "; ".join(t if isinstance(t, str) else t.get("title", "") for t in m_topics)
                    m_text = f"{m_name}: {body_txt}".strip(": ") if m_name else body_txt
                elif m_name and m_name.lower() not in m_text.lower()[:80]:
                    m_text = f"{m_name}: {m_text}"
                if m_body_row < len(t13.rows):
                    _set_cell_text(t13.rows[m_body_row].cells[0], m_text, size_pt=9.5)

    if len(doc.tables) > 14:
        t14 = doc.tables[14]
        if textbooks:
            tb_text = "Suggested Learning Resources:\nBooks:\n" + "\n".join(f"{i+1}. {tb}" for i, tb in enumerate(textbooks))
            _set_cell_text(t14.rows[1].cells[0], tb_text, size_pt=9.5)
        if web_links:
            wl_text = "\n".join(f"• {w}" for w in web_links)
            _set_cell_text(t14.rows[3].cells[0], wl_text, size_pt=9)
        for i in range(5):
            co = cos[i] if i < len(cos) else None
            if co and (6 + i) < len(t14.rows):
                _set_cell_text(t14.rows[6 + i].cells[3], co.get("description", ""), size_pt=9.5)
                _set_cell_text(t14.rows[6 + i].cells[11], co.get("blooms_level", f"L{i+1}"), align=WD_ALIGN_PARAGRAPH.CENTER, size_pt=9.5)
        # PO1..PO8 mini matrix inside syllabus table (rows 13..17)
        po_col_map = [("PO1", 4), ("PO2", 5), ("PO3", 6), ("PO4", 7), ("PO5", 8), ("PO6", 9), ("PO7", 10), ("PO8", 12)]
        for i in range(5):
            co_code = f"CO{i+1}"
            row_map = matrix.get(co_code) or {}
            if (13 + i) < len(t14.rows):
                for po_k, col_idx in po_col_map:
                    val = row_map.get(po_k)
                    txt = str(val) if val not in (None, "", 0, "0", "-") else ""
                    _set_cell_text(t14.rows[13 + i].cells[col_idx], txt, align=WD_ALIGN_PARAGRAPH.CENTER, size_pt=9)

    # 5. Section 6 — Course Materials (T#16)
    if len(doc.tables) > 16:
        t16 = doc.tables[16]
        notes_info = materials.get("resources_summary") or ""
        if notes_info:
            _set_cell_text(t16.rows[0].cells[1], notes_info, size_pt=9.5)
        mat_tb = materials.get("textbooks") or textbooks
        if mat_tb:
            _set_cell_text(t16.rows[1].cells[1], "\n".join(f"• {b}" for b in mat_tb), size_pt=9.5)
        mat_links = materials.get("video_links") or web_links
        if mat_links:
            _set_cell_text(t16.rows[2].cells[1], "\n".join(f"• {u}" for u in mat_links), size_pt=9.5)

    # 6. Section 7 — Lesson Plan & Work Diary (T#19, T#20, T#21 + Action plan + Books + Links + Test Dates)
    lp_rows = lesson_plan.get("entries") or []
    if lp_rows and len(doc.tables) > 19:
        t19_rows = [
            [
                str(r.get("sl_no", i + 1)),
                str(r.get("week_no", "")),
                str(r.get("planned_date", "")),
                str(r.get("module_no", "")),
                str(r.get("topic", "")),
                str(r.get("methodology", "Chalk & Board / PPT")),
                str(r.get("execution_date", "")),
                str(r.get("co", "")),
                str(r.get("rbt_level", "")),
                str(r.get("sign", "")),
            ]
            for i, r in enumerate(lp_rows)
        ]
        _clone_and_populate_rows(
            doc.tables[19],
            template_row_idx=1,
            num_header_rows=1,
            rows_data=t19_rows,
            col_aligns=[
                WD_ALIGN_PARAGRAPH.CENTER,
                WD_ALIGN_PARAGRAPH.CENTER,
                WD_ALIGN_PARAGRAPH.CENTER,
                WD_ALIGN_PARAGRAPH.CENTER,
                WD_ALIGN_PARAGRAPH.LEFT,
                WD_ALIGN_PARAGRAPH.LEFT,
                WD_ALIGN_PARAGRAPH.CENTER,
                WD_ALIGN_PARAGRAPH.CENTER,
                WD_ALIGN_PARAGRAPH.CENTER,
                WD_ALIGN_PARAGRAPH.CENTER,
            ],
            size_pt=8.5,
        )

    if len(doc.tables) > 20:
        t20 = doc.tables[20]
        if lesson_plan.get("test1_modules"):
            _set_cell_text(t20.rows[1].cells[1], lesson_plan["test1_modules"], size_pt=9)
        if lesson_plan.get("test2_modules"):
            _set_cell_text(t20.rows[1].cells[2], lesson_plan["test2_modules"], size_pt=9)
        if lesson_plan.get("test1_marks_split"):
            _set_cell_text(t20.rows[2].cells[1], lesson_plan["test1_marks_split"], size_pt=9)
        if lesson_plan.get("test2_marks_split"):
            _set_cell_text(t20.rows[2].cells[2], lesson_plan["test2_marks_split"], size_pt=9)

    cca_rows = lesson_plan.get("cca_activities") or []
    if cca_rows and len(doc.tables) > 21:
        t21_rows = [
            [
                str(i + 1),
                a.get("activity", ""),
                a.get("target_date", ""),
                a.get("description", ""),
                a.get("cos", ""),
                a.get("marks", ""),
            ]
            for i, a in enumerate(cca_rows)
        ]
        _clone_and_populate_rows(doc.tables[21], template_row_idx=1, num_header_rows=1, rows_data=t21_rows, size_pt=9)

    # Replace Lesson Plan Action Plan, Textbooks, Video Links & Test Schedule paragraphs
    action_points = lesson_plan.get("action_plan") or []
    lp_books = lesson_plan.get("textbooks") or textbooks
    lp_links = lesson_plan.get("web_links") or web_links
    t1_sched = data.get("test1_schedule") or lesson_plan.get("test1_schedule") or ""
    t2_sched = data.get("test2_schedule") or lesson_plan.get("test2_schedule") or ""
    book_idx = 0
    link_idx = 0
    for p in doc.paragraphs:
        txt = p.text.strip()
        if "<Action Plan Point 1" in txt and action_points:
            p.text = "\n".join(f"{chr(97+i)}) {ap}" for i, ap in enumerate(action_points))
            for r in p.runs:
                r.font.name = "Times New Roman"
                r.font.size = Pt(10)
        elif "<Enter Reference / Text Book Details>" in txt:
            if book_idx < len(lp_books):
                _replace_in_paragraph(p, {"<Enter Reference / Text Book Details>": lp_books[book_idx]})
            book_idx += 1
        elif "<Enter Web Link / Video Lecture URL>" in txt:
            if link_idx < len(lp_links):
                p.text = f"{lp_links[link_idx]}"
                for r in p.runs:
                    r.font.name = "Times New Roman"
                    r.font.size = Pt(9.5)
                    r.font.color.rgb = RGBColor(0x05, 0x63, 0xC1)
            link_idx += 1
        elif "Test-1:" in txt and "<DD.MM.YYYY to DD.MM.YYYY>" in txt and t1_sched:
            p.text = f"Test-1: {t1_sched}"
            for r in p.runs:
                r.font.name = "Times New Roman"
                r.font.size = Pt(10)
                r.bold = True
        elif "Test-2:" in txt and "<DD.MM.YYYY to DD.MM.YYYY>" in txt and t2_sched:
            p.text = f"Test-2: {t2_sched}"
            for r in p.runs:
                r.font.name = "Times New Roman"
                r.font.size = Pt(10)
                r.bold = True

    # 7. Section 8 — Students List (T#23)
    if students and len(doc.tables) > 23:
        st_rows = [[str(i + 1), s.get("usn", ""), s.get("name", "")] for i, s in enumerate(students)]
        _clone_and_populate_rows(
            doc.tables[23],
            template_row_idx=1,
            num_header_rows=1,
            rows_data=st_rows,
            col_aligns=[WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.LEFT, WD_ALIGN_PARAGRAPH.LEFT],
            size_pt=9.5,
        )

    # 8. Section 9 — CIE Papers & Schemes (T#25, T#27, T#29, T#31)
    def _fill_ia_paper(table_idx: int, paper: Dict[str, Any]):
        if len(doc.tables) <= table_idx:
            return
        tbl = doc.tables[table_idx]
        qs = paper.get("questions") or []
        q_row_map = {1: 1, 2: 3, 3: 5, 4: 7, 5: 9, 6: 11}
        for i, q in enumerate(qs[:6]):
            ri = q_row_map.get(i + 1)
            if ri and ri < len(tbl.rows):
                _set_cell_text(tbl.rows[ri].cells[1], q.get("question", ""), size_pt=9.5)
                _set_cell_text(tbl.rows[ri].cells[2], str(q.get("marks", "")), align=WD_ALIGN_PARAGRAPH.CENTER, size_pt=9.5)
                _set_cell_text(tbl.rows[ri].cells[3], str(q.get("co", "")), align=WD_ALIGN_PARAGRAPH.CENTER, size_pt=9.5)
                _set_cell_text(tbl.rows[ri].cells[4], str(q.get("level", "")), align=WD_ALIGN_PARAGRAPH.CENTER, size_pt=9.5)

    def _fill_ia_scheme(table_idx: int, scheme: Dict[str, Any]):
        if len(doc.tables) <= table_idx:
            return
        tbl = doc.tables[table_idx]
        items = scheme.get("items") or []
        for i, it in enumerate(items[:6]):
            ri = i + 1
            if ri < len(tbl.rows):
                _set_cell_text(tbl.rows[ri].cells[1], it.get("evaluation_points", ""), size_pt=9)
                _set_cell_text(tbl.rows[ri].cells[2], str(it.get("split_marks", "")), align=WD_ALIGN_PARAGRAPH.CENTER, size_pt=9)
                _set_cell_text(tbl.rows[ri].cells[3], str(it.get("total_marks", "")), align=WD_ALIGN_PARAGRAPH.CENTER, size_pt=9)

    _fill_ia_paper(25, ia1_paper)
    _fill_ia_scheme(27, ia1_scheme)
    _fill_ia_paper(29, ia2_paper)
    _fill_ia_scheme(31, ia2_scheme)

    # Replace IA1/IA2 dates & times inside paragraphs
    if ia1_paper.get("date") or ia1_paper.get("start_time"):
        p_cnt = 0
        for p in doc.paragraphs:
            if "Date:" in p.text and "<DD/MM/YYYY>" in p.text:
                cfg = ia1_paper if p_cnt < 2 else ia2_paper
                if cfg.get("date"):
                    _replace_in_paragraph(p, {"<DD/MM/YYYY>": cfg["date"]})
                p_cnt += 1
            elif "<START TIME>" in p.text:
                cfg = ia1_paper if p_cnt <= 2 else ia2_paper
                if cfg.get("start_time"):
                    _replace_in_paragraph(p, {"<START TIME>": cfg["start_time"], "<END TIME>": cfg.get("end_time", "")})

    # Replace CO statements in IA papers & Assignments
    co_stmt_idx = 0
    for p in doc.paragraphs:
        if "CO: <Enter Course Outcome Statement>" in p.text and cos:
            c = cos[co_stmt_idx % len(cos)]
            _replace_in_paragraph(p, {"CO: <Enter Course Outcome Statement>": f"{c.get('code', f'CO{(co_stmt_idx % len(cos))+1}')}: {c.get('description', '')}"})
            co_stmt_idx += 1
        elif re.search(r"CO([1-5]):\s*<Enter Course Outcome Description>", p.text) and cos:
            m = re.search(r"CO([1-5]):\s*<Enter Course Outcome Description>", p.text)
            if m:
                idx_c = int(m.group(1)) - 1
                if idx_c < len(cos):
                    _replace_in_paragraph(p, {m.group(0): f"CO{idx_c+1}: {cos[idx_c].get('description', '')}"})

    # 9. Section 10 — CIE Marks and Analysis (T#33)
    if computed_marks and len(doc.tables) > 33:
        m_rows = [
            [
                str(i + 1),
                r["usn"],
                r["name"],
                "" if r["ia1"] is None else f"{r['ia1']:g}",
                "" if r["ia2"] is None else f"{r['ia2']:g}",
                "" if r["ia_avg"] is None else f"{r['ia_avg']:g}",
                "" if r["assignment"] is None else f"{r['assignment']:g}",
                "" if r["project_work"] is None else f"{r['project_work']:g}",
                "" if r["cca_total"] is None else f"{r['cca_total']:g}",
                "" if r["total_cia"] is None else f"{r['total_cia']:g}",
                "",
            ]
            for i, r in enumerate(computed_marks)
        ]
        _clone_and_populate_rows(doc.tables[33], template_row_idx=1, num_header_rows=1, rows_data=m_rows, size_pt=8.5)

    # 10. Section 11 — Weak and Bright Students Identification (T#35)
    if len(doc.tables) > 35:
        if bright_students:
            b_rows = [
                [
                    str(i + 1),
                    r["usn"],
                    r["name"],
                    "" if r["ia1"] is None else f"{r['ia1']:g}",
                    "" if r["ia2"] is None else f"{r['ia2']:g}",
                    "" if r["ia_avg"] is None else f"{r['ia_avg']:g}",
                    "" if r["assignment"] is None else f"{r['assignment']:g}",
                    "" if r["project_work"] is None else f"{r['project_work']:g}",
                    "" if r["total_cia"] is None else f"{r['total_cia']:g}",
                    "" if r["percentage"] is None else f"{r['percentage']:g}%",
                ]
                for i, r in enumerate(bright_students)
            ]
            _clone_and_populate_rows(doc.tables[35], template_row_idx=1, num_header_rows=1, rows_data=b_rows, size_pt=8.5)

        top_usns = ", ".join(r["usn"] for r in bright_students[:5]) or "—"
        weak_usns = ", ".join(r["usn"] for r in weak_students) or "None identified"
        for p in doc.paragraphs:
            if "<Top Performer USNs>" in p.text:
                _replace_in_paragraph(p, {"<Top Performer USNs>": top_usns})
            if "<Low-Scoring / Absentee USNs>" in p.text:
                _replace_in_paragraph(p, {"<Low-Scoring / Absentee USNs>": weak_usns})

    # 11. Section 12 — Assignment I & II (T#37, T#39)
    for tbl_idx, assign_cfg in [(37, assignment1), (39, assignment2)]:
        qs = assign_cfg.get("questions") or []
        if qs and len(doc.tables) > tbl_idx:
            a_rows = [
                [
                    str(i + 1),
                    q.get("question", ""),
                    str(q.get("marks", "")),
                    str(q.get("assigned_date", "")),
                    str(q.get("submission_date", "")),
                    str(q.get("co", "")),
                    str(q.get("level", "")),
                ]
                for i, q in enumerate(qs)
            ]
            _clone_and_populate_rows(doc.tables[tbl_idx], template_row_idx=1, num_header_rows=1, rows_data=a_rows, size_pt=9)
    if assignment2.get("max_marks"):
        for p in doc.paragraphs:
            if "Max Marks: 2" in p.text and "25" not in p.text:
                _replace_in_paragraph(p, {"Max Marks: 2": f"Max Marks: {assignment2['max_marks']}"})

    # 12. Section 13 — Co-curricular Activities & Curriculum Gap Bridging
    cc_acts = cocurricular.get("activities") or []
    cc_gaps = cocurricular.get("gaps") or []
    if cc_acts or cc_gaps:
        # Anchor right after Course Title paragraph following T#40
        anchor_el = None
        for i, el in enumerate(doc.element.body):
            if el.tag == qn("w:p") and "Co-curricular activities related to Course" in "".join(el.itertext()):
                # advance past the 4 metadata lines
                for j in range(i + 1, min(i + 10, len(doc.element.body))):
                    cand = doc.element.body[j]
                    if cand.tag == qn("w:p") and "Course Title:" in "".join(cand.itertext()):
                        anchor_el = cand
                        break
                break
        if anchor_el is not None:
            if cc_gaps:
                gap_rows = [
                    [str(i + 1), g.get("gap", ""), g.get("action", ""), g.get("cos", ""), g.get("pos", "")]
                    for i, g in enumerate(cc_gaps)
                ]
                _insert_styled_table_after(
                    anchor_el,
                    ["Sl. No.", "Identified Curriculum Gap", "Action / Measure Taken to Bridge the Gap", "Relevance to COs", "Relevance to POs / PSOs"],
                    gap_rows,
                    col_widths_inches=[0.5, 1.5, 2.5, 0.9, 1.1],
                    heading="Curriculum Gap Analysis & Measures Taken to Bridge the Gap",
                )
            if cc_acts:
                act_rows = [
                    [str(i + 1), a.get("activity", ""), a.get("description", ""), a.get("cos", ""), a.get("pos", "")]
                    for i, a in enumerate(cc_acts)
                ]
                _insert_styled_table_after(
                    anchor_el,
                    ["Sl. No.", "Co-curricular Activity", "Description / Implementation Details", "Mapped COs", "Mapped POs / PSOs"],
                    act_rows,
                    col_widths_inches=[0.5, 1.5, 2.5, 0.9, 1.1],
                    heading="Co-curricular Activities Related to Course",
                )

    # 13. Section 14 — University Examination Question Papers image/PDF
    see_path = attachments.get("see_paper_image")
    if see_path:
        see_imgs = _file_to_image_paths(see_path, temp_dir, "see_paper")
        if see_imgs:
            for p in doc.paragraphs:
                if "[Insert / Paste University SEE Question Paper" in p.text:
                    _insert_images_after_paragraph(p, see_imgs, width_inches=6.2)
                    break

    # 14. Section 15 — Student Attendance Register (T#43)
    att_conducted = int(attendance.get("total_conducted") or 0)
    att_records = attendance.get("records") or {}
    # Section 13 may insert tables before attendance, so use the header rather
    # than a fixed index for files containing saved co-curricular data.
    attendance_tables = [
        table
        for table in doc.tables
        if "Total Class Condtuted" in " ".join(cell.text for row in table.rows for cell in row.cells)
        or "Total Class Conducted" in " ".join(cell.text for row in table.rows for cell in row.cells)
    ]
    if attendance_tables:
        t43 = attendance_tables[0]
        if att_conducted > 0:
            if len(t43.rows) > 1 and len(t43.rows[1].cells) > 4:
                _set_cell_text(t43.rows[1].cells[4], str(att_conducted), bold=True, size_pt=10)
        if students:
            att_rows = []
            for i, s in enumerate(students):
                usn = str(s.get("usn", "")).strip()
                attended = att_records.get(usn)
                pct_str = ""
                att_str = ""
                if attended not in (None, ""):
                    try:
                        att_num = int(float(attended))
                        att_str = str(att_num)
                        if att_conducted > 0:
                            pct_str = f"{round((att_num / att_conducted) * 100)}%"
                    except (ValueError, TypeError):
                        pass
                att_rows.append([str(i + 1), usn, s.get("name", ""), att_str, pct_str])
            _clone_and_populate_rows(t43, template_row_idx=3, num_header_rows=3, rows_data=att_rows, size_pt=9)

    # 15. Section 16 — Result Analysis (T#45 + Bar Chart image replacing rId16)
    ra_counts = {
        "FCD": int(result_analysis.get("fcd", 0) or 0),
        "FC": int(result_analysis.get("fc", 0) or 0),
        "SC": int(result_analysis.get("sc", 0) or 0),
        "Pass": int(result_analysis.get("pass_class", 0) or 0),
        "Fail": int(result_analysis.get("fail", 0) or 0),
    }
    appeared = int(result_analysis.get("appeared", sum(ra_counts.values())) or 0)
    passed = int(result_analysis.get("passed", sum(v for k, v in ra_counts.items() if k != "Fail")) or 0)
    pass_pct = round((passed / appeared) * 100.0, 1) if appeared > 0 else 0.0

    result_tables = [
        table
        for table in doc.tables
        if "No. of Students Appeared:" in " ".join(cell.text for row in table.rows for cell in row.cells)
    ]
    if appeared > 0 and result_tables:
        t45 = result_tables[0]
        _set_cell_text(
            t45.rows[0].cells[0],
            f"No. of Students Appeared: {appeared}          Passed: {passed}          Pass %: {pass_pct:.1f}%",
            bold=True,
            size_pt=9.5,
        )
        for ri, key in [(4, "FCD"), (5, "FC"), (6, "SC"), (7, "Pass"), (8, "Fail")]:
            cnt = ra_counts[key]
            pct_k = round((cnt / appeared) * 100.0, 1) if appeared else 0.0
            _set_cell_text(t45.rows[ri].cells[1], f"{cnt:02d}" if cnt < 10 else str(cnt), align=WD_ALIGN_PARAGRAPH.CENTER, size_pt=9.5)
            _set_cell_text(t45.rows[ri].cells[2], f"{pct_k:.1f}", align=WD_ALIGN_PARAGRAPH.CENTER, size_pt=9.5)

        for p in doc.paragraphs:
            txt = p.text
            if "No. of Students Secured FCD =" in txt:
                _replace_in_paragraph(p, {"<XX>": str(ra_counts["FCD"])})
            elif "No. of Students Secured FC =" in txt:
                _replace_in_paragraph(p, {"<XX>": str(ra_counts["FC"])})
            elif "No. of Students Secured SC =" in txt:
                _replace_in_paragraph(p, {"<XX>": str(ra_counts["SC"])})
            elif "No. of Students Secured Pass Class =" in txt:
                _replace_in_paragraph(p, {"<XX>": str(ra_counts["Pass"])})
            elif "No. of Students Failed =" in txt:
                _replace_in_paragraph(p, {"<XX>": str(ra_counts["Fail"])})

        # Generate crisp bar chart and replace placeholder rId16
        chart_path = temp_dir / "result_analysis_chart.png"
        generate_result_analysis_chart(ra_counts, str(chart_path))
        for el in doc.element.body:
            blips = el.xpath('.//*[local-name()="blip"]/@*[local-name()="embed"]')
            if el.tag == qn("w:p") and "rId16" in blips:
                from docx.text.paragraph import Paragraph

                _replace_paragraph_with_image(Paragraph(el, doc), str(chart_path), width_inches=6.3)
                break

    # 16. Section 17 — CO-PO & CO-PSO Mapping, Averages & Justifications (T#47, T#48, T#49)
    co_tables = [
        table
        for table in doc.tables
        if "Course Outcomes Description" in " ".join(cell.text for row in table.rows for cell in row.cells)
    ]
    if cos and co_tables:
        co_rows = [[c.get("code", f"CO{i+1}"), c.get("description", "")] for i, c in enumerate(cos)]
        _clone_and_populate_rows(co_tables[0], template_row_idx=1, num_header_rows=1, rows_data=co_rows, size_pt=9.5)

    cols = ["PO1", "PO2", "PO3", "PO4", "PO5", "PO6", "PO7", "PO8", "PSO1", "PSO2"]
    mapping_tables = [
        table
        for table in doc.tables
        if "COs PO1" in " ".join(cell.text for row in table.rows for cell in row.cells)
    ]
    if matrix and mapping_tables:
        t48 = mapping_tables[0]
        for i in range(5):
            co_code = f"CO{i+1}"
            row_map = matrix.get(co_code) or {}
            if (1 + i) < len(t48.rows):
                for ci, col_k in enumerate(cols):
                    v = row_map.get(col_k)
                    txt = str(v) if v not in (None, "", 0, "0", "-") else "-"
                    _set_cell_text(t48.rows[1 + i].cells[1 + ci], txt, align=WD_ALIGN_PARAGRAPH.CENTER, size_pt=9.5)
        # AVG row (row 6)
        for ci, col_k in enumerate(cols):
            nums = []
            for i in range(5):
                v = (matrix.get(f"CO{i+1}") or {}).get(col_k)
                try:
                    nv = float(v)
                    if nv > 0:
                        nums.append(nv)
                except (ValueError, TypeError):
                    pass
            avg_txt = f"{round(sum(nums) / len(nums), 2):g}" if nums else "-"
            _set_cell_text(t48.rows[6].cells[1 + ci], avg_txt, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, size_pt=9.5)

    justifications = copo.get("justifications") or []
    justification_tables = [
        table
        for table in doc.tables
        if "CO PO / PSO Level Justification" in " ".join(cell.text for row in table.rows for cell in row.cells)
    ]
    if justifications and justification_tables:
        j_rows = [
            [j.get("co", ""), j.get("po", ""), str(j.get("level", "")), j.get("justification", "")]
            for j in justifications
        ]
        _clone_and_populate_rows(justification_tables[0], template_row_idx=1, num_header_rows=1, rows_data=j_rows, size_pt=9)

    # 17. Section 18 — Faculty Appraisal / Students Feedback Report image/PDF
    fb_path = attachments.get("feedback_image")
    if fb_path:
        fb_imgs = _file_to_image_paths(fb_path, temp_dir, "feedback")
        if fb_imgs:
            # Append right after last Course Title paragraph belonging to Section 18
            target_el = None
            for el in reversed(list(doc.element.body)):
                if el.tag == qn("w:p") and "Course Title:" in "".join(el.itertext()):
                    target_el = el
                    break
            if target_el is not None:
                from docx.text.paragraph import Paragraph

                anchor_p = Paragraph(target_el, doc)
                parent = target_el.getparent()
                ins = list(parent).index(target_el) + 1
                for k, img_p in enumerate(fb_imgs):
                    np_el = OxmlElement("w:p")
                    parent.insert(ins + k, np_el)
                    _replace_paragraph_with_image(Paragraph(np_el, doc), img_p, width_inches=6.2)


def _append_section_19_record(doc: Document, data: Dict[str, Any]) -> None:
    """Append Section 19 Checklist page using a cloned original UBDTCE logo header table."""
    body = doc.element.body
    sect_pr = body.find(qn("w:sectPr"))

    # Add page break
    pb_p = OxmlElement("w:p")
    r_pb = OxmlElement("w:r")
    br = OxmlElement("w:br")
    br.set(qn("w:type"), "page")
    r_pb.append(br)
    pb_p.append(r_pb)
    sect_pr.addprevious(pb_p)

    # Clone exact header table T#00 (keeps BOTH original logos untouched!)
    hdr_clone = deepcopy(doc.tables[0]._tbl)
    sect_pr.addprevious(hdr_clone)

    def _add_p(text: str, bold: bool = False, size: float = 11, align=WD_ALIGN_PARAGRAPH.LEFT, space_before=6, space_after=4):
        p = OxmlElement("w:p")
        sect_pr.addprevious(p)
        from docx.text.paragraph import Paragraph

        para = Paragraph(p, doc)
        para.alignment = align
        para.paragraph_format.space_before = Pt(space_before)
        para.paragraph_format.space_after = Pt(space_after)
        run = para.add_run(text)
        run.font.name = "Times New Roman"
        run.font.size = Pt(size)
        run.bold = bold
        return para

    _add_p(
        "Sample CIE Books, Assignment note books, Lab Manual and Lab Records",
        bold=True,
        size=13,
        align=WD_ALIGN_PARAGRAPH.CENTER,
        space_before=12,
        space_after=4,
    )
    _add_p(
        "(shall be maintained as per the Course, but need not be put in the Course File)",
        bold=False,
        size=10,
        align=WD_ALIGN_PARAGRAPH.CENTER,
        space_before=0,
        space_after=10,
    )

    sem_sec = f"{data.get('semester', '')} {data.get('section', '')}".strip()
    for lbl, val in [
        ("Course Teacher      : ", data.get("faculty_name", "")),
        ("Semester & Section : ", sem_sec),
        ("Course Code : ", data.get("subject_code", "")),
        ("Course Title: ", data.get("subject_name", "")),
    ]:
        p = OxmlElement("w:p")
        sect_pr.addprevious(p)
        from docx.text.paragraph import Paragraph

        para = Paragraph(p, doc)
        r1 = para.add_run(lbl)
        r1.font.name = "Times New Roman"
        r1.font.size = Pt(11)
        r1.bold = True
        r2 = para.add_run(val)
        r2.font.name = "Times New Roman"
        r2.font.size = Pt(11)

    sup = (data.get("sections_data") or {}).get("supporting_records") or {}
    items = sup.get("items") or [
        {"record": "Sample CIE Answer Books (Best / Average / Weak)", "maintained": "Yes / No", "remarks": "Maintained separately in department archive"},
        {"record": "Sample Assignment Note Books", "maintained": "Yes / No", "remarks": "Maintained separately per batch"},
        {"record": "Laboratory Manual", "maintained": "Yes / No / N/A", "remarks": "Applicable for lab-integrated courses"},
        {"record": "Sample Laboratory Records", "maintained": "Yes / No / N/A", "remarks": "Applicable for lab-integrated courses"},
    ]

    anchor_el = sect_pr.getprevious()
    rows = [[str(i + 1), it.get("record", ""), it.get("maintained", ""), it.get("remarks", "")] for i, it in enumerate(items)]
    _insert_styled_table_after(
        anchor_el,
        ["Sl. No.", "Supporting Academic Record", "Status", "Remarks / Storage Location"],
        rows,
        col_widths_inches=[0.6, 2.7, 1.1, 2.1],
        heading="Checklist of Supporting Course Records",
    )

    _add_p(
        "Signature of the Faculty Member\t\tSignature of the CIE Coordinator\t         Signature of the Chairman / HOD",
        bold=False,
        size=10,
        align=WD_ALIGN_PARAGRAPH.LEFT,
        space_before=36,
        space_after=6,
    )


def _slice_body_to_section(doc: Document, section_no: int) -> None:
    """Keep ONLY the XML body elements belonging to section_no (+ w:sectPr), preserving all media/rels."""
    sec_meta = SECTION_MAP.get(section_no)
    if not sec_meta:
        raise ValueError(f"Unknown section number: {section_no}")

    body = doc.element.body
    children = list(body)
    sect_pr = body.find(qn("w:sectPr"))

    keep_indices: set[int] = set()
    for start, end in sec_meta["body_ranges"]:
        for idx in range(start, end + 1):
            keep_indices.add(idx)

    for idx, child in enumerate(children):
        if child is sect_pr:
            continue
        if idx not in keep_indices:
            body.remove(child)

    # Strip trailing page break inside the sliced section
    remaining = [c for c in list(body) if c is not sect_pr]
    if remaining:
        last = remaining[-1]
        for br in last.xpath('.//w:br[@w:type="page"]'):
            br.getparent().remove(br)


def generate_merged_docx(
    course_file_data: Dict[str, Any],
    output_path: str,
    template_path: Optional[str] = None,
) -> str:
    """Generate the complete merged UBDTCE Course File DOCX (Cover + Sections 1..19)."""
    src = Path(template_path or settings.MASTER_TEMPLATE_PATH)
    if not src.exists():
        raise FileNotFoundError(f"Master template not found at {src}")

    temp_dir = Path(settings.TEMP_DIR) / f"cf_render_{course_file_data.get('id', 'tmp')}"
    temp_dir.mkdir(parents=True, exist_ok=True)

    doc = Document(str(src))
    _populate_document(doc, course_file_data, temp_dir)
    _append_section_19_record(doc, course_file_data)

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out))
    return str(out)


def generate_section_docx(
    course_file_data: Dict[str, Any],
    section_no: int,
    output_path: str,
    template_path: Optional[str] = None,
) -> str:
    """Generate ONE individual UBDTCE Course File section (0..19) as a standalone DOCX."""
    if section_no not in SECTION_MAP:
        raise ValueError(f"Invalid section_no={section_no}. Must be 0..19.")

    src = Path(template_path or settings.MASTER_TEMPLATE_PATH)
    if not src.exists():
        raise FileNotFoundError(f"Master template not found at {src}")

    temp_dir = Path(settings.TEMP_DIR) / f"cf_sec_{course_file_data.get('id', 'tmp')}_{section_no}"
    temp_dir.mkdir(parents=True, exist_ok=True)

    doc = Document(str(src))
    if section_no == 19:
        # Keep only header table T#00 temporarily, build section 19, then drop original cover elements
        _append_section_19_record(doc, course_file_data)
        body = doc.element.body
        sect_pr = body.find(qn("w:sectPr"))
        # Remove original 0..468 elements (everything before appended page break)
        for el in list(body)[:-0]:
            pass
        children = list(body)
        # Keep only elements after the original body count (469) except sectPr
        cutoff = max(0, len(children) - 10)
        for i, ch in enumerate(children):
            if ch is sect_pr:
                continue
            if ch.tag == qn("w:p") and ch.xpath('.//w:br[@w:type="page"]') and i >= 460:
                cutoff = i + 1
                break
        for i, ch in enumerate(children):
            if ch is sect_pr:
                continue
            if i < cutoff:
                body.remove(ch)
    else:
        # Slice FIRST on the pristine master indices so element positions never shift!
        # Wait: populating may insert tables (Sec 13) or extra images (Sec 14/18), which shifts indices!
        # Therefore we ALWAYS record exact kept element references BEFORE populating!
        body = doc.element.body
        children = list(body)
        sect_pr = body.find(qn("w:sectPr"))
        keep_elements = set()
        for start, end in SECTION_MAP[section_no]["body_ranges"]:
            for idx in range(start, min(end + 1, len(children))):
                keep_elements.add(id(children[idx]))

        _populate_document(doc, course_file_data, temp_dir)

        # Now walk current body children; keep original kept elements AND any newly inserted elements inside that range
        curr = list(body)
        # Find first and last kept element positions
        kept_positions = [i for i, el in enumerate(curr) if id(el) in keep_elements]
        if kept_positions:
            lo, hi = min(kept_positions), max(kept_positions)
            for i, el in enumerate(curr):
                if el is sect_pr:
                    continue
                if i < lo or i > hi:
                    body.remove(el)
        # Remove trailing page break
        remaining = [c for c in list(body) if c is not sect_pr]
        if remaining:
            for br in remaining[-1].xpath('.//w:br[@w:type="page"]'):
                br.getparent().remove(br)

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out))
    return str(out)
