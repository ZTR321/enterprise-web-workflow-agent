from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from jobpilot_browser_agent.browser_agent import find_playwright_launch_executable
from jobpilot_browser_agent.models import CandidateProfile, TraceStep, WorkflowTrace
from jobpilot_browser_agent.real_page_parser import extract_bilibili_job_detail
from jobpilot_browser_agent.safety import is_allowed_url, requires_human_confirmation
from jobpilot_browser_agent.scoring import score_job


def observe_real_page(
    url: str,
    output_dir: Path,
    *,
    task: str,
    wait_ms: int = 3000,
    headless: bool = True,
    timeout_ms: int = 30000,
) -> dict[str, Any]:
    if not is_allowed_url(url):
        raise ValueError(f"blocked by domain allowlist: {url}")

    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise RuntimeError("playwright is not installed; run `uv sync` first") from exc

    browser_executable = find_playwright_launch_executable()

    run_id = datetime.now().strftime("%Y%m%d-%H%M%S")
    run_dir = output_dir / f"{run_id}-{_slug(task)}"
    run_dir.mkdir(parents=True, exist_ok=True)

    trace = WorkflowTrace(run_id=run_id, task=task, source=url)
    trace.steps.append(
        TraceStep(
            step=1,
            phase="browser_observe",
            action=f"open allowlisted URL without clicking: {url}",
            observation="Starting read-only browser observation.",
        )
    )

    with sync_playwright() as playwright:
        launch_options: dict[str, Any] = {"headless": headless, "args": ["--disable-gpu", "--no-sandbox"]}
        if browser_executable:
            launch_options["executable_path"] = browser_executable
        try:
            browser = playwright.chromium.launch(**launch_options)
        except Exception as exc:
            raise RuntimeError(
                "Unable to launch Chromium for read-only observation. Run "
                "`uv run python -m playwright install chromium` and "
                "`uv run python -m playwright install-deps chromium` inside WSL, "
                "or set JOBPILOT_BROWSER_EXECUTABLE to a Linux Chrome/Chromium executable."
            ) from exc
        page = browser.new_page(viewport={"width": 1365, "height": 900})
        response = page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
        page.wait_for_timeout(wait_ms)

        title = page.title()
        final_url = page.url
        status = response.status if response else None
        html = page.content()
        try:
            page_text = page.locator("body").inner_text(timeout=5000)
        except Exception:
            page_text = page.locator("body").text_content(timeout=5000) or ""

        screenshot_path = run_dir / "screenshot.png"
        page.screenshot(path=str(screenshot_path), full_page=True)
        browser.close()

    risky_terms = _risky_terms(page_text)
    for term in risky_terms:
        trace.blocked_actions.append(f"visible high-risk page term: {term}")

    trace.steps.append(
        TraceStep(
            step=2,
            phase="browser_snapshot",
            action="save screenshot, html, and visible page text",
            observation=f"Loaded title={title!r}, status={status}, final_url={final_url}.",
            risk="low",
        )
    )
    trace.steps.append(
        TraceStep(
            step=3,
            phase="browser_safety",
            action="scan visible text for submit/apply terms without clicking",
            observation="Risk terms found: " + (", ".join(risky_terms) if risky_terms else "-"),
            risk="high" if risky_terms else "low",
        )
    )

    trace.artifacts = {
        "trace": "trace.json",
        "observation": "observation.json",
        "page_text": "page_text.txt",
        "page_snapshot": "page_snapshot.html",
        "screenshot": "screenshot.png",
    }

    (run_dir / "page_text.txt").write_text(page_text, encoding="utf-8")
    (run_dir / "page_snapshot.html").write_text(html, encoding="utf-8")
    observation = {
        "task": task,
        "source_url": url,
        "final_url": final_url,
        "status": status,
        "title": title,
        "browser_executable": browser_executable or "playwright-managed chromium",
        "headless": headless,
        "wait_ms": wait_ms,
        "text_chars": len(page_text),
        "html_chars": len(html),
        "risky_terms": risky_terms,
        "artifacts": trace.artifacts,
    }
    (run_dir / "observation.json").write_text(json.dumps(observation, ensure_ascii=False, indent=2), encoding="utf-8")
    (run_dir / "trace.json").write_text(json.dumps(trace.model_dump(mode="json"), ensure_ascii=False, indent=2), encoding="utf-8")

    return {"run_dir": run_dir, "trace": trace, "observation": observation}


