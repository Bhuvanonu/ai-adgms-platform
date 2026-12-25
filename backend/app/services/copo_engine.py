"""CO-PO / CO-PSO correlation average & attainment calculation engine."""

from __future__ import annotations

from typing import Any, Dict, List

DEFAULT_POS = ["PO1", "PO2", "PO3", "PO4", "PO5", "PO6", "PO7", "PO8", "PSO1", "PSO2"]


def compute_copo_averages(matrix: Dict[str, Dict[str, Any]], columns: List[str] | None = None) -> Dict[str, Any]:
    """Calculate exact column averages of non-zero correlation values (1, 2, 3)."""
    cols = columns or DEFAULT_POS
    averages: Dict[str, float | None] = {}
    warnings: List[str] = []

    for co_code, row in matrix.items():
        for col, val in (row or {}).items():
            if val in (None, "", "-", 0, "0"):
                continue
            try:
                nv = float(val)
                if nv not in (1.0, 2.0, 3.0):
                    warnings.append(f"Invalid correlation level {val} at {co_code}-{col} (expected 1, 2, or 3).")
            except (ValueError, TypeError):
                warnings.append(f"Non-numeric correlation level '{val}' at {co_code}-{col}.")

    for col in cols:
        vals: List[float] = []
        for co_code, row in matrix.items():
            v = (row or {}).get(col)
            if v in (None, "", "-", 0, "0"):
                continue
            try:
                nv = float(v)
                if 1 <= nv <= 3:
                    vals.append(nv)
            except (ValueError, TypeError):
                continue
        averages[col] = round(sum(vals) / len(vals), 2) if vals else None

    return {"averages": averages, "warnings": warnings}


def compute_co_attainment(
    *,
    cie_percentages: Dict[str, float],
    see_percentage: float | None = None,
    indirect_feedback_score: float | None = None,
    max_feedback_score: float = 25.0,
    target_threshold: float = 60.0,
    direct_weight: float = 0.8,
    indirect_weight: float = 0.2,
) -> Dict[str, Any]:
    """Standard VTU-style CO attainment calculation (Level 1: 50-59%, 2: 60-69%, 3: >=70%)."""

    def _to_level(pct: float) -> int:
        if pct >= 70:
            return 3
        if pct >= 60:
            return 2
        if pct >= 50:
            return 1
        return 0

    indirect_pct = (
        round((indirect_feedback_score / max_feedback_score) * 100.0, 1)
        if (indirect_feedback_score is not None and max_feedback_score > 0)
        else None
    )
    indirect_lvl = _to_level(indirect_pct) if indirect_pct is not None else None

    results: Dict[str, Dict[str, Any]] = {}
    for co_code, cie_pct in cie_percentages.items():
        cie_lvl = _to_level(float(cie_pct))
        see_lvl = _to_level(float(see_percentage)) if see_percentage is not None else None
        direct_lvl = round(0.5 * cie_lvl + 0.5 * see_lvl, 2) if see_lvl is not None else float(cie_lvl)
        final_lvl = (
            round(direct_weight * direct_lvl + indirect_weight * indirect_lvl, 2)
            if indirect_lvl is not None
            else direct_lvl
        )
        results[co_code] = {
            "cie_pct": round(float(cie_pct), 1),
            "cie_level": cie_lvl,
            "see_level": see_lvl,
            "direct_level": direct_lvl,
            "indirect_level": indirect_lvl,
            "final_attainment": final_lvl,
            "target_met": float(cie_pct) >= target_threshold,
        }

    return {"co_attainment": results, "target_threshold": target_threshold, "indirect_pct": indirect_pct}
