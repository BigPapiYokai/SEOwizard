"""Site crawler v2: walks a website page by page.

Features:
- robots.txt aware (seed URL always fetched; discovered links respect robots.txt)
- sitemap.xml discovery/seeding
- capture response headers, size, content-type, final URL after redirects
- progress callback for live job status
- optional subdomain inclusion
"""

import asyncio
import time
from typing import Any, Callable, Dict, List, Optional, Tuple
from urllib import robotparser
from urllib.parse import urljoin, urlparse, urldefrag
import xml.etree.ElementTree as ET

import aiohttp
from bs4 import BeautifulSoup

from app.version import __version__

USER_AGENT = f"SEOwizard/{__version__} (+https://seowizard.local/bot)"
DEFAULT_MAX_PAGES = 60
DEFAULT_MAX_DEPTH = 3
CONCURRENCY = 6
REQUEST_TIMEOUT = 25
POLITE_DELAY = 0.2

NON_CRAWLABLE_EXTENSIONS = (
    ".pdf", ".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg", ".bmp", ".ico",
    ".css", ".js", ".woff", ".woff2", ".ttf", ".eot", ".otf",
    ".zip", ".rar", ".7z", ".tar", ".gz",
    ".mp4", ".mp3", ".wav", ".avi", ".mov", ".wmv", ".flv",
    ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx",
    ".xml", ".json", ".txt", ".csv", ".rss", ".atom",
)


