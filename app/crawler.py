"""Site crawler: walks a website page by page, respecting robots.txt."""

import asyncio
import time
from typing import Any, Dict, List, Tuple
from urllib import robotparser
from urllib.parse import urljoin, urlparse, urldefrag

import aiohttp
from bs4 import BeautifulSoup

USER_AGENT = "SEOwizard/1.0 (+https://seowizard.local/bot)"
DEFAULT_MAX_PAGES = 60
DEFAULT_MAX_DEPTH = 3
CONCURRENCY = 6
REQUEST_TIMEOUT = 25
POLITE_DELAY = 0.25  # seconds between page fetches

NON_CRAWLABLE_EXTENSIONS = (
    ".pdf", ".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg", ".bmp", ".ico",
    ".css", ".js", ".woff", ".woff2", ".ttf", ".eot", ".otf",
    ".zip", ".rar", ".7z", ".tar", ".gz",
    ".mp4", ".mp3", ".wav", ".avi", ".mov", ".wmv", ".flv",
    ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx",
    ".xml", ".json", ".txt", ".csv", ".rss", ".atom",
)


class Crawler:
    """Breadth-first crawler restricted to a single domain."""

    def __init__(
        self,
        start_url: str,
        max_pages: int = DEFAULT_MAX_PAGES,
        max_depth: int = DEFAULT_MAX_DEPTH,
        respect_robots: bool = True,
    ):
        self.start_url = start_url.strip().rstrip("/")
        if not self.start_url.startswith(("http://", "https://")):
            self.start_url = "https://" + self.start_url
        self.seed_url = self._normalize(self.start_url)
        parsed = urlparse(self.start_url)
        self.base_scheme = parsed.scheme or "https"
        self.base_domain = parsed.netloc
        self.max_pages = max_pages
        self.max_depth = max_depth
        self.respect_robots = respect_robots
        self.robot_parser = robotparser.RobotFileParser()
        self._robots_ready = False
        self.visited: set = set()
        self.queue: List[Tuple[str, int]] = [(self.start_url, 0)]
        self.results: List[Dict[str, Any]] = []
        self.semaphore = asyncio.Semaphore(CONCURRENCY)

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
        except Exception:
            pass
        finally:
            self._robots_ready = True

    def _allowed(self, url: str) -> bool:
        if not self._robots_ready:
            return True
        try:
            return self.robot_parser.can_fetch(USER_AGENT, url)
        except Exception:
            return True

    # ------------------------------------------------------------------ #
    # url helpers
    # ------------------------------------------------------------------ #
    def _normalize(self, url: str) -> str:
        url, _ = urldefrag(url)
        parsed = urlparse(url)
        if not parsed.scheme:
            url = f"{self.base_scheme}://{url}"
        return url.rstrip("/")

    def _is_internal(self, url: str) -> bool:
        parsed = urlparse(url)
        return parsed.netloc == "" or parsed.netloc == self.base_domain

    def _is_crawlable(self, url: str) -> bool:
        lower = url.lower()
        return not lower.endswith(NON_CRAWLABLE_EXTENSIONS)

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
                    html = await resp.text(errors="ignore")
                    load_ms = int((time.time() - start) * 1000)
                    soup = BeautifulSoup(html, "lxml")
                    links = [a.get("href") for a in soup.find_all("a", href=True)]
                    return {
                        "url": url,
                        "status_code": resp.status,
                        "load_time_ms": load_ms,
                        "html": html,
                        "soup": soup,
                        "links": links,
                        "depth": depth,
                    }
        except Exception as exc:  # network / timeout / etc.
            return {
                "url": url,
                "status_code": 0,
                "load_time_ms": int((time.time() - start) * 1000),
                "html": "",
                "soup": None,
                "links": [],
                "depth": depth,
                "error": str(exc),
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

            while self.queue and len(self.visited) < self.max_pages:
                url, depth = self.queue.pop(0)
                norm = self._normalize(url)

                if norm in self.visited:
                    continue
                if not self._is_internal(norm):
                    continue
                if not self._is_crawlable(norm):
                    continue
                # Always fetch the URL the user explicitly requested, but respect
                # robots.txt for links discovered while crawling deeper.
                if norm != self.seed_url and not self._allowed(norm):
                    continue

                self.visited.add(norm)
                page = await self._fetch_page(session, norm, depth)
                self.results.append(page)

                # enqueue discovered internal links
                if page.get("soup") is not None and depth < self.max_depth:
                    for link in page.get("links", []):
                        abs_link = self._normalize(urljoin(norm, link))
                        if (
                            abs_link not in self.visited
                            and self._is_internal(abs_link)
                            and self._is_crawlable(abs_link)
                            and self._allowed(abs_link)
                        ):
                            self.queue.append((abs_link, depth + 1))

                await asyncio.sleep(POLITE_DELAY)

        return self.results
