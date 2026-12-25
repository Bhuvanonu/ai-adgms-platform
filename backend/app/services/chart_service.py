"""High-resolution bar chart generator for Section 16 (Result Analysis) using Pillow."""

from pathlib import Path
from typing import Dict
from PIL import Image, ImageDraw, ImageFont


def _load_font(size: int, bold: bool = False):
    candidates = [
        "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
        "C:/Windows/Fonts/timesbd.ttf" if bold else "C:/Windows/Fonts/times.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    ]
    for path in candidates:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                continue
    return ImageFont.load_default()


def generate_result_analysis_chart(counts: Dict[str, int], output_path: str) -> str:
    """Render a clean, print-ready Result Analysis bar chart matching UBDTCE template style."""
    width, height = 1200, 520
    img = Image.new("RGB", (width, height), (255, 255, 255))
    draw = ImageDraw.Draw(img)

    # Outer border
    draw.rectangle([(1, 1), (width - 2, height - 2)], outline=(203, 213, 225), width=2)

    title_font = _load_font(28, bold=True)
    label_font = _load_font(18, bold=False)
    value_font = _load_font(17, bold=True)

    title = "RESULT ANALYSIS"
    bbox = draw.textbbox((0, 0), title, font=title_font)
    tw = bbox[2] - bbox[0]
    draw.text(((width - tw) // 2, 22), title, fill=(15, 23, 42), font=title_font)

    labels = ["FCD", "FC", "SC", "Pass", "Fail"]
    values = [max(0, int(counts.get(k, 0))) for k in labels]
    max_val = max(values + [10])
    # Nice rounded ceiling
    step = max(5, ((max_val + 4) // 5 + 4) // 5 * 5) if max_val > 25 else 5
    y_max = ((max_val + step - 1) // step) * step
    if y_max < 10:
        y_max = 10

    left, right, top, bottom = 95, width - 210, 82, height - 70
    chart_h = bottom - top
    chart_w = right - left

    # Grid lines & Y ticks
    ticks = 5
    for i in range(ticks + 1):
        val = y_max * i / ticks
        y = int(bottom - (chart_h * i / ticks))
        draw.line([(left, y), (right, y)], fill=(226, 232, 240) if i > 0 else (100, 116, 139), width=1 if i > 0 else 2)
        lbl = f"{int(round(val))}"
        lb = draw.textbbox((0, 0), lbl, font=label_font)
        draw.text((left - (lb[2] - lb[0]) - 14, y - 10), lbl, fill=(71, 85, 105), font=label_font)

    # Bars
    bar_color = (59, 110, 165)  # Matches sample blue bar chart
    slot_w = chart_w / len(labels)
    bar_w = slot_w * 0.48
    for idx, (lbl, val) in enumerate(zip(labels, values)):
        cx = left + slot_w * (idx + 0.5)
        x0 = int(cx - bar_w / 2)
        x1 = int(cx + bar_w / 2)
        bar_h = int((val / y_max) * chart_h) if y_max else 0
        y0 = bottom - bar_h
        if val > 0:
            draw.rectangle([(x0, y0), (x1, bottom)], fill=bar_color, outline=(37, 78, 122), width=1)
        # Value above bar
        vs = str(val)
        vb = draw.textbbox((0, 0), vs, font=value_font)
        draw.text((int(cx - (vb[2] - vb[0]) / 2), max(top - 18, y0 - 24)), vs, fill=(15, 23, 42), font=value_font)
        # X label
        lb = draw.textbbox((0, 0), lbl, font=label_font)
        draw.text((int(cx - (lb[2] - lb[0]) / 2), bottom + 14), lbl, fill=(30, 41, 59), font=label_font)

    # Legend
    lx, ly = right + 26, (top + bottom) // 2 - 12
    draw.rectangle([(lx, ly), (lx + 24, ly + 18)], fill=bar_color)
    draw.text((lx + 34, ly - 2), "No of Students", fill=(30, 41, 59), font=label_font)

    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    img.save(output_path, "PNG")
    return output_path
