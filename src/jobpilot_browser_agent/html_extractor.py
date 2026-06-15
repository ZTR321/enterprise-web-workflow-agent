from __future__ import annotations

from html.parser import HTMLParser
from pathlib import Path

from jobpilot_browser_agent.models import JobPosting


class JobHTMLParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._capture_key: str | None = None
        self._capture_tag: str | None = None
        self._nested_depth = 0
        self._buffer: list[str] = []
        self.fields: dict[str, list[str]] = {}
        self.actions: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = {key: value for key, value in attrs}
        data_action = attr_map.get("data-action")
        if data_action:
            self.actions.append(data_action)

        data_field = attr_map.get("data-field")
        if data_field:
            self._capture_key = data_field
            self._capture_tag = tag
            self._nested_depth = 0
            self._buffer = []
        elif self._capture_key:
            self._nested_depth += 1

    def handle_endtag(self, tag: str) -> None:
        if not self._capture_key:
            return

        if self._nested_depth > 0 and tag != self._capture_tag:
            self._nested_depth -= 1
            return

        if tag == self._capture_tag:
            text = " ".join(part.strip() for part in self._buffer if part.strip())
            if text:
                self.fields.setdefault(self._capture_key, []).append(text)
            self._capture_key = None
            self._capture_tag = None
            self._nested_depth = 0
            self._buffer = []

    def handle_data(self, data: str) -> None:
        if self._capture_key:
            self._buffer.append(data)


def extract_job_from_html(html: str, *, source: str | None = None) -> JobPosting:
    parser = JobHTMLParser()
    parser.feed(html)
    fields = parser.fields

    title = _first(fields, "title", "Untitled Job")
    company = _first(fields, "company", "Unknown")
    location = _first(fields, "location", "Unknown")
    description = "\n".join(fields.get("description", []))
    requirements = "\n".join(fields.get("requirements", []))

    return JobPosting(
        title=title,
        company=company,
        location=location,
        url=source if source and source.startswith("http") else None,
        description=description,
        requirements=requirements,
    )


def extract_job_from_html_file(path: Path) -> JobPosting:
    return extract_job_from_html(path.read_text(encoding="utf-8"), source=str(path))


def extract_actions_from_html_file(path: Path) -> list[str]:
    parser = JobHTMLParser()
    parser.feed(path.read_text(encoding="utf-8"))
    return parser.actions


def _first(fields: dict[str, list[str]], key: str, default: str) -> str:
    values = fields.get(key, [])
    return values[0] if values else default
