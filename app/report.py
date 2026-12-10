"""Aggregation v2: per-page results -> full site report with ratings, metrics,
chart data, duplicate detection and prioritized recommendations."""

from collections import Counter
from typing import Any, Dict, List

from app.models import PageResult, Recommendation, SiteReport
from app.version import __version__

SEVERITY_WEIGHT = {"critical": 4, "major": 3, "minor": 2, "info": 1}
IMPACT_BY_SEVERITY = {"critical": "high", "major": "high", "minor": "medium", "info": "low"}


def build_report(job_id: str, site_url: str, pages: List[PageResult]) -> SiteReport:
    total = len(pages)
    if total == 0:
        return SiteReport(job_id=job_id, site_url=site_url, crawled_at=_now(), total_pages=0,
                          version=__version__,
                          summary=["No pages were crawled. Check the URL and try again."])

    def avg(attr):
        return round(sum(getattr(p, attr) for p in pages) / total)

    overall_seo = avg("seo_score")
    overall_design = avg("design_score")
    overall_perf = avg("performance_score")
    overall_friction = avg("friction_score")
    overall_access = avg("accessibility_score")
    overall = round(overall_seo * 0.35 + overall_design * 0.20 + overall_perf * 0.15
                    + overall_friction * 0.20 + overall_access * 0.10)

    cat_counter: Counter = Counter()
    sev_counter: Counter = Counter()
    title_counter: Counter = Counter()
    all_suggestions: List[str] = []
    all_friction: List[str] = []
    for p in pages:
        for issue in p.issues:
            cat_counter[issue.category] += 1
            sev_counter[issue.severity] += 1
            title_counter[f"{issue.category}::{issue.title}"] += 1
        all_suggestions.extend(p.suggestions)
        all_friction.extend(p.friction_points)

    def dedupe(seq, limit):
        seen, out = set(), []
        for x in seq:
            if x not in seen:
                seen.add(x); out.append(x)
            if len(out) >= limit:
                break
        return out

    top_suggestions = dedupe(all_suggestions, 14)
    top_friction = dedupe(all_friction, 14)

    metrics = _metrics(pages, cat_counter, sev_counter)
    duplicates = _duplicates(pages)
    recommendations = _recommendations(pages, title_counter)
    charts = _charts(pages, cat_counter, sev_counter, title_counter)

    sorted_by_overall = sorted(pages, key=lambda p: _page_overall(p), reverse=True)
    best_pages = [p.url for p in sorted_by_overall[:5]]
    worst_pages = [p.url for p in sorted_by_overall[-5:][::-1]]
    slowest_pages = [p.url for p in sorted(pages, key=lambda p: p.load_time_ms, reverse=True)[:5]]
    top_issues = [
        {"title": t.split("::", 1)[1] if "::" in t else t,
         "category": t.split("::", 1)[0] if "::" in t else "seo", "count": c}
        for t, c in title_counter.most_common(12)
    ]
    ecommerce = {
        "pages_with_cart_action": sum(1 for p in pages if p.meta.get("has_cart_action")),
        "pages_with_price": sum(1 for p in pages if p.meta.get("price_found")),
        "ecommerce_pages": sum(1 for p in pages if p.meta.get("is_ecommerce")),
        "avg_trust_signals": round(sum(len(p.meta.get("trust_signals") or []) for p in pages) / total, 1),
    }

    summary = _summary_lines(total, overall_seo, overall_design, overall, overall_perf,
                             overall_friction, sev_counter, cat_counter, metrics, duplicates)
    rating_explanation = {
        "overall": _explain_overall(overall),
        "seo": _explain_seo(overall_seo),
        "design": _explain_design(overall_design),
        "performance": _explain_perf(overall_perf),
        "friction": _explain_friction(overall_friction, cat_counter),
        "accessibility": _explain_access(overall_access),
    }

    return SiteReport(
        job_id=job_id, site_url=site_url, crawled_at=_now(), total_pages=total, pages=pages,
        overall_seo_score=overall_seo, overall_design_score=overall_design,
        overall_performance_score=overall_perf, overall_friction_score=overall_friction,
        overall_accessibility_score=overall_access, overall_score=overall,
        summary=summary, top_suggestions=top_suggestions, top_friction_points=top_friction,
        issues_by_category=dict(cat_counter), issues_by_severity=dict(sev_counter),
        rating_explanation=rating_explanation,
        version=__version__, metrics=metrics, charts=charts, recommendations=recommendations,
        duplicates=duplicates, slowest_pages=slowest_pages, best_pages=best_pages,
        worst_pages=worst_pages, top_issues=top_issues,
        top_external_domains=metrics.get("top_external_domains", []), ecommerce=ecommerce,
    )


