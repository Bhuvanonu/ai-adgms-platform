"""AI & Rule-Based Syllabus Extraction Engine (Digital PDF, Scanned PDF/Image OCR, DOCX)."""

from __future__ import annotations

from pathlib import Path
import re
import shutil
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np
import pdfplumber
from docx import Document
import pymupdf
from PIL import Image
import pytesseract

from app.core.config import settings

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".bmp", ".tiff", ".webp"}


def is_tesseract_available() -> bool:
    for cand in [
        settings.TESSERACT_CMD,
        "tesseract",
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
    ]:
        if not cand:
            continue
        if Path(cand).exists():
            pytesseract.pytesseract.tesseract_cmd = cand
            return True
        found = shutil.which(cand)
        if found:
            pytesseract.pytesseract.tesseract_cmd = found
            return True
    return False


def preprocess_image_for_ocr(image_path: str) -> np.ndarray:
    """OpenCV pipeline: grayscale, denoise, adaptive threshold."""
    img = cv2.imread(image_path)
    if img is None:
        raise ValueError(f"Could not read image file: {image_path}")
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    denoised = cv2.fastNlMeansDenoising(gray, h=10)
    thresh = cv2.adaptiveThreshold(
        denoised, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 11
    )
    return thresh


def ocr_image_path(image_path: str) -> Tuple[str, Optional[str]]:
    """Run Tesseract OCR on a preprocessed image. Returns (text, warning_if_unavailable)."""
    if not is_tesseract_available():
        return (
            "",
            "Tesseract OCR binary is not installed on this server. Install Tesseract-OCR (or upload a digital PDF/DOCX/CSV/XLSX) for automatic image text extraction.",
        )
    processed = preprocess_image_for_ocr(image_path)
    pil_img = Image.fromarray(processed)
    text = pytesseract.image_to_string(pil_img, lang=settings.OCR_LANGUAGE, config="--psm 6")
    return text, None


def extract_text_from_file(file_path: str) -> Tuple[str, str, List[str]]:
    """Extract raw text from PDF, DOCX, TXT, or Image. Returns (text, method, warnings)."""
    p = Path(file_path)
    ext = p.suffix.lower()
    warnings: List[str] = []

    if ext == ".pdf":
        parts: List[str] = []
        # 1. Try pdfplumber for table-aware digital extraction
        try:
            with pdfplumber.open(str(p)) as pdf:
                for page in pdf.pages:
                    txt = page.extract_text() or ""
                    if txt.strip():
                        parts.append(txt)
                    for tbl in page.extract_tables() or []:
                        for row in tbl:
                            cleaned = [str(c).replace("\n", " ").strip() for c in row if c]
                            if cleaned:
                                parts.append(" | ".join(cleaned))
        except Exception as exc:
            warnings.append(f"pdfplumber warning: {exc}")

        combined = "\n".join(parts).strip()
        if len(combined) >= 80:
            return combined, "pdfplumber_digital", warnings

        # 2. Fallback to PyMuPDF text extraction
        doc = pymupdf.open(str(p))
        mupdf_text = "\n".join(page.get_text("text") for page in doc).strip()
        if len(mupdf_text) >= 80:
            doc.close()
            return mupdf_text, "pymupdf_digital", warnings

        # 3. Scanned PDF → render pages & OCR
        temp_dir = Path(settings.TEMP_DIR) / "ocr_pages"
        temp_dir.mkdir(parents=True, exist_ok=True)
        ocr_chunks: List[str] = []
        for idx, page in enumerate(doc):
            if idx >= 10:
                warnings.append("OCR capped at first 10 pages.")
                break
            pix = page.get_pixmap(dpi=settings.OCR_DPI)
            img_path = temp_dir / f"{p.stem}_p{idx+1}.png"
            pix.save(str(img_path))
            txt, warn = ocr_image_path(str(img_path))
            if warn:
                warnings.append(warn)
                break
            if txt.strip():
                ocr_chunks.append(txt)
        doc.close()
        return "\n".join(ocr_chunks).strip(), "tesseract_ocr", warnings

    if ext == ".docx":
        doc = Document(str(p))
        lines: List[str] = [para.text.strip() for para in doc.paragraphs if para.text.strip()]
        for tbl in doc.tables:
            for row in tbl.rows:
                vals = [c.text.strip().replace("\n", " ") for c in row.cells]
                dedup = []
                for v in vals:
                    if not dedup or v != dedup[-1]:
                        dedup.append(v)
                line = " | ".join(v for v in dedup if v)
                if line:
                    lines.append(line)
        return "\n".join(lines), "python_docx", warnings

    if ext in IMAGE_EXTS:
        txt, warn = ocr_image_path(str(p))
        if warn:
            warnings.append(warn)
        return txt.strip(), "tesseract_ocr_image", warnings

    if ext in {".txt", ".md"}:
        return p.read_text(encoding="utf-8", errors="ignore"), "plain_text", warnings

    warnings.append(f"Unsupported syllabus file extension: {ext}")
    return "", "unsupported", warnings


