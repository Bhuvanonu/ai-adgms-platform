"""Automated Lesson Plan scheduling engine.

Respects:
- Configurable working days (no hardcoded assumptions)
- Semester start & end dates
- Institutional holidays
- Weekly faculty timetable lecture slots (multiple classes per week supported)
- Module sequence, teaching hours distribution, CO & Bloom's RBT level mapping
- Zero duplicate topic allocation
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any, Dict, List, Optional, Set

WEEKDAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
DEFAULT_METHODOLOGIES = [
    "Chalk & Board / ICT",
    "Chalk & Board / PPT",
    "Chalk & Board / Live Demo",
    "Chalk & Board / Discussion",
]


def _parse_date(val: Any) -> Optional[date]:
    if isinstance(val, date):
        return val
    if not val:
        return None
    s = str(val).strip()
    for fmt in ("%Y-%m-%d", "%d.%m.%Y", "%d/%m/%Y", "%d-%m-%Y"):
        try:
            from datetime import datetime

            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return None


def _flatten_syllabus_topics(modules: List[Dict[str, Any]], total_hours: int, cos: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Expand modules into ordered single-lecture units without fabricating topics."""
    co_map = {c.get("code", f"CO{i+1}"): c.get("blooms_level", f"L{min(i+1, 6)}") for i, c in enumerate(cos)}
    units: List[Dict[str, Any]] = []
    for mod in sorted(modules, key=lambda m: int(m.get("module_number", 0))):
        mod_no = int(mod.get("module_number", 1))
        co_code = f"CO{mod_no}"
        rbt = co_map.get(co_code) or f"L{min(mod_no, 4)}"
        raw_topics = mod.get("topics") or []
        mod_topics: List[str] = []
        for t in raw_topics:
            title = t if isinstance(t, str) else str(t.get("title", "")).strip()
            if title:
                mod_topics.append(title)
        if not mod_topics and mod.get("raw_content"):
            import re

            mod_topics = [
                part.strip(" .;-")
                for part in re.split(r"[;.]\s+", str(mod["raw_content"]))
                if len(part.strip()) >= 4
            ]
        if not mod_topics and mod.get("module_name"):
            mod_topics = [str(mod["module_name"]).strip()]

        seen_local: Set[str] = set()
        for t_idx, title in enumerate(mod_topics):
            norm = title.lower().strip()
            if norm in seen_local:
                continue
            seen_local.add(norm)
            units.append(
                {
                    "module_no": mod_no,
                    "topic": title,
                    "co": co_code,
                    "rbt_level": rbt,
                    "methodology": DEFAULT_METHODOLOGIES[t_idx % len(DEFAULT_METHODOLOGIES)],
                }
            )
    return units


def generate_lesson_plan_schedule(
    *,
    modules: List[Dict[str, Any]],
    start_date_str: str,
    end_date_str: str,
    working_days: List[str],
    weekly_slots: Dict[str, int],
    holidays: List[str],
    course_outcomes: Optional[List[Dict[str, Any]]] = None,
    total_hours: int = 40,
) -> Dict[str, Any]:
    """Generate a chronological, holiday-aware Lesson Plan schedule."""
    warnings: List[str] = []
    start_dt = _parse_date(start_date_str)
    end_dt = _parse_date(end_date_str)
    if not start_dt or not end_dt:
        return {"entries": [], "warnings": ["Valid semester start date and end date are required."], "total_classes": 0}
    if end_dt < start_dt:
        return {"entries": [], "warnings": ["Semester end date must be on or after start date."], "total_classes": 0}

    allowed_days = {d.strip().capitalize() for d in working_days if d.strip()}
    holiday_set: Set[date] = set()
    for h in holidays:
        hd = _parse_date(h)
        if hd:
            holiday_set.add(hd)

    # Normalize weekly lecture slots per weekday (e.g. {"Tuesday": 1, "Wednesday": 1, "Thursday": 1})
    slots_map: Dict[str, int] = {}
    for k, v in (weekly_slots or {}).items():
        try:
            cnt = int(v)
            if cnt > 0:
                slots_map[k.strip().capitalize()] = cnt
        except (ValueError, TypeError):
            pass
    if not slots_map:
        return {"entries": [], "warnings": ["Configure at least one weekly lecture slot in the timetable."], "total_classes": 0}

    units = _flatten_syllabus_topics(modules, total_hours, course_outcomes or [])
    if not units:
        return {"entries": [], "warnings": ["No syllabus modules/topics found to schedule. Please analyze or enter syllabus first."], "total_classes": 0}

    # Build ordered list of available lecture dates excluding holidays and non-working days
    available_dates: List[date] = []
    curr = start_dt
    while curr <= end_dt:
        wname = WEEKDAY_NAMES[curr.weekday()]
        if wname in allowed_days and curr not in holiday_set:
            cnt = slots_map.get(wname, 0)
            for _ in range(cnt):
                available_dates.append(curr)
        curr += timedelta(days=1)

    if len(available_dates) < len(units):
        warnings.append(
            f"Only {len(available_dates)} teaching slot(s) available between {start_dt.strftime('%d.%m.%Y')} "
            f"and {end_dt.strftime('%d.%m.%Y')} for {len(units)} topic(s). Extra classes may be needed."
        )

    entries: List[Dict[str, Any]] = []
    used_dates = 0
    for idx, unit in enumerate(units):
        if idx < len(available_dates):
            dt = available_dates[idx]
            week_no = ((dt - start_dt).days // 7) + 1
            date_str = dt.strftime("%d.%m.%Y")
            used_dates += 1
        else:
            week_no = ((end_dt - start_dt).days // 7) + 1
            date_str = ""
        entries.append(
            {
                "sl_no": idx + 1,
                "week_no": f"Week {week_no}",
                "planned_date": date_str,
                "module_no": unit["module_no"],
                "topic": unit["topic"],
                "methodology": unit["methodology"],
                "execution_date": "",
                "co": unit["co"],
                "rbt_level": unit["rbt_level"],
                "sign": "",
            }
        )

    return {
        "entries": entries,
        "total_classes": len(entries),
        "scheduled_slots": used_dates,
        "available_slots": len(available_dates),
        "holidays_excluded": len(holiday_set),
        "warnings": warnings,
    }
