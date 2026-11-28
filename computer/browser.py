"""Browser automation limited to safe http(s) URLs."""

from __future__ import annotations

import shutil
import subprocess
from urllib.parse import quote_plus, urlparse

from core.security import SecurityPolicy
from core.tooling import ToolResult

SEARCH_ENGINES = {
    "duckduckgo": "https://duckduckgo.com/?q={query}",
    "google": "https://www.google.com/search?q={query}",
    "bing": "https://www.bing.com/search?q={query}",
    "wikipedia": "https://{lang}.wikipedia.org/w/index.php?search={query}",
}


def _open_url(url: str) -> ToolResult:
    decision = SecurityPolicy().validate_url(url)
    if not decision.allowed:
        return ToolResult.fail(decision.reason)
    opener = shutil.which("xdg-open") or shutil.which("gio")
    if not opener:
        return ToolResult.fail("No desktop URL opener found (xdg-open or gio)")
    args = [opener, "open", url] if opener.endswith("gio") else [opener, url]
    try:
        subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True)
    except OSError as exc:
        return ToolResult.fail(f"Could not open URL: {exc}")
    host = urlparse(url).netloc
    return ToolResult.ok(f"Opened {host} in the default browser.", {"url": url})


def open_website(url: str) -> ToolResult:
    candidate = url.strip()
    if "://" not in candidate:
        candidate = "https://" + candidate
    return _open_url(candidate)


def search_web(query: str, engine: str = "duckduckgo", language: str = "en") -> ToolResult:
    query = str(query).strip()
    if not query:
        return ToolResult.fail("Search query cannot be empty")
    template = SEARCH_ENGINES.get(engine.lower(), SEARCH_ENGINES["duckduckgo"])
    url = template.format(query=quote_plus(query), lang=language or "en")
    result = _open_url(url)
    if result.success:
        result.message = f"Searching {engine} for '{query}'."
    return result


def open_new_tab(url: str) -> ToolResult:
    """xdg-open/gio opens a new tab in the running browser when supported."""
    return open_website(url)


def register_tools(registry) -> None:
    from core.tooling import Tool
    registry.register(Tool(
        "open_website", "Open an http(s) website in the default browser.",
        open_website, {"url": {"type": "string", "description": "Website URL or domain"}},
        examples=["open github.com", "open https://example.com"],
    ))
    registry.register(Tool(
        "search_web", "Search the internet in the default browser.",
        search_web,
        {"query": {"type": "string", "description": "Search terms"},
         "engine": {"type": "string", "description": "duckduckgo, google, bing or wikipedia", "default": "duckduckgo"},
         "language": {"type": "string", "description": "Language code for Wikipedia", "default": "en"}},
        examples=["search the web for python tips"],
    ))
    registry.register(Tool(
        "open_new_tab", "Open a URL in a new browser tab.",
        open_new_tab, {"url": {"type": "string", "description": "Website URL"}},
    ))
