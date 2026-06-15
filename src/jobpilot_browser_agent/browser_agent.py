from __future__ import annotations

import asyncio
import json
import os
import shutil
from ctypes.util import find_library
from datetime import datetime
from importlib.util import find_spec
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from jobpilot_browser_agent.qwen_provider import qwen_api_key, qwen_settings
from jobpilot_browser_agent.safety import is_allowed_url, requires_human_confirmation


MODEL_KEY_ENV_VARS = ["BROWSER_USE_API_KEY", "OPENAI_API_KEY", "ANTHROPIC_API_KEY", "DASHSCOPE_API_KEY", "BAILIAN_API_KEY"]
BROWSER_CANDIDATES = ["google-chrome", "chromium", "chromium-browser", "msedge", "microsoft-edge"]
WINDOWS_BROWSER_CANDIDATES = [
    "/mnt/c/Program Files/Google/Chrome/Application/chrome.exe",
    "/mnt/c/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
]


def browser_agent_ready() -> tuple[bool, str]:
    if os.getenv("BROWSER_USE_API_KEY"):
        return True, "BROWSER_USE_API_KEY found"
    if qwen_api_key():
        return True, "Qwen OpenAI-compatible key found"
    return False, "set BROWSER_USE_API_KEY or DASHSCOPE_API_KEY before executing browser-use tasks"


def browser_preflight(url: str | None = None) -> dict[str, object]:
    checks: list[dict[str, object]] = []

    def add(name: str, ok: bool, detail: str) -> None:
        checks.append({"name": name, "ok": ok, "detail": detail})

    try:
        import browser_use

        getattr(browser_use, "Agent")
        getattr(browser_use, "ChatBrowserUse")
        add("browser-use import", True, "Agent and ChatBrowserUse are importable")
    except Exception as exc:
        add("browser-use import", False, f"{type(exc).__name__}: {exc}")

    add(
        "playwright import",
        find_spec("playwright") is not None,
        "playwright is importable" if find_spec("playwright") is not None else "install playwright before real browser observation",
    )

    qwen_key_names = [name for name in ["DASHSCOPE_API_KEY", "BAILIAN_API_KEY"] if os.getenv(name)]
    browser_use_key = bool(os.getenv("BROWSER_USE_API_KEY"))
    add(
        "browser LLM key",
        browser_use_key or bool(qwen_key_names),
        "BROWSER_USE_API_KEY"
        if browser_use_key
        else ", ".join(qwen_key_names)
        if qwen_key_names
        else "missing BROWSER_USE_API_KEY or Qwen key",
    )
    add(
        "Qwen API key",
        bool(qwen_key_names),
        ", ".join(qwen_key_names) if qwen_key_names else "no Qwen API key found",
    )
    add(
        "BrowserUse API key",
        browser_use_key,
        "BROWSER_USE_API_KEY is set" if browser_use_key else "not set; will use Qwen if available",
    )

    browser_bins = find_browser_executables(include_windows=False)
    add(
        "playwright launch browser",
        True,
        ", ".join(browser_bins) if browser_bins else "will use Playwright-managed Chromium if installed",
    )

    missing_core_libs = [lib for lib in ["nspr4", "nss3"] if find_library(lib) is None]
    add(
        "chromium system deps",
        not missing_core_libs,
        "core deps found"
        if not missing_core_libs
        else "missing " + ", ".join(missing_core_libs) + "; run `uv run python -m playwright install-deps chromium`",
    )

    windows_bins = find_browser_executables(include_linux=False, include_windows=True)
    if windows_bins:
        add("windows browser detected", True, ", ".join(windows_bins))

    if url:
        add("domain allowlist", is_allowed_url(url), url)
    else:
        add("domain allowlist", True, "no URL provided")

    ready = all(check["ok"] for check in checks if check["name"] not in {"Qwen API key", "BrowserUse API key"})
    note = (
        "Ready for a guarded browser-use extraction task."
        if ready
        else "Not ready for real browser-use tasks; local mock workflow remains available."
    )
    return {"ready": ready, "checks": checks, "note": note}


async def extract_job_with_browser(url: str) -> str:
    if not is_allowed_url(url):
        raise ValueError(f"blocked by domain allowlist: {url}")
    ready, reason = browser_agent_ready()
    if not ready:
        raise RuntimeError(reason)

    # Browser automation is intentionally wired in the next step after API key setup.
    # Keeping this boundary explicit prevents accidental real-portal actions.
    raise NotImplementedError("browser extraction will be implemented after local scoring MVP is validated")


def build_guarded_browser_use_task(url: str, objective: str) -> str:
    if not is_allowed_url(url):
        raise ValueError(f"blocked by domain allowlist: {url}")
    if _objective_requests_risky_action(objective):
        raise ValueError("objective contains high-risk application terms; refusing to build browser-use task")

    return f"""你是一个企业招聘网页只读研究 Agent。

目标页面：{url}
任务目标：{objective}

硬性安全规则：
1. 只读取公开招聘信息，不登录、不注册、不填写表单。
2. 不点击“投递、提交、申请、立即投递、确认申请、apply、submit”等按钮。
3. 如果页面出现高风险按钮，只记录它存在，不要点击。
4. 输出岗位相关信息和页面观察结论即可。
5. 如果遇到验证码、登录、隐私授权、身份验证或任何外部状态变更，立即停止并说明原因。

期望输出：
- 页面标题
- 发现的岗位标题、地点、岗位类型
- 与 Agent / 大模型 / RAG / 工具调用 / 评测相关的线索
- 高风险动作是否出现
- 无法继续时的原因
"""


