"""Comprehensive Course File validation service (critical errors, warnings, suggestions)."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Set

from app.services.copo_engine import compute_copo_averages


def _parse_d(val: str):
    for fmt in ("%d.%m.%Y", "%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(val.strip(), fmt).date()
        except Exception:
            continue
    return None


def validate_course_file(data: Dict[str, Any], holiday_dates: List[str] | None = None) -> Dict[str, Any]:
    critical_errors: List[Dict[str, str]] = []
    warnings: List[Dict[str, str]] = []
    suggestions: List[Dict[str, str]] = []

    def err(section: str, message: str):
        critical_errors.append({"section": section, "message": message})

    def warn(section: str, message: str):
        warnings.append({"section": section, "message": message})

    def sug(section: str, message: str):
        suggestions.append({"section": section, "message": message})

    # 1. Master Details ("Enter Once")
    for field, label in [
        ("faculty_name", "Faculty Name"),
        ("academic_year", "Academic Year"),
        ("semester", "Semester"),
        ("subject_code", "Course Code"),
        ("subject_name", "Course Title"),
    ]:
        if not str(data.get(field) or "").strip():
            err("Master Details", f"Required field missing: {label}.")

    sec = data.get("sections_data") or {}
    syllabus = sec.get("syllabus") or {}
    modules = syllabus.get("modules") or []
    cos = syllabus.get("course_outcomes") or (sec.get("copo") or {}).get("course_outcomes") or []
    students = sec.get("students") or []
    lp_entries = (sec.get("lesson_plan") or {}).get("entries") or []
    cie_marks = sec.get("cie_marks") or {}
    attendance = sec.get("attendance") or {}
    copo = sec.get("copo") or {}
    attachments = sec.get("attachments") or {}

    # 2. Syllabus
    if not modules:
        err("Section 5 — Syllabus", "No syllabus modules added yet. Upload a syllabus copy or add modules manually.")
    elif len(modules) < 5:
        warn("Section 5 — Syllabus", f"Only {len(modules)} of 5 standard modules are present.")
    if not cos:
        warn("Section 5 — Syllabus", "Course Outcomes (CO1–CO5) are empty.")

    # 3. Lesson Plan
    h_set = {_parse_d(h) for h in (holiday_dates or []) if _parse_d(h)}
    if not lp_entries:
        warn("Section 7 — Lesson Plan", "Lesson Plan has not been generated yet.")
    else:
        seen_topics: Set[str] = set()
        prev_date = None
        for idx, entry in enumerate(lp_entries, 1):
            topic = str(entry.get("topic") or "").strip().lower()
            if topic in seen_topics:
                warn("Section 7 — Lesson Plan", f"Row {idx}: Duplicate topic detected ('{entry.get('topic', '')[:45]}').")
            seen_topics.add(topic)
            pd_raw = str(entry.get("planned_date") or "").strip()
            if pd_raw:
                dt = _parse_d(pd_raw)
                if not dt:
                    err("Section 7 — Lesson Plan", f"Row {idx}: Invalid date format '{pd_raw}'.")
                else:
                    if dt in h_set:
                        err("Section 7 — Lesson Plan", f"Row {idx}: Scheduled on institutional holiday ({pd_raw}).")
                    if prev_date and dt < prev_date:
                        warn("Section 7 — Lesson Plan", f"Row {idx}: Date {pd_raw} is earlier than previous entry.")
                    prev_date = dt

    # 4. Students List
    if not students:
        warn("Section 8 — Students List", "No student records imported yet.")
    else:
        seen_usn = set()
        for idx, s in enumerate(students, 1):
            usn = str(s.get("usn") or "").strip().upper()
            name = str(s.get("name") or "").strip()
            if not usn:
                err("Section 8 — Students List", f"Row {idx}: Missing USN.")
            elif usn in seen_usn:
                err("Section 8 — Students List", f"Row {idx}: Duplicate USN '{usn}'.")
            seen_usn.add(usn)
            if not name:
                err("Section 8 — Students List", f"Row {idx}: Missing student name for USN '{usn}'.")

    # 5. CIE Marks validation
    marks_iter = cie_marks.values() if isinstance(cie_marks, dict) else cie_marks
    for m in marks_iter:
        if not isinstance(m, dict):
            continue
        for key, max_m in [("ia1", 25), ("ia2", 25), ("assignment", 10), ("project_work", 15)]:
            val = m.get(key)
            if val not in (None, ""):
                try:
                    fv = float(val)
                    if fv < 0 or fv > max_m:
                        err("Section 10 — CIE Marks", f"Invalid {key.upper()} mark ({fv}) for {m.get('usn', '')}: must be 0–{max_m}.")
                except (ValueError, TypeError):
                    err("Section 10 — CIE Marks", f"Non-numeric {key.upper()} mark for {m.get('usn', '')}.")

    # 6. Attendance
    cond = int(attendance.get("total_conducted") or 0)
    if cond > 0:
        for usn, att in (attendance.get("records") or {}).items():
            if att in (None, ""):
                continue
            try:
                av = float(att)
                if av < 0 or av > cond:
                    err("Section 15 — Attendance", f"Attendance ({av}) for {usn} exceeds total classes conducted ({cond}).")
            except (ValueError, TypeError):
                err("Section 15 — Attendance", f"Non-numeric attendance for {usn}.")

    # 7. CO-PO Matrix
    if copo.get("matrix"):
        res = compute_copo_averages(copo["matrix"])
        for w in res["warnings"]:
            err("Section 17 — CO-PO Matrix", w)
    else:
        sug("Section 17 — CO-PO Matrix", "Complete the CO-PO/PSO Correlation Matrix to auto-calculate averages.")

    # 8. Optional attachments suggestions
    for key, label in [
        ("calendar_image", "Section 3 — Calendar of Events"),
        ("see_paper_image", "Section 14 — University Exam Paper"),
        ("feedback_image", "Section 18 — Faculty Appraisal / Feedback"),
    ]:
        if not attachments.get(key):
            sug(label, f"Upload scanned image or PDF for {label} to embed directly into the final course file.")

    status = "invalid" if critical_errors else ("warnings" if warnings else "valid")
    return {
        "status": status,
        "can_submit": len(critical_errors) == 0,
        "critical_errors": critical_errors,
        "warnings": warnings,
        "suggestions": suggestions,
        "summary": {
            "critical_count": len(critical_errors),
            "warning_count": len(warnings),
            "suggestion_count": len(suggestions),
        },
    }
