#!/usr/bin/env python3
"""
KDP Expert MCP Server
Exposes web search and scraping tools for VS Code Copilot via the MCP protocol.
Run standalone: python mcp_server.py
"""

import sys
from pathlib import Path

# Ensure sibling modules are importable when VS Code spawns this as a subprocess
sys.path.insert(0, str(Path(__file__).parent))

from fastmcp import FastMCP
from tools.web_search import search_web, scrape_page, format_search_results
from tools.trusted_sources import add_source, list_sources

mcp = FastMCP(
    name="KDP Web Tools",
    instructions=(
        "Provides real-time web search and page scraping tools for book publishing research. "
        "Use web_search for general queries, scrape_webpage for specific URLs, and "
        "search_book_publishing_news for KDP/publishing-specific news."
    ),
)


@mcp.tool()
def web_search(query: str, num_results: int = 5) -> str:
    """
    Search the web using DuckDuckGo. Returns formatted results with titles, URLs, and snippets.

    Args:
        query: The search query.
        num_results: How many results to return (default 5, max 10).
    """
    results = search_web(query, min(num_results, 10))
    return format_search_results(results)


@mcp.tool()
def scrape_webpage(url: str) -> str:
    """
    Fetch and extract the main content of a webpage as clean Markdown text.

    Args:
        url: The full URL to fetch (must start with http:// or https://).
    """
    if not url.startswith(("http://", "https://")):
        return "Error: URL must start with http:// or https://"
    return scrape_page(url)


@mcp.tool()
def search_book_publishing_news(topic: str) -> str:
    """
    Search for the latest Amazon KDP news, publishing industry updates, or book marketing trends.

    Args:
        topic: The specific topic to research, e.g. 'KDP royalty rates 2026',
               'Amazon review policy changes', 'BookTok marketing strategy'.
    """
    query = f"Amazon KDP book publishing {topic} 2026"
    results = search_web(query, num_results=5)
    return format_search_results(results)


@mcp.tool()
def list_trusted_sources() -> str:
    """Return the user's list of trusted book/publishing research sources."""
    return list_sources()


@mcp.tool()
def add_trusted_source(url: str, name: str = "") -> str:
    """
    Permanently add a URL to the user's trusted sources list.

    Args:
        url: The URL to add (e.g. 'https://kindlepreneur.com').
        name: Optional display name for the source.
    """
    if not url.startswith(("http://", "https://")):
        return "Error: URL must start with http:// or https://"
    added = add_source(url, name)
    return f"Added '{name or url}' to trusted sources." if added else f"'{url}' is already in trusted sources."


if __name__ == "__main__":
    mcp.run()
