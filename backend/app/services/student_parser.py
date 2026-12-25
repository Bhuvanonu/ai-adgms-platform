"""Student roster importer supporting Excel, CSV, PDF, DOCX, and scanned Images (OCR)."""

from __future__ import annotations

from pathlib import Path
import re
from typing import Any, Dict, List

import pandas as pd
import pdfplumber
from docx import Document

from app.services.syllabus_parser import IMAGE_EXTS, ocr_image_path

# Generic Indian/VTU USN regex e.g. 4UB25MC006, 1RV23MC012, 2AB24CS045
USN_REGEX = re.compile(r"\b([1-4][A-Z]{2}\d{2}[A-Z]{2,3}\d{3})\b", re.IGNORECASE)


def _normalize_students(raw_rows: List[Dict[str, str]]) -> Dict[str, Any]:
    students: List[Dict[str, str]] = []
    warnings: List[str] = []
    seen_usns = set()

    for idx, r in enumerate(raw_rows, 1):
        usn = re.sub(r"\s+", "", str(r.get("usn", "") or "")).upper()
        name = re.sub(r"\s+", " ", str(r.get("name", "") or "")).strip()
        if not usn and not name:
            continue
        if not usn:
            warnings.append(f"Row {idx}: Missing USN for student '{name}'.")
        elif usn in seen_usns:
            warnings.append(f"Row {idx}: Duplicate USN detected ({usn}) — skipped duplicate.")
            continue
        else:
            seen_usns.add(usn)
        if not name:
            warnings.append(f"Row {idx}: Missing name for USN '{usn}'.")
        students.append({"usn": usn, "name": name})

    return {"students": students, "count": len(students), "warnings": warnings}


def _find_col(cols: List[str], keywords: List[str]) -> str | None:
    for c in cols:
        cl = c.strip().lower()
        if any(k in cl for k in keywords):
            return c
    return None


def parse_students_file(file_path: str) -> Dict[str, Any]:
    """Extract USN & Student Name list from XLSX, XLS, CSV, PDF, DOCX, or Image."""
    p = Path(file_path)
    ext = p.suffix.lower()
    raw_rows: List[Dict[str, str]] = []
    warnings: List[str] = []
    method = ""

    if ext in {".xlsx", ".xls", ".csv"}:
        method = "pandas_spreadsheet"
        df = pd.read_csv(str(p)) if ext == ".csv" else pd.read_excel(str(p))
        df = df.dropna(how="all")
        cols = [str(c) for c in df.columns]
        usn_col = _find_col(cols, ["usn", "roll", "reg", "register", "id"])
        name_col = _find_col(cols, ["name", "student"])
        if not usn_col or not name_col:
            # fallback by position if 2-3 columns
            if len(cols) >= 3:
                usn_col, name_col = cols[1], cols[2]
            elif len(cols) == 2:
                usn_col, name_col = cols[0], cols[1]
            else:
                return {"students": [], "count": 0, "method": method, "warnings": ["Could not identify USN and Name columns in spreadsheet."]}
        for _, row in df.iterrows():
            usn = str(row[usn_col]).strip() if pd.notna(row[usn_col]) else ""
            name = str(row[name_col]).strip() if pd.notna(row[name_col]) else ""
            if usn.lower() in {"nan", "usn", "sl.no", "sl/no"}:
                continue
            raw_rows.append({"usn": usn, "name": name})

    elif ext == ".pdf":
        method = "pdfplumber_table"
        with pdfplumber.open(str(p)) as pdf:
            for page in pdf.pages:
                tables = page.extract_tables() or []
                for tbl in tables:
                    for row in tbl:
                        cells = [str(c).replace("\n", " ").strip() for c in row if c]
                        joined = " ".join(cells)
                        m = USN_REGEX.search(joined)
                        if m:
                            usn = m.group(1).upper()
                            # pick cell after USN as name
                            name = ""
                            for ci, val in enumerate(cells):
                                if usn in re.sub(r"\s+", "", val).upper():
                                    if ci + 1 < len(cells):
                                        name = cells[ci + 1]
                                    break
                            raw_rows.append({"usn": usn, "name": name})
                if not tables:
                    txt = page.extract_text() or ""
                    for line in txt.splitlines():
                        m = USN_REGEX.search(line)
                        if m:
                            usn = m.group(1).upper()
                            after = line[m.end():].strip(" :-|\t")
                            raw_rows.append({"usn": usn, "name": after})

    elif ext == ".docx":
        method = "python_docx_table"
        doc = Document(str(p))
        for tbl in doc.tables:
            for row in tbl.rows:
                vals = [c.text.strip().replace("\n", " ") for c in row.cells]
                joined = " ".join(vals)
                m = USN_REGEX.search(joined)
                if m:
                    usn = m.group(1).upper()
                    name = ""
                    for ci, val in enumerate(vals):
                        if usn in re.sub(r"\s+", "", val).upper() and ci + 1 < len(vals):
                            name = vals[ci + 1]
                            break
                    raw_rows.append({"usn": usn, "name": name})

    elif ext in IMAGE_EXTS:
        method = "tesseract_ocr_image"
        text, ocr_warn = ocr_image_path(str(p))
        if ocr_warn:
            warnings.append(ocr_warn)
        for line in text.splitlines():
            m = USN_REGEX.search(line)
            if m:
                usn = m.group(1).upper()
                after = re.sub(r"^[\s|\-:.,]+", "", line[m.end():]).strip()
                after = re.sub(r"\s*\d{1,3}%?$", "", after).strip()
                raw_rows.append({"usn": usn, "name": after})
        if not raw_rows and not ocr_warn:
            warnings.append("No VTU/USN rows matched in image OCR output. You can edit/paste students manually or upload Excel/CSV.")

    else:
        return {"students": [], "count": 0, "method": "unsupported", "warnings": [f"Unsupported student list format: {ext}"]}

    result = _normalize_students(raw_rows)
    result["method"] = method
    result["warnings"] = warnings + result["warnings"]
    return result