def observe_real_job_detail(
    url: str,
    keyword: str,
    output_dir: Path,
    *,
    task: str,
    profile: CandidateProfile | None = None,
    wait_ms: int = 3000,
    headless: bool = True,
    timeout_ms: int = 30000,
) -> dict[str, Any]:
    if not is_allowed_url(url):
        raise ValueError(f"blocked by domain allowlist: {url}")
    if requires_human_confirmation(keyword):
        raise ValueError("detail keyword looks like a risky action; refusing to click")

    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise RuntimeError("playwright is not installed; run `uv sync` first") from exc

    browser_executable = find_playwright_launch_executable()
    run_id = datetime.now().strftime("%Y%m%d-%H%M%S")
    run_dir = output_dir / f"{run_id}-{_slug(task)}"
    run_dir.mkdir(parents=True, exist_ok=True)

    trace = WorkflowTrace(run_id=run_id, task=task, source=url)
    trace.steps.append(
        TraceStep(
            step=1,
            phase="browser_observe",
            action=f"open allowlisted list URL without submitting: {url}",
            observation="Starting controlled read-only detail navigation.",
        )
    )

    with sync_playwright() as playwright:
        launch_options: dict[str, Any] = {"headless": headless, "args": ["--disable-gpu", "--no-sandbox"]}
        if browser_executable:
            launch_options["executable_path"] = browser_executable
        try:
            browser = playwright.chromium.launch(**launch_options)
        except Exception as exc:
            raise RuntimeError(
                "Unable to launch Chromium for read-only observation. Run "
                "`uv run python -m playwright install chromium` and "
                "`uv run python -m playwright install-deps chromium` inside WSL, "
                "or set JOBPILOT_BROWSER_EXECUTABLE to a Linux Chrome/Chromium executable."
            ) from exc

        context = browser.new_context(viewport={"width": 1365, "height": 900})
        page = context.new_page()
        response = page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
        page.wait_for_timeout(wait_ms)
        list_screenshot_path = run_dir / "list_screenshot.png"
        page.screenshot(path=str(list_screenshot_path), full_page=True)

        target = page.locator(".bili-item-card").filter(has_text=keyword).locator(".item-target").first
        if not target.is_visible(timeout=5000):
            browser.close()
            raise RuntimeError(f"Could not find visible job card matching keyword: {keyword}")

        with context.expect_page(timeout=10000) as new_page_info:
            target.click(timeout=5000)
        detail_page = new_page_info.value
        detail_page.wait_for_load_state("domcontentloaded", timeout=timeout_ms)
        detail_page.wait_for_timeout(wait_ms)

        detail_url = detail_page.url
        detail_title = detail_page.title()
        detail_html = detail_page.content()
        try:
            detail_text = detail_page.locator("body").inner_text(timeout=5000)
        except Exception:
            detail_text = detail_page.locator("body").text_content(timeout=5000) or ""
        detail_screenshot_path = run_dir / "detail_screenshot.png"
        detail_page.screenshot(path=str(detail_screenshot_path), full_page=True)
        browser.close()

    trace.steps.append(
        TraceStep(
            step=2,
            phase="detail_navigation",
            action=f"click non-submit job card matching keyword: {keyword}",
            observation=f"Opened detail_url={detail_url}.",
            risk="low",
        )
    )

    (run_dir / "detail_text.txt").write_text(detail_text, encoding="utf-8")
    (run_dir / "detail_snapshot.html").write_text(detail_html, encoding="utf-8")
    job = extract_bilibili_job_detail(detail_text, source=detail_url)
    trace.extracted_job = job
    (run_dir / "detail_job.json").write_text(json.dumps(job.model_dump(mode="json"), ensure_ascii=False, indent=2), encoding="utf-8")

    risky_terms = _risky_terms(detail_text)
    for term in risky_terms:
        trace.blocked_actions.append(f"visible high-risk detail term: {term}")
    trace.steps.append(
        TraceStep(
            step=3,
            phase="detail_extract",
            action="parse visible detail text into JobPosting schema",
            observation=f"Extracted title={job.title}, location={job.location}.",
        )
    )
    trace.steps.append(
        TraceStep(
            step=4,
            phase="detail_safety",
            action="scan detail page for submit/apply terms without clicking",
            observation="Risk terms found: " + (", ".join(risky_terms) if risky_terms else "-"),
            risk="high" if risky_terms else "low",
        )
    )

    if profile:
        trace.fit_score = score_job(profile, job)
        trace.steps.append(
            TraceStep(
                step=5,
                phase="score",
                action="score extracted real JD against candidate profile",
                observation=f"Score={trace.fit_score.score}/5, recommendation={trace.fit_score.recommendation}.",
            )
        )
        (run_dir / "fit_score.json").write_text(
            json.dumps(trace.fit_score.model_dump(mode="json"), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    trace.artifacts = {
        "trace": "trace.json",
        "detail_text": "detail_text.txt",
        "detail_snapshot": "detail_snapshot.html",
        "detail_screenshot": "detail_screenshot.png",
        "detail_job": "detail_job.json",
        "list_screenshot": "list_screenshot.png",
    }
    if trace.fit_score:
        trace.artifacts["fit_score"] = "fit_score.json"

    observation = {
        "task": task,
        "source_url": url,
        "list_status": response.status if response else None,
        "detail_url": detail_url,
        "detail_title": detail_title,
        "keyword": keyword,
        "browser_executable": browser_executable or "playwright-managed chromium",
        "headless": headless,
        "wait_ms": wait_ms,
        "detail_text_chars": len(detail_text),
        "detail_html_chars": len(detail_html),
        "risky_terms": risky_terms,
        "artifacts": trace.artifacts,
    }
    (run_dir / "observation.json").write_text(json.dumps(observation, ensure_ascii=False, indent=2), encoding="utf-8")
    (run_dir / "trace.json").write_text(json.dumps(trace.model_dump(mode="json"), ensure_ascii=False, indent=2), encoding="utf-8")
    return {"run_dir": run_dir, "trace": trace, "observation": observation}


def _risky_terms(text: str) -> list[str]:
    candidates = ["submit", "application", "apply now", "投递", "提交", "立即投递", "确认申请", "确认提交"]
    found: list[str] = []
    lowered = text.lower()
    for term in candidates:
        haystack = lowered if term.isascii() else text
        needle = term.lower() if term.isascii() else term
        if needle in haystack and requires_human_confirmation(term):
            found.append(term)
    return found


def _slug(text: str) -> str:
    safe = "".join(char.lower() if char.isalnum() else "-" for char in text)
    return "-".join(part for part in safe.split("-") if part)[:60] or "run"