class Crawler:
    """Breadth-first crawler restricted to a single domain (optionally subdomains)."""

    def __init__(
        self,
        start_url: str,
        max_pages: int = DEFAULT_MAX_PAGES,
        max_depth: int = DEFAULT_MAX_DEPTH,
        respect_robots: bool = True,
        include_sitemap: bool = True,
        include_subdomains: bool = False,
        on_progress: Optional[Callable[[int, int, str], None]] = None,
    ):
        self.start_url = start_url.strip().rstrip("/")
        if not self.start_url.startswith(("http://", "https://")):
            self.start_url = "https://" + self.start_url
        self.seed_url = self._normalize(self.start_url)
        parsed = urlparse(self.start_url)
        self.base_scheme = parsed.scheme or "https"
        self.base_domain = parsed.netloc
        # registrable-ish domain without port, for subdomain matching
        self.base_host = parsed.hostname or ""
        self.max_pages = max(1, min(int(max_pages or DEFAULT_MAX_PAGES), 1000))
        self.max_depth = max(0, min(int(max_depth or DEFAULT_MAX_DEPTH), 10))
        self.respect_robots = respect_robots
        self.include_sitemap = include_sitemap
        self.include_subdomains = include_subdomains
        self.on_progress = on_progress

        self.robot_parser = robotparser.RobotFileParser()
        self._robots_ready = False
        self.visited: set = set()
        self.queued: set = set()
        self.queue: List[Tuple[str, int]] = [(self.start_url, 0)]
        self.queued.add(self.seed_url)
        self.results: List[Dict[str, Any]] = []
        self.semaphore = asyncio.Semaphore(CONCURRENCY)
        self.blocked_by_robots = 0
        self.sitemap_urls_found = 0
        self.cancelled = False

    # ------------------------------------------------------------------ #
    # robots.txt
    # ------------------------------------------------------------------ #
    async def _load_robots(self, session: aiohttp.ClientSession) -> None:
        robots_url = f"{self.base_scheme}://{self.base_domain}/robots.txt"
        try:
            async with session.get(robots_url, timeout=10, headers={"User-Agent": USER_AGENT}) as resp:
                if resp.status == 200:
                    text = await resp.text(errors="ignore")
                    self.robot_parser.set_url(robots_url)
                    self.robot_parser.parse(text.splitlines())
                    # also capture sitemap hints from robots.txt
                    for line in text.splitlines():
                        if line.strip().lower().startswith("sitemap:"):
                            sm = line.split(":", 1)[1].strip()
                            if sm and sm not in self.queued:
                                self.queue.append((sm.rstrip("/"), 0))
                                self.queued.add(self._normalize(sm))
        except Exception:
            pass
        finally:
            self._robots_ready = True

    def _allowed(self, url: str) -> bool:
        if not self.respect_robots:
            return True
        if not self._robots_ready:
            return True
        try:
            return self.robot_parser.can_fetch(USER_AGENT, url)
        except Exception:
            return True

    # ------------------------------------------------------------------ #
    # sitemap
    # ------------------------------------------------------------------ #
    async def _load_sitemap(self, session: aiohttp.ClientSession) -> None:
        if not self.include_sitemap:
            return
        candidates = [
            f"{self.base_scheme}://{self.base_domain}/sitemap.xml",
            f"{self.base_scheme}://{self.base_domain}/sitemap_index.xml",
        ]
        for sm_url in candidates:
            try:
                async with session.get(sm_url, timeout=12, headers={"User-Agent": USER_AGENT}) as resp:
                    if resp.status != 200:
                        continue
                    text = await resp.text(errors="ignore")
                    if not text.strip():
                        continue
                    urls = self._parse_sitemap(text)
                    if urls:
                        self.sitemap_urls_found += len(urls)
                        for u in urls:
                            norm = self._normalize(u)
                            if norm not in self.queued and norm not in self.visited:
                                if self._is_internal(norm) and self._is_crawlable(norm):
                                    self.queue.append((norm, 1))
                                    self.queued.add(norm)
                        return
            except Exception:
                continue

    @staticmethod
    def _parse_sitemap(text: str) -> List[str]:
        urls: List[str] = []
        try:
            # Handle namespace-agnostic parsing
            root = ET.fromstring(text.encode("utf-8", "ignore") if isinstance(text, str) else text)
            for elem in root.iter():
                tag = elem.tag.rsplit("}", 1)[-1].lower()
                if tag == "loc" and elem.text and elem.text.strip():
                    urls.append(elem.text.strip())
                elif tag == "sitemap" and elem.text:
                    pass
        except Exception:
            # Fallback: extract <loc>...</loc> with regex-ish split
            import re
            urls = re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", text, re.I)
        return urls

    # ------------------------------------------------------------------ #
    # url helpers
    # ------------------------------------------------------------------ #
    def _normalize(self, url: str) -> str:
        url, _ = urldefrag(url or "")
        parsed = urlparse(url)
        if not parsed.scheme:
            # urljoin-style relative urls have no scheme
            if parsed.netloc:
                url = f"{self.base_scheme}://{url}"
            else:
                return url.rstrip("/")
        return url.rstrip("/")

    def _is_internal(self, url: str) -> bool:
        parsed = urlparse(url)
        host = parsed.hostname or ""
        if not host:
            return True
        if self.include_subdomains:
            return host == self.base_host or host.endswith("." + self.base_host)
        return host == self.base_host

    def _is_crawlable(self, url: str) -> bool:
        lower = urlparse(url).path.lower()
        return not lower.endswith(NON_CRAWLABLE_EXTENSIONS)

    def cancel(self) -> None:
        self.cancelled = True

    # ------------------------------------------------------------------ #
    # fetching
    # ------------------------------------------------------------------ #
    async def _fetch_page(
        self, session: aiohttp.ClientSession, url: str, depth: int
    ) -> Dict[str, Any]:
        start = time.time()
        try:
            async with self.semaphore:
                async with session.get(url) as resp:
                    headers = {k.lower(): v for k, v in resp.headers.items()}
                    html = await resp.text(errors="ignore")
                    load_ms = int((time.time() - start) * 1000)
                    content_type = (headers.get("content-type") or "").lower()
                    soup = BeautifulSoup(html, "lxml") if "html" in content_type or html.lstrip().startswith("<") else None
                    links = []
                    if soup is not None and resp.status < 400:
                        links = [a.get("href") for a in soup.find_all("a", href=True)]
                    return {
                        "url": url,
                        "final_url": str(resp.url),
                        "status_code": resp.status,
                        "load_time_ms": load_ms,
                        "html": html if soup is not None else "",
                        "soup": soup,
                        "links": links,
                        "depth": depth,
                        "headers": headers,
                        "content_type": content_type,
                        "size_bytes": len(html.encode("utf-8", "ignore")) if isinstance(html, str) else len(html or b""),
                    }
        except Exception as exc:
            return {
                "url": url,
                "final_url": url,
                "status_code": 0,
                "load_time_ms": int((time.time() - start) * 1000),
                "html": "",
                "soup": None,
                "links": [],
                "depth": depth,
                "error": str(exc),
                "headers": {},
                "content_type": "",
                "size_bytes": 0,
            }

    # ------------------------------------------------------------------ #
    # main crawl
    # ------------------------------------------------------------------ #
    async def crawl(self) -> List[Dict[str, Any]]:
        connector = aiohttp.TCPConnector(limit=CONCURRENCY, ssl=False)
        timeout = aiohttp.ClientTimeout(total=REQUEST_TIMEOUT)
        headers = {
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
        }
        async with aiohttp.ClientSession(
            connector=connector, timeout=timeout, headers=headers
        ) as session:
            await self._load_robots(session)
            await self._load_sitemap(session)

            while self.queue and len(self.visited) < self.max_pages and not self.cancelled:
                url, depth = self.queue.pop(0)
                norm = self._normalize(url)

                if norm in self.visited:
                    continue
                if not self._is_internal(norm):
                    continue
                if not self._is_crawlable(norm):
                    continue
                if norm != self.seed_url and not self._allowed(norm):
                    self.blocked_by_robots += 1
                    continue

                self.visited.add(norm)
                page = await self._fetch_page(session, norm, depth)
                self.results.append(page)

                if self.on_progress:
                    try:
                        self.on_progress(len(self.results), len(self.queue), norm)
                    except Exception:
                        pass

                if page.get("soup") is not None and depth < self.max_depth and page.get("status_code", 200) < 400:
                    for link in page.get("links", []):
                        if not link or link.startswith(("#", "javascript:", "mailto:", "tel:", "data:")):
                            continue
                        abs_link = self._normalize(urljoin(norm, link))
                        if (
                            abs_link not in self.visited
                            and abs_link not in self.queued
                            and self._is_internal(abs_link)
                            and self._is_crawlable(abs_link)
                            and self._allowed(abs_link)
                        ):
                            self.queue.append((abs_link, depth + 1))
                            self.queued.add(abs_link)

                await asyncio.sleep(POLITE_DELAY)

        return self.results
