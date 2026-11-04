"""Web search (DuckDuckGo) and page scraping utilities."""

import requests
from bs4 import BeautifulSoup
from markdownify import markdownify
from duckduckgo_search import DDGS

from config import SEARCH_RESULTS_COUNT, MAX_PAGE_CONTENT_CHARS

_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    )
}


def search_web(query: str, num_results: int = SEARCH_RESULTS_COUNT) -> list[dict]:
    """
    Search the web using DuckDuckGo (no API key required).
    Returns a list of {title, url, snippet} dicts.
    """
    results = []
    try:
        with DDGS() as ddgs:
            for r in ddgs.text(query, max_results=num_results):
                results.append({
                    "title": r.get("title", ""),
                    "url": r.get("href", ""),
                    "snippet": r.get("body", ""),
                })
    except Exception as e:
        results.append({"title": "Search error", "url": "", "snippet": str(e)})
    return results


def scrape_page(url: str) -> str:
    """
    Fetch a webpage and return its main content as clean Markdown text.
    Truncates to MAX_PAGE_CONTENT_CHARS to stay within LLM context limits.
    """
    try:
        response = requests.get(url, headers=_HEADERS, timeout=15)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, "lxml")

        # Remove boilerplate elements
        for tag in soup(["script", "style", "nav", "footer", "header", "aside",
                          "form", "noscript", "iframe"]):
            tag.decompose()

        # Prefer semantic main content containers
        main_content = (
            soup.find("main")
            or soup.find("article")
            or soup.find(id="content")
            or soup.find(id="main")
            or soup.body
        )

        if not main_content:
            return "Could not extract page content."

        md = markdownify(str(main_content), heading_style="ATX", strip=["a", "img"])

        # Collapse excessive blank lines
        import re
        md = re.sub(r"\n{3,}", "\n\n", md).strip()

        return md[:MAX_PAGE_CONTENT_CHARS]

    except requests.RequestException as e:
        return f"Network error fetching {url}: {e}"
    except Exception as e:
        return f"Error scraping {url}: {e}"


def format_search_results(results: list[dict]) -> str:
    """Format a list of search result dicts into readable text for LLM injection."""
    if not results:
        return "No search results found."
    lines = ["**Live Web Search Results:**\n"]
    for i, r in enumerate(results, 1):
        lines.append(f"{i}. **{r['title']}**")
        if r["url"]:
            lines.append(f"   URL: {r['url']}")
        lines.append(f"   {r['snippet']}\n")
    return "\n".join(lines)