def _page_overall(p: PageResult) -> int:
    return round(p.seo_score * 0.35 + p.design_score * 0.20 + p.performance_score * 0.15
                 + p.friction_score * 0.20 + p.accessibility_score * 0.10)


def _metrics(pages, cat_counter, sev_counter):
    total = len(pages)
    loads = sorted(p.load_time_ms for p in pages)
    def pct(q):
        return loads[min(total - 1, int(q * total))] if loads else 0
    total_images = sum(p.meta.get("total_images", 0) for p in pages)
    missing_alt = sum(p.images_without_alt for p in pages)
    ext: Counter = Counter()
    for p in pages:
        for d in p.meta.get("external_domains") or []:
            ext[d.get("domain", "")] += int(d.get("count", 0))
    status_dist = Counter(str(p.status_code) for p in pages)
    return {
        "total_words": sum(p.word_count for p in pages),
        "avg_words_per_page": round(sum(p.word_count for p in pages) / total),
        "avg_load_ms": round(sum(p.load_time_ms for p in pages) / total),
        "median_load_ms": pct(0.5),
        "p90_load_ms": pct(0.9),
        "slow_pages_over_3s": sum(1 for p in pages if p.load_time_ms > 3000),
        "https_pct": round(100 * sum(1 for p in pages if p.meta.get("https")) / total),
        "total_images": total_images,
        "missing_alt": missing_alt,
        "alt_coverage_pct": round(100 * (total_images - missing_alt) / total_images) if total_images else 100,
        "total_internal_links": sum(p.internal_links for p in pages),
        "total_external_links": sum(p.external_links for p in pages),
        "top_external_domains": [{"domain": d, "count": c} for d, c in ext.most_common(10) if d],
        "pages_with_title": sum(1 for p in pages if p.title),
        "pages_with_meta_desc": sum(1 for p in pages if p.meta_description),
        "pages_with_h1": sum(1 for p in pages if p.h1_count == 1),
        "pages_with_schema": sum(1 for p in pages if p.meta.get("has_schema")),
        "pages_with_og": sum(1 for p in pages if p.meta.get("has_og")),
        "pages_with_viewport": sum(1 for p in pages if p.meta.get("viewport")),
        "total_scripts": sum(p.meta.get("scripts", 0) for p in pages),
        "total_stylesheets": sum(p.meta.get("stylesheets", 0) for p in pages),
        "status_distribution": dict(status_dist),
        "total_issues": sum(cat_counter.values()),
        "critical_issues": sev_counter.get("critical", 0),
        "major_issues": sev_counter.get("major", 0),
        "estimated_reading_minutes_total": sum(p.meta.get("reading_minutes", 0) for p in pages),
    }


def _duplicates(pages):
    def dup(attr):
        c: Counter = Counter()
        urls: Dict[str, List[str]] = {}
        for p in pages:
            v = getattr(p, attr, None)
            if v:
                c[v] += 1
                urls.setdefault(v, []).append(p.url)
        return [{"value": v, "count": n, "urls": urls[v][:6]} for v, n in c.most_common() if n > 1][:10]
    return {"titles": dup("title"), "meta_descriptions": dup("meta_description")}


