"""CRUD operations for the user's trusted sources list."""

import json
from config import TRUSTED_SOURCES_FILE


def load_sources() -> list[dict]:
    """Load the trusted sources list from disk."""
    if not TRUSTED_SOURCES_FILE.exists():
        return []
    with open(TRUSTED_SOURCES_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def _save_sources(sources: list[dict]) -> None:
    with open(TRUSTED_SOURCES_FILE, "w", encoding="utf-8") as f:
        json.dump(sources, f, indent=2, ensure_ascii=False)


def add_source(url: str, name: str = "") -> bool:
    """
    Add a new trusted source.
    Returns True if added, False if the URL already exists.
    """
    url = url.strip().rstrip("/")
    sources = load_sources()
    if any(s["url"].rstrip("/") == url for s in sources):
        return False
    sources.append({"url": url, "name": name.strip() or url})
    _save_sources(sources)
    return True


def remove_source(url: str) -> bool:
    """Remove a trusted source by URL. Returns True if removed."""
    url = url.strip().rstrip("/")
    sources = load_sources()
    new_sources = [s for s in sources if s["url"].rstrip("/") != url]
    if len(new_sources) == len(sources):
        return False
    _save_sources(new_sources)
    return True


def list_sources() -> str:
    """Return a formatted string listing all trusted sources."""
    sources = load_sources()
    if not sources:
        return "No trusted sources saved yet. Use `/add-source <url>` to add one."
    lines = ["**Trusted Sources:**\n"]
    for i, s in enumerate(sources, 1):
        lines.append(f"{i}. **{s['name']}**\n   {s['url']}")
    return "\n".join(lines)


def get_source_urls() -> list[str]:
    """Return just the list of trusted source URLs."""
    return [s["url"] for s in load_sources()]
