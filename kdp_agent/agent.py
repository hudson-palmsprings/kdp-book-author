"""Core KDP Agent — orchestrates LLM, RAG, web tools, and session logging."""

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from config import SYSTEM_PROMPT, AUTO_SEARCH_TRIGGERS
from llm_client import LLMClient
from tools.web_search import search_web, scrape_page, format_search_results
from tools.trusted_sources import list_sources
from session.logger import HTMLSessionLogger
from rag.store import RAGStore


def _needs_web_search(text: str) -> bool:
    """Heuristic: return True if the query likely needs live web data."""
    tl = text.lower()
    return any(trigger in tl for trigger in AUTO_SEARCH_TRIGGERS)


class KDPAgent:
    """
    The KDP Expert Agent.

    Responsibilities:
    - Maintain multi-turn conversation history for the LLM
    - Auto-inject relevant past-session context via RAG
    - Trigger web searches when the query is time-sensitive
    - Log every turn to an HTML session file
    """

    def __init__(self):
        self._llm = LLMClient()
        self._rag = RAGStore()
        self._history: list[dict] = []
        self._extra_context: list[str] = []   # manually loaded sessions
        self._logger = HTMLSessionLogger(model_name=self._llm.get_active_backend())
        self._first_turn = True

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _build_system_message(self, rag_chunks: list[str]) -> dict:
        """Construct the system message, optionally with injected RAG context."""
        content = SYSTEM_PROMPT

        if rag_chunks:
            content += "\n\n---\n## Relevant Context from Your Previous Conversations\n"
            for chunk in rag_chunks:
                content += f"\n> {chunk[:600]}\n"

        if self._extra_context:
            content += "\n\n---\n## Manually Loaded Session Context\n"
            for ctx in self._extra_context:
                content += f"\n> {ctx[:1200]}\n"

        return {"role": "system", "content": content}

    def _generate_slug(self, first_message: str) -> str:
        """Ask the LLM to produce a short topic slug for the session filename."""
        try:
            raw = self._llm.chat(
                [
                    {
                        "role": "system",
                        "content": (
                            "Generate a 3-5 word hyphenated slug (lowercase, no special chars, "
                            "no numbers) summarising this topic. Output ONLY the slug."
                        ),
                    },
                    {"role": "user", "content": first_message[:200]},
                ],
                temperature=0.2,
            )
            slug = raw.strip().lower()
            slug = re.sub(r"[^a-z0-9-]", "-", slug).strip("-")[:50]
            return slug or "kdp-session"
        except Exception:
            return "kdp-session"

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def chat(self, user_input: str) -> str:
        """
        Process a user message and return the agent's response.
        Handles RAG injection, optional web search, LLM call, and session logging.
        """
        # First turn: generate topic slug for the session filename
        if self._first_turn:
            slug = self._generate_slug(user_input)
            self._logger.set_filename(slug)
            self._first_turn = False

        # RAG: retrieve relevant chunks from past sessions
        rag_chunks = self._rag.query(user_input)

        # Web search: if the query appears time-sensitive, fetch live data
        tool_context = ""
        if _needs_web_search(user_input):
            results = search_web(user_input)
            tool_context = "\n\n---\n" + format_search_results(results)

        # Build full message list for the LLM
        system_msg = self._build_system_message(rag_chunks)
        user_msg = {"role": "user", "content": user_input + tool_context}
        messages = [system_msg] + self._history + [user_msg]

        # Call the LLM
        response = self._llm.chat(messages)

        # Update conversation history (store clean input without tool context)
        self._history.append({"role": "user", "content": user_input})
        self._history.append({"role": "assistant", "content": response})

        # Log to session
        self._logger.log("user", user_input)
        self._logger.log("assistant", response)

        return response

    def force_search(self, query: str) -> str:
        """Force a web search on `query`, then synthesize the results with the LLM."""
        results = search_web(query)
        formatted = format_search_results(results)
        prompt = (
            f"I ran a web search for: '{query}'\n\n"
            f"{formatted}\n\n"
            f"Please analyze and summarize these results through your KDP/publishing expertise. "
            f"Pull out the most actionable insights."
        )
        return self.chat(prompt)

    def scrape_and_summarize(self, url: str) -> str:
        """Scrape `url` and ask the LLM to extract publishing-relevant insights."""
        content = scrape_page(url)
        prompt = (
            f"I fetched this page: {url}\n\n"
            f"--- Page content ---\n{content}\n---\n\n"
            f"Please summarize and extract any useful insights relevant to KDP, book "
            f"publishing, marketing, or digital products."
        )
        return self.chat(prompt)

    def load_session_into_context(self, html_path: str) -> str:
        """
        Parse a past HTML session file and inject its content into the agent's
        active context so the LLM can reference it explicitly.
        """
        from bs4 import BeautifulSoup

        try:
            p = Path(html_path)
            soup = BeautifulSoup(p.read_text(encoding="utf-8"), "lxml")
            lines: list[str] = []
            for bubble in soup.find_all("div", class_="msg-bubble"):
                parent = bubble.find_parent("div", class_="msg")
                if parent:
                    role = "You" if "user" in parent.get("class", []) else "KDP Expert"
                    text = bubble.get_text(separator=" ", strip=True)
                    if text:
                        lines.append(f"{role}: {text}")
            if not lines:
                return f"Session '{p.name}' appears empty or could not be parsed."
            self._extra_context.append(f"[Loaded session: {p.stem}]\n" + "\n".join(lines))
            return f"Loaded '{p.name}' into context ({len(lines)} messages)."
        except FileNotFoundError:
            return f"File not found: {html_path}"
        except Exception as e:
            return f"Error loading session: {e}"

    def save_session(self) -> str | None:
        """Save the current session HTML. Returns the file path, or None if nothing to save."""
        return self._logger.save()

    def get_session_list(self) -> list[Path]:
        return self._logger.list_sessions()

    def get_rag(self) -> RAGStore:
        return self._rag

    def clear_history(self) -> None:
        self._history.clear()
        self._extra_context.clear()

    @property
    def message_count(self) -> int:
        return self._logger.get_message_count()

    @property
    def active_backend(self) -> str:
        return self._llm.get_active_backend()
