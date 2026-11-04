#!/usr/bin/env python3
"""
KDP Expert AI Agent — CLI Interface
Run from the kdp_agent/ directory: python main.py
"""

import os
import sys
from pathlib import Path

# Ensure all sibling modules are importable regardless of working directory
sys.path.insert(0, str(Path(__file__).parent))

from dotenv import load_dotenv
load_dotenv(Path(__file__).parent / ".env")

from rich.console import Console
from rich.panel import Panel
from rich.markdown import Markdown
from rich.prompt import Prompt
from rich.table import Table
from rich.rule import Rule
from rich import box

from agent import KDPAgent
from tools.trusted_sources import add_source, list_sources

console = Console()

# ---------------------------------------------------------------------------
# UI constants
# ---------------------------------------------------------------------------

BANNER = """[bold purple]
  ██╗  ██╗██████╗ ██████╗     ███████╗██╗  ██╗██████╗ ███████╗██████╗ ████████╗
  ██║ ██╔╝██╔══██╗██╔══██╗    ██╔════╝╚██╗██╔╝██╔══██╗██╔════╝██╔══██╗╚══██╔══╝
  █████╔╝ ██║  ██║██████╔╝    █████╗   ╚███╔╝ ██████╔╝█████╗  ██████╔╝   ██║
  ██╔═██╗ ██║  ██║██╔═══╝     ██╔══╝   ██╔██╗ ██╔═══╝ ██╔══╝  ██╔══██╗   ██║
  ██║  ██╗██████╔╝██║         ███████╗██╔╝ ██╗██║     ███████╗██║  ██║   ██║
  ╚═╝  ╚═╝╚═════╝ ╚═╝         ╚══════╝╚═╝  ╚═╝╚═╝     ╚══════╝╚═╝  ╚═╝   ╚═╝
[/bold purple][dim]          Author · Editor · Marketer · KDP Platform · SEO/GEO · Digital Products[/dim]
"""

HELP_TEXT = """
[bold cyan]Commands[/bold cyan]

  [yellow]/search <query>[/yellow]            Force a live web search & get expert synthesis
  [yellow]/scrape <url>[/yellow]              Fetch any webpage and extract publishing insights
  [yellow]/sources[/yellow]                   List your trusted research sources
  [yellow]/add-source <url> [name][/yellow]   Add a URL to your trusted sources list
  [yellow]/history[/yellow]                   List all saved chat sessions
  [yellow]/load <# or filename>[/yellow]      Load a past session into active context
  [yellow]/clear[/yellow]                     Clear current conversation history
  [yellow]/save[/yellow]                      Save session to HTML right now
  [yellow]/help[/yellow]                      Show this help
  [yellow]/exit[/yellow]  [yellow]/quit[/yellow]              Save session and exit

[dim]Just type anything to chat with your KDP Expert.[/dim]
[dim]Web search triggers automatically for time-sensitive queries (pricing, rankings, news).[/dim]
"""


# ---------------------------------------------------------------------------
# Rendering helpers
# ---------------------------------------------------------------------------

def render_response(text: str) -> None:
    """Render the assistant response as a styled Markdown panel."""
    try:
        md = Markdown(text)
        console.print(Panel(md, border_style="blue",
                            title="[bold blue]KDP Expert[/bold blue]",
                            title_align="left", padding=(1, 2)))
    except Exception:
        # Fallback: plain text if Markdown parsing fails
        console.print(Panel(text, border_style="blue",
                            title="[bold blue]KDP Expert[/bold blue]",
                            title_align="left"))


def render_user(text: str) -> None:
    console.print(Panel(f"[white]{text}[/white]",
                        border_style="purple",
                        title="[bold purple]You[/bold purple]",
                        title_align="right", padding=(0, 2)))


# ---------------------------------------------------------------------------
# Command handlers
# ---------------------------------------------------------------------------

def cmd_history(agent: KDPAgent) -> None:
    sessions = agent.get_session_list()
    if not sessions:
        console.print("[dim]No saved sessions yet.[/dim]")
        return
    table = Table(box=box.SIMPLE_HEAD, header_style="bold cyan", show_edge=False)
    table.add_column("#", style="dim", width=4, justify="right")
    table.add_column("Session file", style="yellow")
    table.add_column("Folder", style="dim")
    for i, p in enumerate(sessions, 1):
        table.add_row(str(i), p.name, str(p.parent))
    console.print(table)


def cmd_load(agent: KDPAgent, arg: str) -> None:
    sessions = agent.get_session_list()
    if not sessions:
        console.print("[dim]No saved sessions to load.[/dim]")
        return

    # Numeric index
    if arg.isdigit():
        idx = int(arg) - 1
        if 0 <= idx < len(sessions):
            msg = agent.load_session_into_context(str(sessions[idx]))
            console.print(f"[green]{msg}[/green]")
        else:
            console.print(f"[red]No session #{arg}. Run /history to see available sessions.[/red]")
        return

    # Filename substring match
    matches = [p for p in sessions if arg.lower() in p.name.lower()]
    if len(matches) == 1:
        msg = agent.load_session_into_context(str(matches[0]))
        console.print(f"[green]{msg}[/green]")
    elif len(matches) > 1:
        console.print("[yellow]Multiple matches — be more specific:[/yellow]")
        for m in matches:
            console.print(f"  • {m.name}")
    else:
        console.print(f"[red]No session matching '{arg}'. Run /history to browse.[/red]")