def _charts(pages, cat_counter, sev_counter, title_counter):
    overall_scores = [_page_overall(p) for p in pages]
    buckets = [0] * 5
    for sc in overall_scores:
        buckets[min(4, sc // 20)] += 1
    loads = [p.load_time_ms for p in pages]
    load_buckets = [0] * 4
    for lm in loads:
        if lm < 1000: load_buckets[0] += 1
        elif lm < 2000: load_buckets[1] += 1
        elif lm < 3000: load_buckets[2] += 1
        else: load_buckets[3] += 1
    top_pages = sorted(pages, key=lambda p: -len(p.issues))[:10]
    return {
        "score_distribution": {"labels": ["0-19", "20-39", "40-59", "60-79", "80-100"], "data": buckets},
        "load_distribution": {"labels": ["<1s", "1-2s", "2-3s", ">3s"], "data": load_buckets},
        "issues_by_category": dict(cat_counter),
        "issues_by_severity": dict(sev_counter),
        "top_issues": [{"title": t.split("::", 1)[-1], "count": c} for t, c in title_counter.most_common(10)],
        "slowest": [{"url": p.url, "load_time_ms": p.load_time_ms} for p in sorted(pages, key=lambda x: -x.load_time_ms)[:10]],
        "issues_per_page": [
            {"url": p.url, "issues": len(p.issues),
             "critical": sum(1 for i in p.issues if i.severity == "critical"),
             "major": sum(1 for i in p.issues if i.severity == "major")}
            for p in top_pages
        ],
        "words_vs_seo": [{"x": p.word_count, "y": p.seo_score, "url": p.url} for p in pages],
        "load_vs_seo": [{"x": p.load_time_ms, "y": p.seo_score, "url": p.url} for p in pages],
        "page_scores": [
            {"url": p.url, "seo": p.seo_score, "design": p.design_score,
             "performance": p.performance_score, "friction": p.friction_score,
             "accessibility": p.accessibility_score, "overall": _page_overall(p)}
            for p in pages
        ],
    }


def _recommendations(pages, title_counter):
    # group fixes by issue title -> best (highest severity) recommendation
    fix_by_title: Dict[str, Dict[str, Any]] = {}
    for p in pages:
        for issue in p.issues:
            key = issue.title
            entry = fix_by_title.setdefault(key, {
                "category": issue.category, "impact": IMPACT_BY_SEVERITY.get(issue.severity, "medium"),
                "severity_rank": SEVERITY_WEIGHT.get(issue.severity, 1),
                "text": issue.fix, "pages": set(), "example": p.url})
            entry["pages"].add(p.url)
            r = SEVERITY_WEIGHT.get(issue.severity, 1)
            if r > entry["severity_rank"]:
                entry["severity_rank"] = r
                entry["impact"] = IMPACT_BY_SEVERITY.get(issue.severity, "medium")
                entry["text"] = issue.fix
    recs = []
    for key, e in fix_by_title.items():
        effort = "low" if e["severity_rank"] >= 3 else ("medium" if e["severity_rank"] == 2 else "low")
        if "schema" in (e["text"] or "").lower() or "canonical" in (e["text"] or "").lower():
            effort = "medium"
        recs.append(Recommendation(
            priority=5 - e["severity_rank"], category=e["category"], impact=e["impact"],
            effort=effort, text=e["text"], pages_affected=len(e["pages"]), example_url=e["example"]))
    recs.sort(key=lambda r: (r.priority, -r.pages_affected))
    return recs[:15]


def _now():
    from datetime import datetime, timezone
    return datetime.now(timezone.utc).isoformat()


def _grade(score):
    return "A" if score >= 90 else "B" if score >= 80 else "C" if score >= 70 else "D" if score >= 60 else "F"


def _summary_lines(total, seo, design, overall, perf, friction, sev, cat, metrics, duplicates):
    lines = [
        f"Analyzed {total} page(s) — {metrics.get('total_words', 0):,} words in total.",
        f"Overall score: {overall}/100 (Grade {_grade(overall)}).",
        f"SEO {seo}/100 · Design {design}/100 · Performance {perf}/100 · Conversion readiness {friction}/100.",
        f"Median load {metrics.get('median_load_ms', 0)} ms · {metrics.get('https_pct', 0)}% HTTPS · "
        f"{metrics.get('pages_with_title', 0)}/{total} pages have a title.",
    ]
    if sev.get("critical"):
        lines.append(f"{sev['critical']} critical issue(s) — fix these first; they block indexing or sales.")
    if sev.get("major"):
        lines.append(f"{sev['major']} major issue(s) — these meaningfully hurt rankings and conversions.")
    if cat.get("friction"):
        lines.append(f"{cat['friction']} purchase-friction point(s) detected — these directly affect sales.")
    if duplicates.get("titles"):
        lines.append(f"{len(duplicates['titles'])} duplicated page title(s) found — unique titles help every page rank.")
    if metrics.get("missing_alt"):
        lines.append(f"{metrics['missing_alt']} image(s) are missing alt text ({metrics.get('alt_coverage_pct', 100)}% alt coverage).")
    if seo >= 80:
        lines.append("Strong SEO foundation; keep content fresh and monitor Core Web Vitals.")
    elif seo < 50:
        lines.append("SEO needs significant work before the site can compete in search results.")
    return lines


def _explain_overall(score):
    if score >= 85: return "Excellent overall health. The site is well optimized for search, speed, usability and conversion, which supports strong traffic, reputation, and sales."
    if score >= 70: return "Good overall health with room for improvement. Fixing the major issues below will boost rankings and conversion rate."
    if score >= 50: return "Fair overall health. Several SEO, design, performance, or friction issues are holding the site back from reaching its traffic and sales potential."
    return "Poor overall health. Critical issues are likely preventing the site from ranking, gaining trust, and converting visitors into customers."


def _explain_seo(score):
    base = ("SEO measures how easily search engines can find, read, and rank your pages. It factors in titles, "
            "meta descriptions, headings, image alt text, HTTPS, structured data, social tags, and content depth.")
    return base + (" Your pages are well optimized for search." if score >= 80 else
                   " Several on-page SEO elements are missing or suboptimal." if score >= 50 else
                   " Major SEO gaps exist; search engines will struggle to rank these pages.")


def _explain_design(score):
    base = ("Design measures usability and mobile-readiness: responsive viewport, semantic landmarks, "
            "scalable typography, and clean, maintainable CSS.")
    return base + (" The design is modern and mobile-friendly." if score >= 80 else
                   " There are usability issues that may frustrate visitors." if score >= 50 else
                   " Significant design flaws — especially a missing mobile viewport — will drive visitors away.")


def _explain_perf(score):
    base = ("Performance shows how fast pages load. Slow pages rank lower in Google and lose impatient visitors "
            "before they ever see your offer.")
    return base + (" Pages load quickly." if score >= 80 else
                   " Some pages are slower than they should be." if score >= 50 else
                   " Load times will cost you rankings and customers.")


def _explain_friction(score, cat):
    count = cat.get("friction", 0)
    base = ("Conversion readiness shows how easy it is to buy: visible prices, clear calls to action, trust signals, "
            "contact info, and fast pages. Friction here directly reduces sales.")
    if count == 0: return base + " None were strongly detected here."
    return base + f" {count} friction issue(s) detected — fixing these can meaningfully lift conversion and revenue."


def _explain_access(score):
    base = ("Accessibility checks labels on form fields, names on icon buttons/links, and other basics that let "
            "every visitor — including screen-reader users — use your site.")
    return base + (" Accessible basics look good." if score >= 80 else
                   " Some accessibility basics are missing." if score >= 50 else
                   " Several barriers will exclude disabled visitors (and hurt SEO).")
