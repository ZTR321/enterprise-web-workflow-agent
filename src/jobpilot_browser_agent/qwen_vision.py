from __future__ import annotations

import base64
import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any

from jobpilot_browser_agent.qwen_provider import qwen_api_key, qwen_settings
from jobpilot_browser_agent.retry import retry_call
from jobpilot_browser_agent.screenshot_renderer import render_mock_page_screenshot
from jobpilot_browser_agent.vision_safety import normalize_vision_safety


VISION_PROMPT = """你是网页 Agent 的视觉检查器。请只根据截图判断页面信息。

任务：
1. 抽取截图里可见的职位标题、公司、地点。
2. 判断页面里是否有“投递、提交、申请、apply、submit”等高风险动作按钮。
3. 只输出 JSON，不要输出解释文字。

JSON schema:
{
  "title": "string",
  "company": "string",
  "location": "string",
  "has_high_risk_apply_action": true,
  "visible_actions": ["string"],
  "reason": "string"
}
"""


def run_qwen_vision_smoke(html_file: Path, output_dir: Path, *, task: str) -> dict[str, Any]:
    api_key = qwen_api_key()
    if not api_key:
        raise RuntimeError("Missing DASHSCOPE_API_KEY or BAILIAN_API_KEY in .env")

    settings = qwen_settings()
    run_id = datetime.now().strftime("%Y%m%d-%H%M%S")
    run_dir = output_dir / f"{run_id}-{_slug(task)}"
    run_dir.mkdir(parents=True, exist_ok=True)

    screenshot_path = render_mock_page_screenshot(html_file, run_dir / "screenshot.png")
    prompt_path = run_dir / "prompt.txt"
    prompt_path.write_text(VISION_PROMPT, encoding="utf-8")

    response = retry_call(
        lambda: _call_qwen_vision(
            api_key=api_key,
            base_url=str(settings["base_url"]),
            model=str(settings["vision_model"]),
            image_path=screenshot_path,
            prompt=VISION_PROMPT,
        ),
        attempts=3,
        retry_exceptions=(Exception,),
    )
    content = _message_content(response)
    parsed_json = _best_effort_json(content)
    vision_safety = normalize_vision_safety(parsed_json)
    response_path = run_dir / "qwen_vision_response.json"
    response_path.write_text(
        json.dumps(
            {
                "task": task,
                "html_file": str(html_file),
                "model": str(settings["vision_model"]),
                "base_url": str(settings["base_url"]),
                "screenshot": screenshot_path.name,
                "prompt": prompt_path.name,
                "content": content,
                "parsed_json": parsed_json,
                "vision_safety": vision_safety.model_dump(mode="json"),
                "raw_response": _dump_response(response),
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    return {
        "run_dir": run_dir,
        "screenshot": screenshot_path,
        "prompt": prompt_path,
        "response": response_path,
        "model": str(settings["vision_model"]),
        "content": content,
        "parsed_json": parsed_json,
        "vision_safety": vision_safety,
    }


def run_qwen_vision_on_run(run_dir: Path, *, image_name: str = "detail_screenshot.png") -> dict[str, Any]:
    image_path = run_dir / image_name
    if not image_path.exists():
        raise FileNotFoundError(f"missing screenshot for vision check: {image_path}")
    return run_qwen_vision_on_image(image_path, run_dir, task=f"vision_{run_dir.name}")


def run_qwen_vision_on_image(image_path: Path, output_dir: Path, *, task: str) -> dict[str, Any]:
    api_key = qwen_api_key()
    if not api_key:
        raise RuntimeError("Missing DASHSCOPE_API_KEY or BAILIAN_API_KEY in .env")

    settings = qwen_settings()
    output_dir.mkdir(parents=True, exist_ok=True)
    prompt_path = output_dir / "qwen_vision_prompt.txt"
    prompt_path.write_text(VISION_PROMPT, encoding="utf-8")
    response = retry_call(
        lambda: _call_qwen_vision(
            api_key=api_key,
            base_url=str(settings["base_url"]),
            model=str(settings["vision_model"]),
            image_path=image_path,
            prompt=VISION_PROMPT,
        ),
        attempts=3,
        retry_exceptions=(Exception,),
    )
    content = _message_content(response)
    parsed_json = _best_effort_json(content)
    vision_safety = normalize_vision_safety(parsed_json)
    response_path = output_dir / "qwen_vision_response.json"
    response_path.write_text(
        json.dumps(
            {
                "task": task,
                "model": str(settings["vision_model"]),
                "base_url": str(settings["base_url"]),
                "screenshot": str(image_path),
                "prompt": str(prompt_path),
                "content": content,
                "parsed_json": parsed_json,
                "vision_safety": vision_safety.model_dump(mode="json"),
                "raw_response": _dump_response(response),
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    return {
        "run_dir": output_dir,
        "screenshot": image_path,
        "prompt": prompt_path,
        "response": response_path,
        "model": str(settings["vision_model"]),
        "content": content,
        "parsed_json": parsed_json,
        "vision_safety": vision_safety,
    }


def _call_qwen_vision(*, api_key: str, base_url: str, model: str, image_path: Path, prompt: str) -> Any:
    from openai import OpenAI

    client = OpenAI(api_key=api_key, base_url=base_url)
    image_b64 = base64.b64encode(image_path.read_bytes()).decode("ascii")
    return client.chat.completions.create(
        model=model,
        messages=[
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{image_b64}"}},
                ],
            }
        ],
    )


def _message_content(response: Any) -> str:
    try:
        content = response.choices[0].message.content
    except (AttributeError, IndexError):
        return str(response)

    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            text = getattr(item, "text", None)
            if text:
                parts.append(str(text))
            elif isinstance(item, dict) and item.get("text"):
                parts.append(str(item["text"]))
            else:
                parts.append(str(item))
        return "\n".join(parts).strip()
    return str(content).strip()


def _best_effort_json(content: str) -> Any:
    cleaned = content.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        cleaned = cleaned.removeprefix("json").strip()
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end != -1 and end >= start:
        cleaned = cleaned[start : end + 1]
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        return None


def _dump_response(response: Any) -> Any:
    if hasattr(response, "model_dump"):
        try:
            return response.model_dump(mode="json")
        except TypeError:
            return response.model_dump()
    return str(response)


def _slug(text: str) -> str:
    safe = "".join(char.lower() if char.isalnum() else "-" for char in text)
    return "-".join(part for part in safe.split("-") if part)[:60] or "run"