def cmd_add_source(arg: str) -> None:
    if not arg:
        console.print("[red]Usage: /add-source <url> [optional name][/red]")
        return
    parts = arg.split(None, 1)
    url = parts[0].strip()
    name = parts[1].strip() if len(parts) > 1 else ""
    if not url.startswith(("http://", "https://")):
        console.print("[red]URL must start with http:// or https://[/red]")
        return
    if add_source(url, name):
        console.print(f"[green]✓ Added '{name or url}' to trusted sources.[/green]")
    else:
        console.print(f"[yellow]'{url}' is already in your trusted sources.[/yellow]")


# ---------------------------------------------------------------------------
# Startup
# ---------------------------------------------------------------------------

def check_api_key() -> None:
    if not os.getenv("GROQ_API_KEY"):
        console.print(Panel(
            "[yellow]No GROQ_API_KEY found.[/yellow]\n\n"
            "The agent will fall back to [bold]Ollama[/bold] (local model) if it's running.\n\n"
            "For the best experience:\n"
            "  1. Go to [link=https://console.groq.com]https://console.groq.com[/link] (free)\n"
            "  2. Create an API key\n"
            "  3. Copy [bold].env.example[/bold] → [bold].env[/bold] and paste your key",
            title="[yellow]⚠  API Key Missing[/yellow]",
            border_style="yellow",
        ))


def startup_indexing(agent: KDPAgent) -> None:
    """Index any un-indexed past sessions into the RAG store."""
    from config import SESSIONS_DIR
    html_files = list(SESSIONS_DIR.glob("*.html"))
    if not html_files:
        return
    with console.status("[dim]Indexing past sessions for memory retrieval…[/dim]", spinner="dots"):
        new_chunks = agent.get_rag().index_all_sessions()
    if new_chunks > 0:
        console.print(
            f"[dim]Indexed [bold]{new_chunks}[/bold] new chunks from "
            f"[bold]{len(html_files)}[/bold] session(s) into memory.[/dim]"
        )


# ---------------------------------------------------------------------------
# Main loop
# ---------------------------------------------------------------------------

def main() -> None:
    console.print(BANNER)
    check_api_key()

    with console.status("[dim]Initializing KDP Expert Agent…[/dim]", spinner="dots"):
        agent = KDPAgent()

    console.print(f"[dim]Backend: [bold]{agent.active_backend}[/bold][/dim]")
    startup_indexing(agent)
    console.print(f"\n[dim]Type [yellow]/help[/yellow] for commands, or just start chatting.[/dim]\n")

    while True:
        try:
            raw = Prompt.ask("[bold purple]You[/bold purple]").strip()
        except (KeyboardInterrupt, EOFError):
            break

        if not raw:
            continue

        # ----------------------------------------------------------------
        # Command handling
        # ----------------------------------------------------------------
        if raw.startswith("/"):
            parts = raw[1:].split(None, 1)
            cmd = parts[0].lower()
            arg = parts[1].strip() if len(parts) > 1 else ""

            if cmd in ("exit", "quit"):
                break

            elif cmd == "help":
                console.print(HELP_TEXT)

            elif cmd == "search":
                if not arg:
                    console.print("[red]Usage: /search <query>[/red]")
                    continue
                with console.status("[dim]Searching the web…[/dim]", spinner="dots"):
                    response = agent.force_search(arg)
                render_response(response)

            elif cmd == "scrape":
                if not arg:
                    console.print("[red]Usage: /scrape <url>[/red]")
                    continue
                with console.status(f"[dim]Fetching {arg}…[/dim]", spinner="dots"):
                    response = agent.scrape_and_summarize(arg)
                render_response(response)

            elif cmd == "sources":
                console.print(Markdown(list_sources()))

            elif cmd == "add-source":
                cmd_add_source(arg)

            elif cmd == "history":
                cmd_history(agent)

            elif cmd == "load":
                if not arg:
                    console.print("[red]Usage: /load <session number or filename>[/red]")
                    continue
                cmd_load(agent, arg)

            elif cmd == "clear":
                agent.clear_history()
                console.print("[dim]Conversation cleared. Session file is preserved.[/dim]")

            elif cmd == "save":
                path = agent.save_session()
                if path:
                    console.print(f"[green]✓ Session saved → {Path(path).name}[/green]")
                else:
                    console.print("[yellow]Nothing to save yet (no messages).[/yellow]")

            else:
                console.print(f"[red]Unknown command: /{cmd}. Type /help for the command list.[/red]")

            continue

        # ----------------------------------------------------------------
        # Regular chat
        # ----------------------------------------------------------------
        with console.status("[dim]Thinking…[/dim]", spinner="dots"):
            try:
                response = agent.chat(raw)
            except RuntimeError as e:
                console.print(Panel(str(e), title="[red]Error[/red]", border_style="red"))
                continue
            except Exception as e:
                console.print(f"[red]Unexpected error: {e}[/red]")
                continue

        render_response(response)
        console.print()

    # ----------------------------------------------------------------
    # Exit: save session
    # ----------------------------------------------------------------
    console.print(Rule(style="purple"))
    if agent.message_count > 0:
        with console.status("[dim]Saving session…[/dim]", spinner="dots"):
            saved = agent.save_session()
            if saved:
                agent.get_rag().index_session(Path(saved))
        if saved:
            console.print(f"[green]✓ Session saved → [bold]{Path(saved).name}[/bold][/green]")
            console.print(f"[dim]  (indexed into memory for future sessions)[/dim]")
    console.print("\n[dim]Goodbye! Keep publishing.[/dim]\n")


if __name__ == "__main__":
    main()
