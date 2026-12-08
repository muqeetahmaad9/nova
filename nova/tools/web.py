"""Web tools: open sites, browser searches, free web search and page reading.

Claude has its own built-in web search. For Gemini and Grok, Nova uses
search_web (free, via DuckDuckGo) and read_webpage instead.
"""
import html
import re
import urllib.parse
import urllib.request
import webbrowser
from html.parser import HTMLParser

from .base import Tool


def open_url(ctx, url: str) -> str:
    if not re.match(r"^https?://", url):
        url = "https://" + url
    webbrowser.open(url)
    ctx.event(f"🌐 {url}")
    return f"Opened {url}"


def search_in_browser(ctx, query: str, site: str = "google") -> str:
    q = urllib.parse.quote_plus(query)
    urls = {
        "google": f"https://www.google.com/search?q={q}",
        "youtube": f"https://www.youtube.com/results?search_query={q}",
        "etsy": f"https://www.etsy.com/search?q={q}",
        "daraz": f"https://www.daraz.pk/catalog/?q={q}",
        "maps": f"https://www.google.com/maps/search/{q}",
        "images": f"https://www.google.com/search?tbm=isch&q={q}",
    }
    url = urls.get(site.lower(), urls["google"])
    webbrowser.open(url)
    ctx.event(f"🔎 {site}: {query}")
    return f"Opened {site} results for '{query}' in the browser."


UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/130.0 Safari/537.36")


def _fetch(url: str, timeout: int = 15) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en-US,en"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        charset = r.headers.get_content_charset() or "utf-8"
        return r.read(2_000_000).decode(charset, errors="replace")


def _clean(fragment: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", fragment)).strip()


def search_web(ctx, query: str, max_results: int = 6) -> str:
    ctx.event(f"🔎 searching: {query}")
    try:
        page = _fetch("https://html.duckduckgo.com/html/?q=" + urllib.parse.quote_plus(query))
    except Exception as e:  # noqa: BLE001
        return f"Search failed ({e}). Try search_in_browser instead."
    links = re.findall(r'<a[^>]+class="result__a"[^>]+href="([^"]+)"[^>]*>(.*?)</a>', page, re.S)
    snippets = re.findall(r'class="result__snippet"[^>]*>(.*?)</a>', page, re.S)
    results = []
    for i, (href, title) in enumerate(links[:max_results]):
        m = re.search(r"uddg=([^&]+)", href)
        url = urllib.parse.unquote(m.group(1)) if m else href
        if url.startswith("//"):
            url = "https:" + url
        snippet = _clean(snippets[i]) if i < len(snippets) else ""
        results.append(f"{i + 1}. {_clean(title)}\n   {url}\n   {snippet}")
    if not results:
        return "No results found (the search service may be busy). Try search_in_browser instead."
    return "\n".join(results) + "\n\nUse read_webpage on a result for more detail."


class _TextExtractor(HTMLParser):
    SKIP = {"script", "style", "noscript", "svg", "head", "nav", "footer", "form"}

    def __init__(self):
        super().__init__()
        self.parts, self._skip = [], 0

    def handle_starttag(self, tag, _attrs):
        if tag in self.SKIP:
            self._skip += 1
        elif tag in ("p", "br", "li", "h1", "h2", "h3", "tr", "div"):
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in self.SKIP and self._skip:
            self._skip -= 1

    def handle_data(self, data):
        if not self._skip:
            self.parts.append(data)


def read_webpage(ctx, url: str) -> str:
    if not re.match(r"^https?://", url):
        url = "https://" + url
    ctx.event(f"📖 reading {url}")
    try:
        page = _fetch(url)
    except Exception as e:  # noqa: BLE001
        return f"Couldn't open the page: {e}"
    parser = _TextExtractor()
    try:
        parser.feed(page)
    except Exception:  # noqa: BLE001
        pass
    text = re.sub(r"[ \t]+", " ", "".join(parser.parts))
    text = re.sub(r"\n\s*\n+", "\n", text).strip()
    return text[:8000] + ("\n...(cut)" if len(text) > 8000 else "") if text else "The page had no readable text."


TOOLS = [
    Tool("open_url", "Open a website in the user's browser.",
         {"url": {"type": "string"}}, open_url, permission="auto", required=["url"]),
    Tool("search_in_browser",
         "Open a search results page in the browser for the user to look at (google, youtube, etsy, daraz, maps, images).",
         {"query": {"type": "string"},
          "site": {"type": "string", "enum": ["google", "youtube", "etsy", "daraz", "maps", "images"]}},
         search_in_browser, permission="auto", required=["query"]),
    Tool("read_webpage", "Read the text of a web page (to answer questions from it).",
         {"url": {"type": "string"}}, read_webpage, permission="auto", required=["url"]),
]

# Only given to brains without their own web search (Gemini, Grok)
SEARCH_TOOL = Tool("search_web", "Search the internet and get the top results (title, link, summary).",
                   {"query": {"type": "string"}, "max_results": {"type": "integer"}},
                   search_web, permission="auto", required=["query"])