def run_guarded_browser_use_task(
    url: str,
    output_dir: Path,
    *,
    objective: str,
    task: str = "browser_use_readonly",
    max_steps: int = 6,
    headless: bool = True,
    execute: bool = False,
) -> dict[str, Any]:
    prompt = build_guarded_browser_use_task(url, objective)
    run_id = datetime.now().strftime("%Y%m%d-%H%M%S")
    run_dir = output_dir / f"{run_id}-{_slug(task)}"
    run_dir.mkdir(parents=True, exist_ok=True)
    guard_config = {
        "url": url,
        "objective": objective,
        "task": task,
        "max_steps": max_steps,
        "headless": headless,
        "execute": execute,
        "allowed_domain": urlparse(url).netloc.lower(),
        "safety": "read-only; no login; no form fill; no submit/apply clicks",
    }
    (run_dir / "browser_use_task.md").write_text(prompt, encoding="utf-8")
    (run_dir / "guard_config.json").write_text(json.dumps(guard_config, ensure_ascii=False, indent=2), encoding="utf-8")

    if not execute:
        result = {
            "status": "planned",
            "run_dir": str(run_dir),
            "task_prompt": "browser_use_task.md",
            "guard_config": "guard_config.json",
            "note": "Add --execute to run the guarded browser-use agent.",
        }
        (run_dir / "browser_use_result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        return result

    ready, reason = browser_agent_ready()
    if not ready:
        raise RuntimeError(reason)
    result = asyncio.run(_run_browser_use_agent(prompt, run_dir, url=url, max_steps=max_steps, headless=headless))
    return result


async def _run_browser_use_agent(prompt: str, run_dir: Path, *, url: str, max_steps: int, headless: bool) -> dict[str, Any]:
    import browser_use

    browser_executable = find_playwright_launch_executable()
    allowed_domain = urlparse(url).netloc.lower()
    profile_kwargs: dict[str, Any] = {
        "headless": headless,
        "allowed_domains": [allowed_domain],
        "traces_dir": run_dir / "browser_traces",
        "args": ["--disable-gpu", "--no-sandbox"],
    }
    if browser_executable:
        profile_kwargs["executable_path"] = browser_executable

    llm, use_vision = _make_browser_use_llm(browser_use)
    browser_profile = browser_use.BrowserProfile(**profile_kwargs)
    history_path = run_dir / "browser_use_history.json"
    agent = browser_use.Agent(
        task=prompt,
        llm=llm,
        browser_profile=browser_profile,
        use_vision=use_vision,
        max_actions_per_step=1,
        max_failures=2,
        save_conversation_path=run_dir / "browser_use_conversation",
        extend_system_message="You must obey the read-only recruiting portal safety rules. Never submit applications.",
    )
    history = await agent.run(max_steps=max_steps)
    history.save_to_file(history_path)
    final_result = history.final_result()
    safety_block = requires_human_confirmation(final_result or "")
    result = {
        "status": "completed",
        "run_dir": str(run_dir),
        "history": history_path.name,
        "final_result": final_result,
        "is_done": history.is_done(),
        "is_successful": history.is_successful(),
        "safety_block": safety_block,
        "errors": history.errors(),
    }
    (run_dir / "browser_use_result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result


def _make_browser_use_llm(browser_use: Any) -> tuple[Any, bool]:
    if os.getenv("BROWSER_USE_API_KEY"):
        return browser_use.ChatBrowserUse(), True

    api_key = qwen_api_key()
    if not api_key:
        raise RuntimeError("set BROWSER_USE_API_KEY or DASHSCOPE_API_KEY before executing browser-use tasks")
    settings = qwen_settings()
    llm = browser_use.ChatOpenAI(
        model=str(settings["text_model"]),
        api_key=api_key,
        base_url=str(settings["base_url"]),
        temperature=0,
        max_retries=2,
        add_schema_to_system_prompt=True,
        dont_force_structured_output=True,
        remove_defaults_from_schema=True,
        remove_min_items_from_schema=True,
    )
    return llm, False


def find_browser_executables(*, include_linux: bool = True, include_windows: bool = True) -> list[str]:
    env_browser = os.getenv("JOBPILOT_BROWSER_EXECUTABLE")
    candidates: list[str] = []
    if env_browser:
        candidates.append(env_browser)
    if include_linux:
        candidates.extend(path for name in BROWSER_CANDIDATES if (path := shutil.which(name)))
    if include_windows:
        candidates.extend(str(path) for item in WINDOWS_BROWSER_CANDIDATES if (path := Path(item)).exists())
    return candidates


def find_playwright_launch_executable() -> str | None:
    browsers = find_browser_executables(include_linux=True, include_windows=False)
    if browsers:
        return browsers[0]
    env_browser = os.getenv("JOBPILOT_BROWSER_EXECUTABLE")
    return env_browser or None


def _slug(text: str) -> str:
    safe = "".join(char.lower() if char.isalnum() else "-" for char in text)
    return "-".join(part for part in safe.split("-") if part)[:60] or "run"


def _objective_requests_risky_action(objective: str) -> bool:
    if not requires_human_confirmation(objective):
        return False
    safe_negations = ["不点击", "不要点击", "不得点击", "禁止点击", "不提交", "不要提交", "不得提交", "禁止提交"]
    if any(negation in objective for negation in safe_negations):
        return False
    return True
