"""Page analyzer: SEO, design, and purchase-friction heuristics per page."""

import json
import re
from typing import Any, Dict, List, Tuple
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup, Tag

from app.models import Issue, PageResult

PRICE_RE = re.compile(r"([\$£€¥₹₽]\s*\d+(?:[.,]\d{2})?)|\b\d+(?:[.,]\d{2})?\s*(?:usd|eur|gbp|jpy|cad|aud)\b")
TRUST_WORDS = [
    "secure", "ssl", "encrypted", "guarantee", "money-back", "money back",
    "refund", "return policy", "review", "testimonial", "trusted",
    "certified", "warranty", "safe", "protection",
]
FRICTION_PHRASES = [
    "add to cart", "checkout", "buy now", "purchase", "place order",
    "add to bag", "add to basket", "proceed to checkout",
]
SOCIAL_DOMAINS = ("facebook.com", "instagram.com", "twitter.com", "x.com",
                  "tiktok.com", "linkedin.com", "pinterest.com", "youtube.com")


class Analyzer:
    """Analyzes a single fetched page and produces scores, issues and suggestions."""

    # ------------------------------------------------------------------ #
    # entry point
    # ------------------------------------------------------------------ #
    def analyze(self, fetched: Dict[str, Any], site_url: str) -> PageResult:
        url = fetched.get("url", "")
        status = int(fetched.get("status_code", 0) or 0)
        load_ms = int(fetched.get("load_time_ms", 0) or 0)
        html = fetched.get("html") or ""
        soup: BeautifulSoup = fetched.get("soup")
        if soup is None:
            soup = BeautifulSoup(html, "lxml")

        text = soup.get_text(" ", strip=True)
        word_count = len(text.split())

        seo_issues, seo_signals = self._seo(soup, url, text, status, site_url)
        design_issues, design_signals = self._design(soup, html, url)
        perf_issues, perf_signals = self._performance(load_ms, status, url)
        friction_issues, friction_signals = self._friction(soup, text, url, load_ms)

        seo_score = self._score_seo(seo_signals)
        design_score = self._score_design(design_signals)

        all_issues = seo_issues + design_issues + perf_issues + friction_issues
        suggestions = self._suggestions(all_issues, seo_signals, design_signals, friction_signals)
        friction_points = [i.description for i in friction_issues]

        meta = {
            "title": seo_signals.get("title"),
            "meta_description": seo_signals.get("meta_description"),
            "h1_count": seo_signals.get("h1_count", 0),
            "images_without_alt": seo_signals.get("images_without_alt", 0),
            "total_images": seo_signals.get("total_images", 0),
            "internal_links": seo_signals.get("internal_links", 0),
            "external_links": seo_signals.get("external_links", 0),
            "https": seo_signals.get("https", False),
            "word_count": word_count,
            "has_schema": seo_signals.get("has_schema", False),
            "has_og": seo_signals.get("has_og", False),
            "viewport": design_signals.get("viewport", False),
        }

        return PageResult(
            url=url,
            status_code=status,
            load_time_ms=load_ms,
            word_count=word_count,
            seo_score=seo_score,
            design_score=design_score,
            title=meta["title"],
            meta_description=meta["meta_description"],
            h1_count=meta["h1_count"],
            images_without_alt=meta["images_without_alt"],
            internal_links=meta["internal_links"],
            external_links=meta["external_links"],
            issues=all_issues,
            suggestions=suggestions,
            friction_points=friction_points,
            meta=meta,
        )

    # ------------------------------------------------------------------ #
    # helpers
    # ------------------------------------------------------------------ #
    @staticmethod
    def _attr(tag: Optional[Tag], name: str) -> str:
        if tag is None:
            return ""
        val = tag.get(name)
        if isinstance(val, list):
            return " ".join(val)
        return str(val or "").strip()

    @staticmethod
    def _issue(severity: str, category: str, title: str, desc: str,
               location: str = "", fix: str = "") -> Issue:
        return Issue(severity=severity, category=category, title=title,
                     description=desc, location=location, fix=fix)

    # ------------------------------------------------------------------ #
    # SEO
    # ------------------------------------------------------------------ #
    def _seo(self, soup: BeautifulSoup, url: str, text: str, status: int,
             site_url: str) -> Tuple[List[Issue], Dict[str, Any]]:
        issues: List[Issue] = []
        signals: Dict[str, Any] = {}

        parsed = urlparse(url)
        site_parsed = urlparse(site_url)
        is_https = parsed.scheme == "https"
        signals["https"] = is_https

        # status
        if status == 0:
            issues.append(self._issue("critical", "seo", "Page failed to load",
                                      "The page could not be fetched (network/timeout). Search engines cannot index it.",
                                      url, "Check hosting, DNS, and firewall; ensure the URL returns HTTP 200."))
            return issues, signals
        if status >= 400:
            issues.append(self._issue("major", "seo", f"HTTP {status} error",
                                      f"Page returned status {status}; it will not be indexed properly.", url,
                                      "Fix the server so the page returns HTTP 200 (or a proper redirect)."))
        signals["status"] = status

        # title
        title_tag = soup.find("title")
        title = self._attr(title_tag, "string") or title_tag.get_text(strip=True) if title_tag else ""
        title = re.sub(r"\s+", " ", title).strip()
        signals["title"] = title or None
        if not title:
            issues.append(self._issue("critical", "seo", "Missing <title> tag",
                                      "No page title found. Titles are the strongest on-page SEO signal and appear in search results.",
                                      url, "Add a unique, descriptive <title> (50-60 chars) containing the primary keyword."))
        elif len(title) < 20:
            issues.append(self._issue("minor", "seo", "Title too short",
                                      f"Title is only {len(title)} characters.", url,
                                      "Expand the title to 40-60 characters with relevant keywords."))
        elif len(title) > 65:
            issues.append(self._issue("minor", "seo", "Title too long",
                                      f"Title is {len(title)} characters and may be truncated in search results.", url,
                                      "Shorten the title to under 60 characters."))

        # meta description
        meta_desc = soup.find("meta", attrs={"name": re.compile("^description$", re.I)})
        desc = self._attr(meta_desc, "content")
        signals["meta_description"] = desc or None
        if not desc:
            issues.append(self._issue("major", "seo", "Missing meta description",
                                      "No meta description; Google may show irrelevant snippet text in search results.", url,
                                      "Add a unique meta description (120-160 chars) with a call to action."))
        elif len(desc) < 80:
            issues.append(self._issue("minor", "seo", "Meta description too short",
                                      f"Meta description is {len(desc)} characters.", url,
                                      "Expand to 120-160 characters."))
        elif len(desc) > 170:
            issues.append(self._issue("minor", "seo", "Meta description too long",
                                      f"Meta description is {len(desc)} characters.", url,
                                      "Shorten to under 160 characters."))

        # headings
        h1s = soup.find_all("h1")
        signals["h1_count"] = len(h1s)
        if len(h1s) == 0:
            issues.append(self._issue("major", "seo", "Missing <h1>",
                                      "No <h1> heading; search engines use it to understand the page topic.", url,
                                      "Add one descriptive <h1> per page."))
        elif len(h1s) > 1:
            issues.append(self._issue("minor", "seo", "Multiple <h1> tags",
                                      f"Found {len(h1s)} <h1> tags; keep a single main heading per page.", url,
                                      "Use one <h1> and demote others to <h2>/<h3>."))

        # heading hierarchy
        headings = [h.name for h in soup.find_all(re.compile("^h[1-6]$", re.I))]
        prev = 0
        hierarchy_ok = True
        for h in headings:
            lvl = int(h[1])
            if prev and lvl > prev + 1:
                hierarchy_ok = False
                break
            prev = lvl
        if headings and not hierarchy_ok:
            issues.append(self._issue("minor", "seo", "Broken heading hierarchy",
                                      "Headings skip levels (e.g. <h1> to <h3>), which hurts accessibility and SEO.", url,
                                      "Use headings in order: <h1> -> <h2> -> <h3> without skipping."))

        # images / alt
        images = soup.find_all("img")
        signals["total_images"] = len(images)
        missing_alt = [img for img in images if not img.get("alt")]
        signals["images_without_alt"] = len(missing_alt)
        if missing_alt:
            issues.append(self._issue("major", "seo", f"{len(missing_alt)} image(s) missing alt text",
                                      "Images without alt text are invisible to image search and screen readers.",
                                      url, "Add descriptive alt attributes to all images."))

        # links
        domain = parsed.netloc
        internal = 0
        external = 0
        for a in soup.find_all("a", href=True):
            href = urljoin(url, a["href"])
            p = urlparse(href)
            if p.netloc == domain or p.netloc == "":
                internal += 1
            else:
                external += 1
        signals["internal_links"] = internal
        signals["external_links"] = external
        if internal == 0 and not url.rstrip("/") == site_parsed.netloc and urlparse(url).path.strip("/"):
            issues.append(self._issue("minor", "seo", "No internal links",
                                      "No internal links found; crawl depth and link equity suffer.", url,
                                      "Link to other relevant pages on your site."))

        # canonical
        canonical = soup.find("link", attrs={"rel": re.compile("^canonical$", re.I)})
        signals["has_canonical"] = canonical is not None
        if not canonical:
            issues.append(self._issue("minor", "seo", "Missing canonical tag",
                                      "No rel=canonical; duplicate content risk across URL variations.", url,
                                      "Add <link rel=\"canonical\" href=\"...\"> pointing to the preferred URL."))

        # robots noindex
        robots = soup.find("meta", attrs={"name": re.compile("^robots$", re.I)})
        if robots and re.search(r"noindex", self._attr(robots, "content"), re.I):
            issues.append(self._issue("critical", "seo", "Page is noindexed",
                                      "Meta robots=noindex tells search engines to exclude this page from results.", url,
                                      "Remove noindex if you want this page to rank."))

        # open graph / schema
        og = bool(soup.find("meta", attrs={"property": re.compile("^og:", re.I)}))
        signals["has_og"] = og
        if not og:
            issues.append(self._issue("info", "seo", "Missing Open Graph tags",
                                      "No Open Graph metadata; link previews on social media will look poor.", url,
                                      "Add og:title, og:description, og:image, og:url."))

        schema = bool(soup.find("script", attrs={"type": re.compile(r"application/ld\+json", re.I)}))
        signals["has_schema"] = schema
        if not schema:
            issues.append(self._issue("info", "seo", "No structured data (schema.org)",
                                      "No JSON-LD schema found; rich snippets in search results are missed.", url,
                                      "Add Organization/WebSite/Product schema.org JSON-LD."))

        signals["word_count"] = len(text.split())
        if len(text.split()) < 250:
            issues.append(self._issue("minor", "seo", "Thin content",
                                      f"Only {len(text.split())} words on the page; may be considered thin content.", url,
                                      "Add at least 300-800 words of unique, helpful content."))

        return issues, signals

    def _score_seo(self, s: Dict[str, Any]) -> int:
        score = 100
        status = s.get("status", 200)
        if status == 0 or status >= 400:
            score -= 35
        if not s.get("title"):
            score -= 20
        elif len(s.get("title") or "") < 20 or len(s.get("title") or "") > 65:
            score -= 8
        if not s.get("meta_description"):
            score -= 15
        elif len(s.get("meta_description") or "") < 80 or len(s.get("meta_description") or "") > 170:
            score -= 6
        h1 = s.get("h1_count", 0)
        if h1 == 0:
            score -= 15
        elif h1 > 1:
            score -= 5
        if s.get("images_without_alt", 0) > 0:
            score -= min(12, s["images_without_alt"] * 4)
        if not s.get("https"):
            score -= 10
        if not s.get("has_schema"):
            score -= 6
        if not s.get("has_og"):
            score -= 4
        if s.get("has_canonical") is False:
            score -= 4
        if s.get("word_count", 0) < 250:
            score -= 8
        return max(0, min(100, score))

    # ------------------------------------------------------------------ #
    # Design
    # ------------------------------------------------------------------ #
    def _design(self, soup: BeautifulSoup, html: str, url: str) -> Tuple[List[Issue], Dict[str, Any]]:
        issues: List[Issue] = {}
        issues_list: List[Issue] = []
        signals: Dict[str, Any] = {}

        # viewport
        viewport = soup.find("meta", attrs={"name": re.compile("^viewport$", re.I)})
        signals["viewport"] = viewport is not None
        if not viewport:
            issues_list.append(self._issue("critical", "design", "No viewport meta tag",
                                           "Page is not configured for mobile devices; will be hard to read on phones.",
                                           url, 'Add <meta name="viewport" content="width=device-width, initial-scale=1.0">.'))

        # inline styles (design smell)
        inline_count = len(soup.find_all(style=True))
        if inline_count > 20:
            issues_list.append(self._issue("minor", "design", "Heavy use of inline styles",
                                           f"{inline_count} elements use inline styles, making the design hard to maintain.",
                                           url, "Move styles to a CSS file and use classes."))

        # !important usage
        important_count = len(re.findall(r"!important", html))
        if important_count > 10:
            issues_list.append(self._issue("minor", "design", "Excessive !important in CSS",
                                           "Overuse of !important indicates fragile, hard-to-maintain styling.", url,
                                           "Refactor CSS specificity instead of relying on !important."))

        # font size units (px vs rem)
        px_fonts = len(re.findall(r"font-size\s*:\s*\d+px", html, re.I))
        if px_fonts > 8:
            issues_list.append(self._issue("minor", "design", "Fixed pixel font sizes",
                                           "Pixel font sizes do not scale well for accessibility/zoom.", url,
                                           "Use rem/em units for font sizes."))

        # buttons / touch targets heuristic: count buttons and links
        buttons = soup.find_all(["button", "a", "input"])
        large_touch = 0
        for b in buttons:
            style = b.get("style", "") or ""
            classes = " ".join(b.get("class", []) or [])
            combined = (style + " " + classes).lower()
            if any(k in combined for k in ("btn", "button", "cta", "add-to-cart", "checkout", "buy")):
                large_touch += 1
        signals["cta_elements"] = large_touch

        # color contrast rough check via inline color/background (very basic)
        low_contrast_hints = len(re.findall(r"color\s*:\s*#(ccc|ddd|eee|aaa|bbb)", html, re.I))
        if low_contrast_hints > 5:
            issues_list.append(self._issue("info", "design", "Possible low-contrast text",
                                           "Several elements use very light gray text which may fail contrast guidelines.",
                                           url, "Ensure text contrast ratio is at least 4.5:1 against the background."))

        signals["inline_styles"] = inline_count
        return issues_list, signals

    def _score_design(self, s: Dict[str, Any]) -> int:
        score = 100
        if not s.get("viewport"):
            score -= 30
        if s.get("inline_styles", 0) > 20:
            score -= 10
        return max(0, min(100, score))

    # ------------------------------------------------------------------ #
    # Performance
    # ------------------------------------------------------------------ #
    def _performance(self, load_ms: int, status: int, url: str) -> Tuple[List[Issue], Dict[str, Any]]:
        issues: List[Issue] = []
        if load_ms > 5000:
            issues.append(self._issue("critical", "performance", f"Very slow page ({load_ms/1000:.1f}s)",
                                      "Pages over 5 seconds lose visitors and rank lower.", url,
                                      "Optimize images, enable compression, use a CDN, and minify CSS/JS."))
        elif load_ms > 3000:
            issues.append(self._issue("major", "performance", f"Slow page ({load_ms/1000:.1f}s)",
                                      "Pages over 3 seconds hurt conversions and SEO.", url,
                                      "Optimize images, enable compression, use a CDN."))
        return issues, {}

    # ------------------------------------------------------------------ #
    # Friction (e-commerce / conversion)
    # ------------------------------------------------------------------ #
    def _friction(self, soup: BeautifulSoup, text: str, url: str, load_ms: int) -> Tuple[List[Issue], Dict[str, Any]]:
        issues: List[Issue] = []
        signals: Dict[str, Any] = {}
        tl = text.lower()

        is_product_or_cart = any(p in tl for p in FRICTION_PHRASES) or any(
            d in urlparse(url).netloc for d in ()
        )

        # price visibility
        prices = PRICE_RE.findall(text)
        signals["price_found"] = bool(prices)
        if is_product_or_cart and not prices:
            issues.append(self._issue("critical", "friction", "No visible price",
                                      "No price shown on what appears to be a product/checkout page; shoppers abandon when price is hidden.",
                                      url, "Display the price clearly near the product title and add-to-cart button."))
        elif not prices:
            signals["price_found"] = False

        # add-to-cart / checkout presence
        has_cart_action = any(p in tl for p in FRICTION_PHRASES)
        signals["has_cart_action"] = has_cart_action

        # trust signals
        trust_hits = [w for w in TRUST_WORDS if w in tl]
        signals["trust_signals"] = trust_hits
        if len(trust_hits) < 2:
            issues.append(self._issue("major", "friction", "Few trust signals",
                                      "Little evidence of security, refunds, or reviews; new visitors may not trust the site enough to buy.",
                                      url, "Add trust badges, a clear refund/return policy, customer reviews, and secure-payment icons."))

        # contact info
        has_email = bool(re.search(r"[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}", text, re.I))
        has_phone = bool(re.search(r"\+?\d[\d\s\-()]{7,}\d", text))
        signals["has_contact"] = has_email or has_phone
        if not (has_email or has_phone):
            issues.append(self._issue("major", "friction", "No contact information",
                                      "No email or phone number visible; shoppers cannot get help before buying.", url,
                                      "Add a contact page with email, phone, and physical address."))

        # forms (checkout-type forms with too many fields)
        forms = soup.find_all("form")
        for form in forms:
            fields = form.find_all(["input", "select", "textarea"])
            if len(fields) > 10:
                issues.append(self._issue("minor", "friction", "Long form detected",
                                          f"A form has {len(fields)} fields; long forms increase abandonment.", url,
                                          "Reduce form fields to the essentials; use autofill and guest checkout."))

        # slow load = friction
        if load_ms > 4000:
            issues.append(self._issue("critical", "friction", "Slow load hurts conversions",
                                      f"Page takes {load_ms/1000:.1f}s to load; shoppers leave before the page appears.", url,
                                      "Compress images, enable caching/CDN, and reduce render-blocking resources."))

        # social proof / social links
        social_links = [a for a in soup.find_all("a", href=True)
                        if any(d in a["href"] for d in SOCIAL_DOMAINS)]
        signals["social_links"] = len(social_links)
        if not social_links:
            issues.append(self._issue("info", "friction", "No social-media links",
                                      "No links to social profiles reduce brand credibility.", url,
                                      "Link to your Facebook, Instagram, Twitter/X, and LinkedIn pages."))

        return issues, signals

    # ------------------------------------------------------------------ #
    # Suggestions
    # ------------------------------------------------------------------ #
    def _suggestions(self, issues: List[Issue], seo: Dict[str, Any],
                     design: Dict[str, Any], friction: Dict[str, Any]) -> List[str]:
        suggestions: List[str] = []
        seen = set()
        for issue in issues:
            if issue.fix and issue.fix not in seen:
                suggestions.append(issue.fix)
                seen.add(issue.fix)
        if not suggestions:
            suggestions.append("Page looks well optimized—keep monitoring performance and content freshness.")
        return suggestions[:12]