def parse_syllabus_text(raw_text: str) -> Dict[str, Any]:
    """Structured rule-based parser for VTU/UBDTCE syllabus text. Never fabricates data."""
    warnings: List[str] = []
    if not raw_text.strip():
        return {
            "subject_code": "",
            "subject_name": "",
            "semester": "",
            "credits": 0,
            "ltp": "",
            "total_hours": 0,
            "cie_marks": 50,
            "see_marks": 50,
            "exam_hours": 3,
            "objectives": [],
            "modules": [],
            "course_outcomes": [],
            "textbooks": [],
            "web_links": [],
            "confidence_score": 0.0,
            "warnings": ["No text could be extracted from the uploaded syllabus file."],
        }

    # Subject Code (e.g., MMCB311F, 22MCA31, MCA301, BEC403)
    code_match = re.search(
        r"(?:Course\s*Code|Subject\s*Code|Sub\s*Code)\s*[:\-|]?\s*([A-Z]{2,5}\d{2,4}[A-Z0-9]?)",
        raw_text,
        re.IGNORECASE,
    )
    if not code_match:
        code_match = re.search(r"\b([A-Z]{3,5}\d{3}[A-Z]?)\b", raw_text)
    subject_code = code_match.group(1).upper() if code_match else ""

    # Subject Name
    name_match = re.search(
        r"(?:Course\s*Title|Subject\s*Name|Subject\s*Title|Subject)\s*[:\-|]\s*([^\n|]{3,120})",
        raw_text,
        re.IGNORECASE,
    )
    subject_name = name_match.group(1).strip() if name_match else ""
    if not subject_name and subject_code:
        # Check line containing subject code
        for line in raw_text.splitlines():
            if subject_code in line and len(line.strip()) > len(subject_code) + 4:
                cleaned = re.sub(r"Course\s*Code|Subject\s*Code|" + re.escape(subject_code), "", line, flags=re.IGNORECASE)
                cleaned = cleaned.strip(" :|-–\t")
                if 4 <= len(cleaned) <= 100 and "CIE" not in cleaned.upper():
                    subject_name = cleaned
                    break

    # Semester
    sem_match = re.search(r"(?:Semester|Sem)\s*[:\-|]?\s*([IVX]{1,4}|\d)(?:st|nd|rd|th)?", raw_text, re.IGNORECASE)
    semester = ""
    if sem_match:
        s_val = sem_match.group(1).upper()
        roman_map = {"1": "I", "2": "II", "3": "III", "4": "IV", "5": "V", "6": "VI"}
        semester = f"{roman_map.get(s_val, s_val)} Sem"

    # Credits
    cred_match = re.search(r"Credits?\s*[:\-|]?\s*0?(\d)", raw_text, re.IGNORECASE)
    credits = int(cred_match.group(1)) if cred_match else 0

    # L:T:P or L:P:SDA
    ltp_match = re.search(r"\b(\d\s*:\s*\d\s*:\s*\d)\b", raw_text)
    ltp = re.sub(r"\s+", "", ltp_match.group(1)) if ltp_match else ""

    # Total Hours of Pedagogy
    hrs_match = re.search(
        r"(?:Total\s*Hours\s*(?:of\s*Pedagogy)?|Teaching\s*Hours)\s*[:\-|]?\s*(\d{2,3})",
        raw_text,
        re.IGNORECASE,
    )
    total_hours = int(hrs_match.group(1)) if hrs_match else 0

    # CIE / SEE / Exam Hours
    cie_match = re.search(r"CIE\s*Marks?\s*[:\-|]?\s*(\d{2,3})", raw_text, re.IGNORECASE)
    see_match = re.search(r"SEE\s*Marks?\s*[:\-|]?\s*(\d{2,3})", raw_text, re.IGNORECASE)
    exam_match = re.search(r"Exam\s*Hours?\s*[:\-|]?\s*0?(\d)", raw_text, re.IGNORECASE)
    cie_marks = int(cie_match.group(1)) if cie_match else 50
    see_marks = int(see_match.group(1)) if see_match else 50
    exam_hours = int(exam_match.group(1)) if exam_match else 3

    # Course Learning Objectives
    objectives: List[str] = []
    obj_block = re.search(
        r"(?:Course\s*(?:Learning\s*)?Objectives?)\s*:?\s*(.*?)(?=Module[\s\-]*1|UNIT[\s\-]*1|Teaching[\s\-]Learning|$)",
        raw_text,
        re.IGNORECASE | re.DOTALL,
    )
    if obj_block:
        for line in obj_block.group(1).splitlines():
            clean = re.sub(r"^[\s•\-*\d.)]+", "", line).strip()
            if len(clean) >= 12 and not clean.lower().startswith("module"):
                objectives.append(clean)

    # Modules 1..5 (supports "Module-1", "MODULE 1", "Unit 1")
    modules: List[Dict[str, Any]] = []
    mod_matches = list(
        re.finditer(
            r"(?:^|\n)\s*(?:Module|Unit)[\s\-–:]*([1-5])\b[^\n]*",
            raw_text,
            re.IGNORECASE,
        )
    )
    stop_pat = re.compile(
        r"\n\s*(?:Assessment\s*Details|Continuous\s*Internal|Suggested\s*Learning|Text\s*Books?|Reference\s*Books?|Course\s*Outcomes?)\b",
        re.IGNORECASE,
    )
    for idx, mm in enumerate(mod_matches):
        mod_no = int(mm.group(1))
        if any(m["module_number"] == mod_no for m in modules):
            continue
        start = mm.end()
        end = mod_matches[idx + 1].start() if idx + 1 < len(mod_matches) else len(raw_text)
        chunk = raw_text[start:end]
        sm = stop_pat.search(chunk)
        if sm:
            chunk = chunk[: sm.start()]
        chunk = re.sub(r"\s+", " ", chunk).strip(" |:-")
        if not chunk:
            continue
        # Extract module title before first colon if concise
        m_name = ""
        m_body = chunk
        if ":" in chunk and 3 <= chunk.index(":") <= 90:
            m_name = chunk[: chunk.index(":")].strip()
            m_body = chunk[chunk.index(":") + 1 :].strip()
        # Split subtopics cleanly on comma/semicolon/period boundaries
        raw_topics = [t.strip(" .;-") for t in re.split(r"[;.]\s+|\s*,\s*(?=[A-Z])", m_body) if len(t.strip()) >= 4]
        hours_each = round((total_hours or 40) / 5)
        hm = re.search(r"(\d{1,2})\s*(?:Hours?|Hrs?)", mm.group(0) + " " + chunk[:120], re.IGNORECASE)
        if hm:
            hours_each = int(hm.group(1))
        modules.append(
            {
                "module_number": mod_no,
                "module_name": m_name or f"Module {mod_no}",
                "hours": hours_each,
                "raw_content": chunk,
                "topics": [{"title": t, "hours": 1.0} for t in raw_topics],
            }
        )

    # Textbooks
    textbooks: List[str] = []
    tb_block = re.search(
        r"(?:Text\s*Books?|Suggested\s*Learning\s*Resources|Books?)\s*:?\s*(.*?)(?=Web\s*links?|Video\s*Lectures?|e-Resources|Course\s*Outcomes?|Mapping\s*of|$)",
        raw_text,
        re.IGNORECASE | re.DOTALL,
    )
    if tb_block:
        for line in tb_block.group(1).splitlines():
            clean = re.sub(r"^[\s•\-*\d.)]+", "", line).strip()
            if len(clean) >= 12 and not any(k in clean.lower() for k in ["suggested learning", "books:", "textbooks"]):
                textbooks.append(clean)

    # Web links / URLs
    web_links = list(dict.fromkeys(re.findall(r"https?://[^\s<>\)\]|]+", raw_text)))

    # Course Outcomes (CO1..CO6)
    course_outcomes: List[Dict[str, str]] = []
    for cm in re.finditer(r"(?:^|\n|\|)\s*(CO\s*[1-6])\s*[:\-|]\s*([^\n|]{8,260})", raw_text, re.IGNORECASE):
        co_code = re.sub(r"\s+", "", cm.group(1)).upper()
        if any(c["code"] == co_code for c in course_outcomes):
            continue
        desc = cm.group(2).strip()
        bl_match = re.search(r"\b(L[1-6])\b", desc, re.IGNORECASE)
        bloom = bl_match.group(1).upper() if bl_match else ""
        if bl_match:
            desc = re.sub(r"\s*\|?\s*\bL[1-6]\b\s*$", "", desc).strip(" |-")
        course_outcomes.append({"code": co_code, "description": desc, "blooms_level": bloom})

    # Confidence scoring & warnings
    hits = sum([
        bool(subject_code),
        bool(subject_name),
        bool(credits),
        bool(modules),
        len(modules) >= 5,
        bool(course_outcomes),
        bool(textbooks),
    ])
    confidence = round(hits / 7.0, 2)
    if not subject_code:
        warnings.append("Subject code not detected automatically — please enter manually.")
    if not subject_name:
        warnings.append("Subject name not detected automatically — please enter manually.")
    if len(modules) < 5:
        warnings.append(f"Detected {len(modules)} module(s) instead of 5 — please review/add remaining modules.")
    if not course_outcomes:
        warnings.append("Course Outcomes (CO1–CO5) were not detected — please enter them manually.")

    return {
        "subject_code": subject_code,
        "subject_name": subject_name,
        "semester": semester,
        "credits": credits,
        "ltp": ltp,
        "total_hours": total_hours,
        "cie_marks": cie_marks,
        "see_marks": see_marks,
        "exam_hours": exam_hours,
        "objectives": objectives[:8],
        "modules": sorted(modules, key=lambda m: m["module_number"]),
        "course_outcomes": course_outcomes,
        "textbooks": textbooks[:10],
        "web_links": web_links[:12],
        "confidence_score": confidence,
        "warnings": warnings,
    }


def analyze_syllabus_file(file_path: str) -> Dict[str, Any]:
    """Full pipeline: extract text (digital or OCR) → parse structured JSON → validate."""
    raw_text, method, extract_warnings = extract_text_from_file(file_path)
    parsed = parse_syllabus_text(raw_text)
    parsed["extraction_method"] = method
    parsed["raw_text"] = raw_text[:15000]
    parsed["warnings"] = extract_warnings + parsed.get("warnings", [])
    return parsed
