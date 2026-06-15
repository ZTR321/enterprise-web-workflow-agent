from __future__ import annotations

import os


DEFAULT_DASHSCOPE_BASE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1"
DEFAULT_QWEN_VISION_MODEL = "qwen3-vl-32b-thinking"
DEFAULT_QWEN_TEXT_MODEL = "qwen3.7-plus"
DEFAULT_QWEN_OMNI_MODEL = "qwen3.5-omni-plus-2026-03-15"
DEFAULT_QWEN_RERANK_MODEL = "qwen3-rerank"


def qwen_api_key() -> str:
    return os.getenv("DASHSCOPE_API_KEY") or os.getenv("BAILIAN_API_KEY") or ""


def qwen_settings() -> dict[str, str | bool]:
    api_key = qwen_api_key()
    return {
        "api_key_present": bool(api_key),
        "base_url": os.getenv("DASHSCOPE_BASE_URL", DEFAULT_DASHSCOPE_BASE_URL),
        "vision_model": os.getenv("QWEN_VISION_MODEL", DEFAULT_QWEN_VISION_MODEL),
        "text_model": os.getenv("QWEN_TEXT_MODEL", DEFAULT_QWEN_TEXT_MODEL),
        "omni_model": os.getenv("QWEN_OMNI_MODEL", DEFAULT_QWEN_OMNI_MODEL),
        "rerank_model": os.getenv("QWEN_RERANK_MODEL", DEFAULT_QWEN_RERANK_MODEL),
    }


def qwen_preflight() -> dict[str, object]:
    settings = qwen_settings()
    checks = [
        {
            "name": "DashScope API key",
            "ok": settings["api_key_present"],
            "detail": "DASHSCOPE_API_KEY or BAILIAN_API_KEY is set"
            if settings["api_key_present"]
            else "missing DASHSCOPE_API_KEY or BAILIAN_API_KEY",
        },
        {"name": "base URL", "ok": True, "detail": settings["base_url"]},
        {"name": "vision model", "ok": True, "detail": settings["vision_model"]},
        {"name": "text model", "ok": True, "detail": settings["text_model"]},
        {"name": "omni model", "ok": True, "detail": settings["omni_model"]},
        {"name": "rerank model", "ok": True, "detail": settings["rerank_model"]},
    ]
    return {
        "ready": bool(settings["api_key_present"]),
        "checks": checks,
        "settings": settings,
        "note": "Ready for Qwen text/vision calls."
        if settings["api_key_present"]
        else "Add DASHSCOPE_API_KEY to .env before Qwen calls.",
    }
