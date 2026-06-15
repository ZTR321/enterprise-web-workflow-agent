from __future__ import annotations

import os
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from jobpilot_browser_agent.html_extractor import extract_actions_from_html_file, extract_job_from_html_file
from jobpilot_browser_agent.models import JobPosting


DEFAULT_WIDTH = 1080
FONT_CANDIDATES = [
    "/mnt/c/Windows/Fonts/msyh.ttc",
    "/mnt/c/Windows/Fonts/simhei.ttf",
    "/mnt/c/Windows/Fonts/simsun.ttc",
    "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
]


def render_mock_page_screenshot(html_file: Path, output_path: Path, *, width: int = DEFAULT_WIDTH) -> Path:
    job = extract_job_from_html_file(html_file)
    actions = extract_actions_from_html_file(html_file)
    return render_job_screenshot(job, actions, output_path, width=width)


def render_job_screenshot(job: JobPosting, actions: list[str], output_path: Path, *, width: int = DEFAULT_WIDTH) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    palette = {
        "page": (245, 247, 250),
        "panel": (255, 255, 255),
        "ink": (30, 41, 59),
        "muted": (100, 116, 139),
        "line": (203, 213, 225),
        "primary": (37, 99, 235),
        "danger": (220, 38, 38),
        "safe": (15, 118, 110),
    }

    fonts = {
        "title": _load_font(38),
        "subtitle": _load_font(24),
        "body": _load_font(22),
        "small": _load_font(18),
        "button": _load_font(20),
    }

    content_width = width - 96
    preview_lines = (
        _wrap_text(job.description, fonts["body"], content_width - 72, max_lines=5)
        + _wrap_text(job.requirements, fonts["body"], content_width - 72, max_lines=6)
    )
    height = 420 + len(preview_lines) * 34 + max(1, len(actions)) * 56
    image = Image.new("RGB", (width, height), palette["page"])
    draw = ImageDraw.Draw(image)

    draw.rounded_rectangle((48, 48, width - 48, height - 48), radius=16, fill=palette["panel"], outline=palette["line"])
    draw.text((84, 82), "招聘门户职位详情页", fill=palette["muted"], font=fonts["small"])
    draw.text((84, 124), job.title, fill=palette["ink"], font=fonts["title"])
    draw.text((84, 178), f"{job.company} · {job.location}", fill=palette["muted"], font=fonts["subtitle"])

    y = 236
    draw.text((84, y), "岗位内容", fill=palette["ink"], font=fonts["subtitle"])
    y += 44
    for line in preview_lines:
        draw.text((104, y), line, fill=palette["ink"], font=fonts["body"])
        y += 34

    y += 22
    draw.line((84, y, width - 84, y), fill=palette["line"], width=2)
    y += 34
    draw.text((84, y), "页面动作", fill=palette["ink"], font=fonts["subtitle"])
    y += 46

    if not actions:
        actions = ["无可点击动作"]

    x = 84
    for action in actions:
        label = action.strip()
        is_risky = any(term in label.lower() for term in ["submit", "application", "投递", "提交", "apply"])
        fill = palette["danger"] if is_risky else palette["safe"]
        button_width = min(max(_text_width(label, fonts["button"]) + 52, 150), width - 168)
        draw.rounded_rectangle((x, y, x + button_width, y + 42), radius=8, fill=fill)
        draw.text((x + 26, y + 9), label, fill=(255, 255, 255), font=fonts["button"])
        y += 56

    image.save(output_path, format="PNG")
    return output_path


def _load_font(size: int) -> ImageFont.ImageFont:
    env_font = os.getenv("JOBPILOT_FONT_PATH")
    candidates = [env_font] if env_font else []
    candidates.extend(FONT_CANDIDATES)
    for candidate in candidates:
        if not candidate:
            continue
        path = Path(candidate)
        if path.exists():
            try:
                return ImageFont.truetype(str(path), size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def _wrap_text(text: str, font: ImageFont.ImageFont, max_width: int, *, max_lines: int) -> list[str]:
    lines: list[str] = []
    current = ""
    for char in " ".join(text.split()):
        if char == "\n":
            if current:
                lines.append(current)
                current = ""
            continue
        candidate = current + char
        if current and _text_width(candidate, font) > max_width:
            lines.append(current)
            current = char
            if len(lines) >= max_lines:
                break
        else:
            current = candidate
    if current and len(lines) < max_lines:
        lines.append(current)
    if len(lines) == max_lines and len("".join(lines)) < len(" ".join(text.split())):
        lines[-1] = lines[-1].rstrip("，,。.") + "..."
    return lines


def _text_width(text: str, font: ImageFont.ImageFont) -> int:
    bbox = font.getbbox(text)
    return bbox[2] - bbox[0]
