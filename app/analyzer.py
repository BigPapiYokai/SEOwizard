"""Page analyzer v2: SEO, design, performance, accessibility, security & friction."""

import re
from collections import Counter
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup, Tag

from app.models import Issue, PageResult

PRICE_RE = re.compile(r"([\$£€¥₹₽]\s*\d+(?:[.,]\d{2})?)|\b\d+(?:[.,]\d{2})?\s*(?:usd|eur|gbp|jpy|cad|aud)\b")
TRUST_WORDS = ["secure", "ssl", "encrypted", "guarantee", "money-back", "money back",
    "refund", "return policy", "review", "testimonial", "trusted", "certified",
    "warranty", "safe", "protection", "rated", "stars"]
FRICTION_PHRASES = ["add to cart", "checkout", "buy now", "purchase", "place order",
    "add to bag", "add to basket", "proceed to checkout"]
SOCIAL_DOMAINS = ("facebook.com", "instagram.com", "twitter.com", "x.com",
                  "tiktok.com", "linkedin.com", "pinterest.com", "youtube.com")
GENERIC_ANCHORS = {"click here", "here", "read more", "learn more", "more", "link", "this"}


class Analyzer:
    def analyze(self, fetched: Dict[str, Any], site_url: str) -> PageResult:
        url = fetched.get("url", "")
        final_url = fetched.get("final_url") or url
        status = int(fetched.get("status_code", 0) or 0)
        load_ms = int(fetched.get("load_time_ms", 0) or 0)
        html = fetched.get("html") or ""
        soup: BeautifulSoup = fetched.get("soup")
        if soup is None:
            soup = BeautifulSoup(html, "lxml")
        headers = fetched.get("headers") or {}
        text = soup.get_text(" ", strip=True)
        word_count = len(text.split())

        seo_issues, seo = self._seo(soup, url, text, status, site_url, headers)
        design_issues, design = self._design(soup, html, url)
        perf_issues, perf = self._performance(soup, html, load_ms, status, url, fetched)
        access_issues, access = self._accessibility(soup, url)
        security_issues, security = self._security(soup, url, headers, fetched)
        friction_issues, friction = self._friction(soup, text, url, load_ms)

        seo_score = self._score_seo(seo)
        design_score = self._score_design(design)
        perf_score = self._score_perf(perf, load_ms)
        friction_score = self._score_friction(friction, load_ms)
        access_score = self._score_access(access)

        all_issues = seo_issues + design_issues + perf_issues + access_issues + security_issues + friction_issues
        suggestions = self._suggestions(all_issues)
        friction_points = [i.description for i in friction_issues]

        reading_minutes = max(1, round(word_count / 200)) if word_count else 0
        meta = {
            "title": seo.get("title"),
            "meta_description": seo.get("meta_description"),
            "h1_count": seo.get("h1_count", 0),
            "h1_texts": seo.get("h1_texts", []),
            "headings": seo.get("headings", {}),
            "images_without_alt": seo.get("images_without_alt", 0),
            "total_images": seo.get("total_images", 0),
            "alt_coverage_pct": seo.get("alt_coverage_pct", 0),
            "internal_links": seo.get("internal_links", 0),
            "external_links": seo.get("external_links", 0),
            "external_domains": seo.get("external_domains", []),
            "generic_anchors": seo.get("generic_anchors", 0),
            "https": seo.get("https", False),
            "word_count": word_count,
            "reading_minutes": reading_minutes,
            "has_schema": seo.get("has_schema", False),
            "schema_types": seo.get("schema_types", []),
            "has_og": seo.get("has_og", False),
            "has_twitter_card": seo.get("has_twitter_card", False),
            "has_canonical": seo.get("has_canonical", False),
            "has_favicon": seo.get("has_favicon", False),
            "lang": seo.get("lang"),
            "viewport": design.get("viewport", False),
            "inline_styles": design.get("inline_styles", 0),
            "semantic_tags": design.get("semantic_tags", {}),
            "div_count": design.get("div_count", 0),
            "scripts": perf.get("scripts", 0),
            "stylesheets": perf.get("stylesheets", 0),
            "render_blocking_scripts": perf.get("render_blocking_scripts", 0),
            "images_lazy": perf.get("images_lazy", 0),
            "html_size_kb": perf.get("html_size_kb", 0),
            "inputs_without_label": access.get("inputs_without_label", 0),
            "form_inputs": access.get("form_inputs", 0),
            "buttons_without_text": access.get("buttons_without_text", 0),
            "final_url": final_url,
            "redirected": bool(final_url and final_url.rstrip("/") != url.rstrip("/")),
            "server": (headers.get("server") or "")[:80],
            "content_type": fetched.get("content_type", ""),
            "is_ecommerce": friction.get("is_ecommerce", False),
            "price_found": friction.get("price_found", False),
            "has_cart_action": friction.get("has_cart_action", False),
            "trust_signals": friction.get("trust_signals", []),
            "has_contact": friction.get("has_contact", False),
            "social_links": friction.get("social_links", 0),
            "security_headers": security.get("present", {}),
            "mixed_content_http_resources": security.get("mixed_content", 0),
        }

        return PageResult(
            url=url, status_code=status, load_time_ms=load_ms, word_count=word_count,
            seo_score=seo_score, design_score=design_score,
            performance_score=perf_score, friction_score=friction_score,
            accessibility_score=access_score,
            title=meta["title"], meta_description=meta["meta_description"],
            h1_count=meta["h1_count"], images_without_alt=meta["images_without_alt"],
            internal_links=meta["internal_links"], external_links=meta["external_links"],
            issues=all_issues, suggestions=suggestions, friction_points=friction_points, meta=meta,
        )

    @staticmethod
    def _attr(tag: Optional[Tag], name: str) -> str:
        if tag is None:
            return ""
        val = tag.get(name)
        return " ".join(val) if isinstance(val, list) else str(val or "").strip()

    @staticmethod
    def _issue(severity, category, title, desc, location="", fix="") -> Issue:
        return Issue(severity=severity, category=category, title=title, description=desc, location=location, fix=fix)

    # ---------------- SEO ---------------- #
    def _seo(self, soup, url, text, status, site_url, headers):
        issues: List[Issue] = []
        s: Dict[str, Any] = {}
        parsed = urlparse(url)
        s["https"] = parsed.scheme == "https"
        s["lang"] = soup.html.get("lang") if soup.html else None
        if status == 0:
            issues.append(self._issue("critical", "seo", "Page failed to load",
                "The page could not be fetched (network/timeout). Search engines cannot index it.", url,
                "Check hosting, DNS, and firewall; ensure the URL returns HTTP 200."))
            return issues, s
        if status >= 400:
            issues.append(self._issue("major", "seo", f"HTTP {status} error",
                f"Page returned status {status}; it will not be indexed properly.", url,
                "Fix the server so the page returns HTTP 200 (or a proper redirect)."))
        s["status"] = status

        title_tag = soup.find("title")
        title = re.sub(r"\s+", " ", title_tag.get_text(strip=True) if title_tag else "").strip()
        s["title"] = title or None
        if not title:
            issues.append(self._issue("critical", "seo", "Missing <title> tag",
                "No page title found. Titles are the strongest on-page SEO signal and appear in search results.", url,
                "Add a unique, descriptive <title> (50-60 chars) containing the primary keyword."))
        elif len(title) < 20:
            issues.append(self._issue("minor", "seo", "Title too short", f"Title is only {len(title)} characters.", url,
                "Expand the title to 40-60 characters with relevant keywords."))
        elif len(title) > 65:
            issues.append(self._issue("minor", "seo", "Title too long",
                f"Title is {len(title)} characters and may be truncated in search results.", url,
                "Shorten the title to under 60 characters."))

        md = soup.find("meta", attrs={"name": re.compile("^description$", re.I)})
        desc = self._attr(md, "content")
        s["meta_description"] = desc or None
        if not desc:
            issues.append(self._issue("major", "seo", "Missing meta description",
                "No meta description; Google may show irrelevant snippet text in search results.", url,
                "Add a unique meta description (120-160 chars) with a call to action."))
        elif len(desc) < 80:
            issues.append(self._issue("minor", "seo", "Meta description too short", f"Meta description is {len(desc)} characters.", url, "Expand to 120-160 characters."))
        elif len(desc) > 170:
            issues.append(self._issue("minor", "seo", "Meta description too long", f"Meta description is {len(desc)} characters.", url, "Shorten to under 160 characters."))

        h1s = soup.find_all("h1")
        s["h1_count"] = len(h1s)
        s["h1_texts"] = [re.sub(r"\s+", " ", h.get_text(strip=True))[:140] for h in h1s]
        if len(h1s) == 0:
            issues.append(self._issue("major", "seo", "Missing <h1>", "No <h1> heading; search engines use it to understand the page topic.", url, "Add one descriptive <h1> per page."))
        elif len(h1s) > 1:
            issues.append(self._issue("minor", "seo", "Multiple <h1> tags", f"Found {len(h1s)} <h1> tags; keep a single main heading per page.", url, "Use one <h1> and demote others to <h2>/<h3>."))

        heading_tags = soup.find_all(re.compile("^h[1-6]$", re.I))
        counts = Counter(h.name.lower() for h in heading_tags)
        s["headings"] = {f"h{i}": counts.get(f"h{i}", 0) for i in range(1, 7)}
        prev, hierarchy_ok = 0, True
        for h in heading_tags:
            lvl = int(h.name[1])
            if prev and lvl > prev + 1:
                hierarchy_ok = False
                break
            prev = lvl
        s["hierarchy_ok"] = hierarchy_ok
        if heading_tags and not hierarchy_ok:
            issues.append(self._issue("minor", "seo", "Broken heading hierarchy",
                "Headings skip levels (e.g. <h1> to <h3>), which hurts accessibility and SEO.", url,
                "Use headings in order: <h1> -> <h2> -> <h3> without skipping."))

        images = soup.find_all("img")
        missing_alt = [im for im in images if not (im.get("alt") or "").strip()]
        s["total_images"] = len(images)
        s["images_without_alt"] = len(missing_alt)
        s["alt_coverage_pct"] = round(100 * (len(images) - len(missing_alt)) / len(images)) if images else 100
        if missing_alt:
            issues.append(self._issue("major", "seo", f"{len(missing_alt)} image(s) missing alt text",
                "Images without alt text are invisible to image search and screen readers.", url,
                "Add descriptive alt attributes to all images."))

        domain = parsed.netloc
        internal = external = generic = 0
        ext_domains: Counter = Counter()
        for a in soup.find_all("a", href=True):
            anchor = a.get_text(" ", strip=True).lower()
            if anchor in GENERIC_ANCHORS:
                generic += 1
            href = urljoin(url, a["href"])
            p = urlparse(href)
            if p.netloc == domain or p.netloc == "":
                internal += 1
            else:
                external += 1
                if p.hostname:
                    ext_domains[p.hostname] += 1
        s["internal_links"], s["external_links"] = internal, external
        s["generic_anchors"] = generic
        s["external_domains"] = [
            {"domain": d, "count": c} for d, c in ext_domains.most_common(15)
        ]
        if generic >= 3:
            issues.append(self._issue("minor", "seo", f"{generic} generic anchor texts",
                "Links like 'click here' / 'read more' give search engines and users no context.", url,
                "Use descriptive anchor text that says where the link goes."))
        site_path = urlparse(url).path.strip("/")
        if internal == 0 and site_path:
            issues.append(self._issue("minor", "seo", "No internal links",
                "No internal links found; crawl depth and link equity suffer.", url,
                "Link to other relevant pages on your site."))

        canonical = soup.find("link", attrs={"rel": re.compile("canonical", re.I)})
        s["has_canonical"] = canonical is not None
        if not canonical:
            issues.append(self._issue("minor", "seo", "Missing canonical tag",
                "No rel=canonical; duplicate content risk across URL variations.", url,
                'Add <link rel="canonical" href="..."> pointing to the preferred URL.'))

        robots = soup.find("meta", attrs={"name": re.compile("^robots$", re.I)})
        if robots and re.search(r"noindex", self._attr(robots, "content"), re.I):
            issues.append(self._issue("critical", "seo", "Page is noindexed",
                "Meta robots=noindex tells search engines to exclude this page from results.", url,
                "Remove noindex if you want this page to rank."))
            s["noindex"] = True

        og = soup.find_all("meta", attrs={"property": re.compile("^og:", re.I)})
        s["has_og"] = bool(og)
        if not og:
            issues.append(self._issue("info", "seo", "Missing Open Graph tags",
                "No Open Graph metadata; link previews on social media will look poor.", url,
                "Add og:title, og:description, og:image, og:url."))
        s["has_twitter_card"] = bool(soup.find("meta", attrs={"name": re.compile("^twitter:", re.I)}))
        if not s["has_twitter_card"]:
            issues.append(self._issue("info", "seo", "Missing Twitter Card tags",
                "No Twitter Card metadata; shared links on X/Twitter will look plain.", url,
                "Add twitter:card, twitter:title and twitter:image."))

        schema_scripts = soup.find_all("script", attrs={"type": re.compile(r"application/ld\+json", re.I)})
        s["has_schema"] = bool(schema_scripts)
        types = []
        for sc in schema_scripts:
            raw = sc.string or sc.get_text() or ""
            types += re.findall(r'"@type"\s*:\s*"([^"]+)"', raw)
        s["schema_types"] = sorted(set(types))
        if not schema_scripts:
            issues.append(self._issue("info", "seo", "No structured data (schema.org)",
                "No JSON-LD schema found; rich snippets in search results are missed.", url,
                "Add Organization/WebSite/Product schema.org JSON-LD."))

        s["has_favicon"] = bool(soup.find("link", attrs={"rel": re.compile(r"icon", re.I)}))
        if not s["has_favicon"]:
            issues.append(self._issue("info", "seo", "No favicon",
                "No favicon link found; the tab/bookmark icon will be missing or generic.", url,
                'Add <link rel="icon" href="/favicon.ico">.'))

        if not s.get("lang"):
            issues.append(self._issue("minor", "seo", "Missing html lang attribute",
                "No lang attribute on <html>; search engines and screen readers can't reliably detect page language.", url,
                'Add lang="en" (or your language) to the <html> tag.'))

        wc = len(text.split())
        s["word_count"] = wc
        if wc < 250:
            issues.append(self._issue("minor", "seo", "Thin content",
                f"Only {wc} words on the page; may be considered thin content.", url,
                "Add at least 300-800 words of unique, helpful content."))
        return issues, s

    def _score_seo(self, s):
        score = 100
        status = s.get("status", 200)
        if status == 0 or status >= 400: score -= 35
        if s.get("noindex"): score -= 30
        if not s.get("title"): score -= 18
        elif len(s.get("title") or "") < 20 or len(s.get("title") or "") > 65: score -= 7
        if not s.get("meta_description"): score -= 13
        elif len(s.get("meta_description") or "") < 80 or len(s.get("meta_description") or "") > 170: score -= 5
        h1 = s.get("h1_count", 0)
        if h1 == 0: score -= 13
        elif h1 > 1: score -= 4
        if s.get("images_without_alt", 0) > 0: score -= min(10, s["images_without_alt"] * 3)
        if not s.get("https"): score -= 10
        if not s.get("has_schema"): score -= 5
        if not s.get("has_og"): score -= 3
        if not s.get("has_twitter_card"): score -= 2
        if s.get("has_canonical") is False: score -= 3
        if not s.get("has_favicon"): score -= 2
        if not s.get("lang"): score -= 3
        if s.get("generic_anchors", 0) >= 3: score -= 3
        if not s.get("hierarchy_ok", True): score -= 3
        if s.get("word_count", 0) < 250: score -= 7
        return max(0, min(100, score))

    # ---------------- Design ---------------- #
    def _design(self, soup, html, url):
        issues: List[Issue] = []
        s: Dict[str, Any] = {}
        viewport = soup.find("meta", attrs={"name": re.compile("^viewport$", re.I)})
        s["viewport"] = viewport is not None
        if not viewport:
            issues.append(self._issue("critical", "design", "No viewport meta tag",
                "Page is not configured for mobile devices; will be hard to read on phones.", url,
                'Add <meta name="viewport" content="width=device-width, initial-scale=1.0">.'))
        elif re.search(r"user-scalable\s*=\s*no|maximum-scale\s*=\s*1(\.0)?\b", self._attr(viewport, "content"), re.I):
            issues.append(self._issue("major", "design", "Zoom disabled in viewport",
                "Viewport prevents pinch-zoom, which fails mobile usability / accessibility checks.", url,
                "Remove user-scalable=no / maximum-scale=1 from the viewport."))

        inline_count = len(soup.find_all(style=True))
        s["inline_styles"] = inline_count
        if inline_count > 20:
            issues.append(self._issue("minor", "design", "Heavy use of inline styles",
                f"{inline_count} elements use inline styles, making the design hard to maintain.", url,
                "Move styles to a CSS file and use classes."))

        important_count = len(re.findall(r"!important", html))
        s["important_count"] = important_count
        if important_count > 10:
            issues.append(self._issue("minor", "design", "Excessive !important in CSS",
                "Overuse of !important indicates fragile, hard-to-maintain styling.", url,
                "Refactor CSS specificity instead of relying on !important."))

        px_fonts = len(re.findall(r"font-size\s*:\s*\d+px", html, re.I))
        s["px_fonts"] = px_fonts
        if px_fonts > 8:
            issues.append(self._issue("minor", "design", "Fixed pixel font sizes",
                "Pixel font sizes do not scale well for accessibility/zoom.", url,
                "Use rem/em units for font sizes."))

        semantic = {t: len(soup.find_all(t)) for t in ("header", "nav", "main", "footer", "article", "section")}
        s["semantic_tags"] = semantic
        s["div_count"] = len(soup.find_all("div"))
        if semantic.get("main", 0) == 0 and semantic.get("article", 0) == 0:
            issues.append(self._issue("info", "design", "No semantic <main>/<article> landmarks",
                "Page relies on generic <div>s; semantic landmarks help accessibility and SEO structure.", url,
                "Use <main>, <article>, <nav>, <header> and <footer> where appropriate."))

        buttons = soup.find_all(["button", "a", "input"])
        large_touch = 0
        for b in buttons:
            style = b.get("style", "") or ""
            classes = " ".join(b.get("class", []) or [])
            combined = (style + " " + classes).lower()
            if any(k in combined for k in ("btn", "button", "cta", "add-to-cart", "checkout", "buy")):
                large_touch += 1
        s["cta_elements"] = large_touch

        low_contrast = len(re.findall(r"color\s*:\s*#(ccc|ddd|eee|aaa|bbb)", html, re.I))
        s["low_contrast_hints"] = low_contrast
        if low_contrast > 5:
            issues.append(self._issue("info", "design", "Possible low-contrast text",
                "Several elements use very light gray text which may fail contrast guidelines.", url,
                "Ensure text contrast ratio is at least 4.5:1 against the background."))
        return issues, s

    def _score_design(self, s):
        score = 100
        if not s.get("viewport"): score -= 30
        if s.get("inline_styles", 0) > 20: score -= 8
        if s.get("important_count", 0) > 10: score -= 5
        if s.get("px_fonts", 0) > 8: score -= 5
        sem = s.get("semantic_tags") or {}
        if sem.get("main", 0) == 0 and sem.get("article", 0) == 0: score -= 5
        if s.get("low_contrast_hints", 0) > 5: score -= 3
        return max(0, min(100, score))

    # ---------------- Performance ---------------- #
    def _performance(self, soup, html, load_ms, status, url, fetched):
        issues: List[Issue] = []
        s: Dict[str, Any] = {}
        s["html_size_kb"] = round(len(html.encode("utf-8", "ignore")) / 1024, 1) if html else 0
        scripts = soup.find_all("script")
        s["scripts"] = len(scripts)
        s["stylesheets"] = len(soup.find_all("link", rel=re.compile("stylesheet", re.I)))
        head = soup.head
        head_scripts = head.find_all("script") if head else []
        blocking = [sc for sc in head_scripts if not sc.get("src") or not (sc.get("async") or sc.get("defer") or sc.get("type") == "module")]
        # scripts with src in head without async/defer are render-blocking
        blocking_src = [sc for sc in head_scripts if sc.get("src") and not (sc.get("async") or sc.get("defer"))]
        s["render_blocking_scripts"] = len(blocking_src)
        if len(blocking_src) >= 3:
            issues.append(self._issue("minor", "performance", f"{len(blocking_src)} render-blocking scripts in <head>",
                "External scripts in the head without async/defer block first paint.", url,
                "Add async/defer to non-critical scripts or move them to the end of <body>."))
        images = soup.find_all("img")
        lazy = [im for im in images if (im.get("loading") or "").lower() == "lazy"]
        s["images_lazy"] = len(lazy)
        s["total_images_perf"] = len(images)
        if len(images) >= 5 and not lazy:
            issues.append(self._issue("info", "performance", "No lazy-loaded images",
                "Below-the-fold images load immediately, competing for bandwidth.", url,
                'Add loading="lazy" to images below the fold.'))
        if s["html_size_kb"] > 300:
            issues.append(self._issue("major", "performance", f"Large HTML payload ({s['html_size_kb']} KB)",
                "Very large HTML slows time-to-first-byte and rendering.", url,
                "Reduce inline CSS/JS, enable compression (gzip/br), and trim unused markup."))
        if load_ms > 5000:
            issues.append(self._issue("critical", "performance", f"Very slow page ({load_ms/1000:.1f}s)",
                "Pages over 5 seconds lose visitors and rank lower.", url,
                "Optimize images, enable compression, use a CDN, and minify CSS/JS."))
        elif load_ms > 3000:
            issues.append(self._issue("major", "performance", f"Slow page ({load_ms/1000:.1f}s)",
                "Pages over 3 seconds hurt conversions and SEO.", url,
                "Optimize images, enable compression, use a CDN."))
        return issues, s

    def _score_perf(self, s, load_ms):
        score = 100
        if load_ms > 5000: score -= 45
        elif load_ms > 3000: score -= 28
        elif load_ms > 1500: score -= 12
        if s.get("render_blocking_scripts", 0) >= 3: score -= 10
        if s.get("html_size_kb", 0) > 300: score -= 12
        elif s.get("html_size_kb", 0) > 150: score -= 6
        if s.get("scripts", 0) > 30: score -= 8
        return max(0, min(100, score))

    # ---------------- Accessibility ---------------- #
    def _accessibility(self, soup, url):
        issues: List[Issue] = []
        s: Dict[str, Any] = {}
        label_for = {l.get("for") for l in soup.find_all("label") if l.get("for")}
        inputs = soup.find_all(["input", "select", "textarea"])
        s["form_inputs"] = len(inputs)
        unlabeled = 0
        for inp in inputs:
            if inp.name == "input" and (inp.get("type") or "text").lower() in ("hidden", "submit", "button", "image", "checkbox", "radio"):
                continue
            iid = inp.get("id")
            aria = inp.get("aria-label") or inp.get("aria-labelledby") or inp.get("placeholder")
            wrapped = bool(inp.find_parent("label"))
            if not aria and not wrapped and not (iid and iid in label_for):
                unlabeled += 1
        s["inputs_without_label"] = unlabeled
        if unlabeled:
            issues.append(self._issue("major", "accessibility", f"{unlabeled} form field(s) without a label",
                "Inputs without <label>/aria-label are hard for screen-reader and voice-control users.", url,
                "Associate every field with a <label for=...> or an aria-label."))
        buttons = soup.find_all("button")
        no_text = [b for b in buttons if not b.get_text(strip=True) and not b.get("aria-label")]
        s["buttons_without_text"] = len(no_text)
        if no_text:
            issues.append(self._issue("minor", "accessibility", f"{len(no_text)} icon button(s) without accessible name",
                "Buttons with only an icon and no text/aria-label can't be understood by assistive tech.", url,
                "Add visible text or aria-label to icon-only buttons."))
        links_no_text = [a for a in soup.find_all("a", href=True) if not a.get_text(strip=True) and not a.get("aria-label")]
        s["links_without_text"] = len(links_no_text)
        if links_no_text:
            issues.append(self._issue("minor", "accessibility", f"{len(links_no_text)} link(s) with no link text",
                "Image-only links without alt/aria-label are inaccessible.", url,
                "Add alt text to linked images or aria-labels to links."))
        return issues, s

    def _score_access(self, s):
        score = 100
        if s.get("inputs_without_label", 0): score -= min(25, s["inputs_without_label"] * 6)
        if s.get("buttons_without_text", 0): score -= min(15, s["buttons_without_text"] * 5)
        if s.get("links_without_text", 0): score -= min(15, s["links_without_text"] * 5)
        return max(0, min(100, score))

    # ---------------- Security ---------------- #
    def _security(self, soup, url, headers, fetched):
        issues: List[Issue] = []
        present = {}
        wanted = {
            "strict-transport-security": "HSTS",
            "content-security-policy": "Content-Security-Policy",
            "x-content-type-options": "X-Content-Type-Options",
            "referrer-policy": "Referrer-Policy",
            "permissions-policy": "Permissions-Policy",
        }
        for h, label in wanted.items():
            present[label] = h in (headers or {})
        s = {"present": present}
        parsed = urlparse(url)
        if parsed.scheme == "https":
            missing = [v for v in present.values() if not v]
            if len(missing) >= 4 and headers:
                issues.append(self._issue("info", "security", "Missing security headers",
                    "HTTPS page is missing most standard security headers (HSTS, CSP, X-Content-Type-Options…).", url,
                    "Add Strict-Transport-Security, Content-Security-Policy and X-Content-Type-Options headers."))
        mixed = 0
        if parsed.scheme == "https":
            for tag, attr in (("img", "src"), ("script", "src"), ("link", "href"), ("iframe", "src")):
                for el in soup.find_all(tag):
                    v = el.get(attr) or ""
                    if v.startswith("http://"):
                        mixed += 1
        s["mixed_content"] = mixed
        if mixed:
            issues.append(self._issue("major", "security", f"{mixed} insecure (http://) resource(s) on HTTPS page",
                "Mixed content triggers browser warnings and can block resources.", url,
                "Serve every script, stylesheet, image and frame over HTTPS."))
        return issues, s

    # ---------------- Friction / conversion ---------------- #
    def _friction(self, soup, text, url, load_ms):
        issues: List[Issue] = []
        s: Dict[str, Any] = {}
        tl = text.lower()
        has_cart = any(p in tl for p in FRICTION_PHRASES)
        prices = PRICE_RE.findall(text)
        commerce_hint = has_cart or "cart" in tl or "shop" in tl or "/product" in url.lower() or "/cart" in url.lower() or "/checkout" in url.lower()
        s["is_ecommerce"] = bool(commerce_hint)
        s["price_found"] = bool(prices)
        s["has_cart_action"] = has_cart
        if commerce_hint and not prices:
            issues.append(self._issue("critical", "friction", "No visible price",
                "No price shown on what appears to be a product/checkout page; shoppers abandon when price is hidden.", url,
                "Display the price clearly near the product title and add-to-cart button."))
        if commerce_hint and not has_cart:
            issues.append(self._issue("major", "friction", "No clear buy / add-to-cart action",
                "Commerce-style page without an obvious 'add to cart' / 'buy' action; visitors can't convert.", url,
                "Add a prominent, above-the-fold add-to-cart or buy button."))
        trust_hits = sorted({w for w in TRUST_WORDS if w in tl})
        s["trust_signals"] = trust_hits
        if len(trust_hits) < 2:
            issues.append(self._issue("major", "friction", "Few trust signals",
                "Little evidence of security, refunds, or reviews; new visitors may not trust the site enough to buy.", url,
                "Add trust badges, a clear refund/return policy, customer reviews, and secure-payment icons."))
        has_email = bool(re.search(r"[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}", text, re.I))
        has_phone = bool(re.search(r"\+?\d[\d\s\-()]{7,}\d", text))
        s["has_contact"] = has_email or has_phone
        if not (has_email or has_phone):
            issues.append(self._issue("major", "friction", "No contact information",
                "No email or phone number visible; shoppers cannot get help before buying.", url,
                "Add a contact page with email, phone, and physical address."))
        for form in soup.find_all("form"):
            fields = form.find_all(["input", "select", "textarea"])
            if len(fields) > 10:
                issues.append(self._issue("minor", "friction", "Long form detected",
                    f"A form has {len(fields)} fields; long forms increase abandonment.", url,
                    "Reduce form fields to the essentials; use autofill and guest checkout."))
        if load_ms > 4000:
            issues.append(self._issue("critical", "friction", "Slow load hurts conversions",
                f"Page takes {load_ms/1000:.1f}s to load; shoppers leave before the page appears.", url,
                "Compress images, enable caching/CDN, and reduce render-blocking resources."))
        social_links = [a for a in soup.find_all("a", href=True) if any(d in a["href"] for d in SOCIAL_DOMAINS)]
        s["social_links"] = len(social_links)
        if not social_links:
            issues.append(self._issue("info", "friction", "No social-media links",
                "No links to social profiles reduce brand credibility.", url,
                "Link to your Facebook, Instagram, Twitter/X, and LinkedIn pages."))
        if commerce_hint and not re.search(r"shipping|delivery|returns?|refund", tl):
            issues.append(self._issue("minor", "friction", "Shipping / returns not mentioned",
                "Shoppers worry about delivery cost and returns; silence here increases hesitation.", url,
                "State shipping options, costs, and your returns policy near the buy button."))
        return issues, s

    def _score_friction(self, s, load_ms):
        score = 100
        commerce = s.get("is_ecommerce")
        if commerce and not s.get("price_found"): score -= 30
        if commerce and not s.get("has_cart_action"): score -= 20
        if len(s.get("trust_signals") or []) < 2: score -= 18
        if not s.get("has_contact"): score -= 15
        if load_ms > 4000: score -= 17
        elif load_ms > 3000: score -= 8
        if not s.get("social_links"): score -= 4
        return max(0, min(100, score))

    def _suggestions(self, issues):
        out, seen = [], set()
        for issue in issues:
            if issue.fix and issue.fix not in seen:
                seen.add(issue.fix)
                out.append(issue.fix)
        if not out:
            out.append("Page looks well optimized — keep monitoring performance and content freshness.")
        return out[:14]


