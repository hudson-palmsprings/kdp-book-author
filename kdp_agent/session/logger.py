"""HTML session logger — saves each chat as a named, styled HTML file."""

import re
from datetime import datetime
from pathlib import Path

from jinja2 import Environment, select_autoescape
from slugify import slugify

from config import SESSIONS_DIR

# ---------------------------------------------------------------------------
# HTML template (inline — no separate file dependency)
# ---------------------------------------------------------------------------
_TEMPLATE_SRC = """\
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{{ title }}</title>
  <style>
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      font-family: 'Segoe UI', Tahoma, Geneva, sans-serif;
      background: #0f0f1a;
      color: #e0e0f0;
      padding: 24px 16px;
      line-height: 1.6;
    }
    .session-header {
      background: #16213e;
      border-radius: 12px;
      padding: 20px 24px;
      margin-bottom: 28px;
      border-left: 4px solid #7c3aed;
      max-width: 900px;
      margin-left: auto;
      margin-right: auto;
    }
    .session-header h1 { color: #a78bfa; font-size: 1.35rem; margin-bottom: 8px; }
    .session-header .meta { color: #888; font-size: 0.82rem; }
    .messages { max-width: 900px; margin: 0 auto; }
    .msg { margin-bottom: 18px; display: flex; flex-direction: column; }
    .msg.user { align-items: flex-end; }
    .msg.assistant { align-items: flex-start; }
    .role-label { font-size: 0.72rem; color: #666; margin-bottom: 4px; padding: 0 6px; }
    .msg.user .role-label { text-align: right; }
    .msg-bubble {
      max-width: 82%;
      padding: 14px 18px;
      border-radius: 16px;
      white-space: pre-wrap;
      word-wrap: break-word;
      font-size: 0.95rem;
    }
    .msg.user .msg-bubble {
      background: #4c1d95;
      color: #ede9fe;
      border-bottom-right-radius: 4px;
    }
    .msg.assistant .msg-bubble {
      background: #1a2f4a;
      color: #e2e8f0;
      border-bottom-left-radius: 4px;
    }
    .timestamp { font-size: 0.68rem; color: #555; margin-top: 4px; padding: 0 6px; }
    .msg.user .timestamp { text-align: right; }
    hr { border: none; border-top: 1px solid #2a2a3e; margin: 8px 0; }
  </style>
</head>
<body>
<div class="session-header">
  <h1>{{ title }}</h1>
  <div class="meta">
    Started: {{ started_at }} &nbsp;|&nbsp;
    Model: {{ model }} &nbsp;|&nbsp;
    Messages: {{ message_count }}
  </div>
</div>
<div class="messages">
{% for msg in messages %}
<div class="msg {{ msg.role }}">
  <div class="role-label">{{ 'You' if msg.role == 'user' else 'KDP Expert' }}</div>
  <div class="msg-bubble">{{ msg.content }}</div>
  <div class="timestamp">{{ msg.timestamp }}</div>
</div>
{% endfor %}
</div>
</body>
</html>
"""

_jinja_env = Environment(autoescape=select_autoescape(["html"]))
_template = _jinja_env.from_string(_TEMPLATE_SRC)


class HTMLSessionLogger:
    """
    Accumulates chat messages and saves them as a styled HTML file.
    The filename is derived from the first user message (via a LLM-generated slug)
    and looks like: 2026-05-16_14-30_kdp-keyword-research.html
    """

    def __init__(self, model_name: str = ""):
        self._messages: list[dict] = []
        self._started_at = datetime.now()
        self._filepath: Path | None = None
        self._model_name = model_name

    # ------------------------------------------------------------------
    # Filename / path
    # ------------------------------------------------------------------

    def set_filename(self, slug: str) -> str:
        """Set the session filename from a topic slug. Returns the full path string."""
        ts = self._started_at.strftime("%Y-%m-%d_%H-%M")
        safe_slug = re.sub(r"[^a-z0-9-]", "", slug.lower())[:50] or "kdp-session"
        self._filepath = SESSIONS_DIR / f"{ts}_{safe_slug}.html"
        return str(self._filepath)

    def set_filename_from_text(self, text: str) -> str:
        """Derive slug directly from raw text (fallback when LLM slug isn't available)."""
        slug = slugify(text[:80], max_length=50, separator="-")
        return self.set_filename(slug or "kdp-session")

    # ------------------------------------------------------------------
    # Logging
    # ------------------------------------------------------------------

    def log(self, role: str, content: str) -> None:
        """Append a message to the in-memory log."""
        self._messages.append({
            "role": role,
            "content": content,
            "timestamp": datetime.now().strftime("%H:%M:%S"),
        })

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------

    def save(self) -> str | None:
        """Render and write the HTML file. Returns the path, or None if nothing to save."""
        if not self._messages:
            return None

        # Auto-generate a filename from the first user message if not set yet
        if self._filepath is None:
            first_user = next(
                (m["content"] for m in self._messages if m["role"] == "user"),
                "kdp-session",
            )
            self.set_filename_from_text(first_user)

        title_readable = (
            self._filepath.stem.split("_", 2)[-1].replace("-", " ").title()
        )

        html = _template.render(
            title=f"KDP Agent — {title_readable}",
            started_at=self._started_at.strftime("%Y-%m-%d %H:%M"),
            model=self._model_name,
            message_count=len(self._messages),
            messages=self._messages,
        )

        self._filepath.parent.mkdir(parents=True, exist_ok=True)
        self._filepath.write_text(html, encoding="utf-8")
        return str(self._filepath)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def list_sessions(self) -> list[Path]:
        """Return all saved HTML sessions, newest first."""
        return sorted(SESSIONS_DIR.glob("*.html"), reverse=True)

    def get_message_count(self) -> int:
        return len(self._messages)

    def get_filepath(self) -> Path | None:
        return self._filepath
