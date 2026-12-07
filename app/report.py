"""Aggregation: turns per-page results into a full site report with ratings."""

from collections import Counter
from typing import Any, Dict, List

from app.models import PageResult, SiteReport


def build_report(job_id: str, site_url: str, pages: List[PageResult]) -> SiteReport:
    total = len(pages)
    if total == 0:
        return SiteReport(
            job_id=job_id,
            site_url=site_url,
            crawled_at=_now(),
            total_pages=0,
            overall_seo_score=0,
            overall_design_score=0,
            overall_score=0,
            summary=["No pages were crawled. Check the URL and try again."],
            top_suggestions=[],
            top_friction_points=[],
            issues_by_category={},
            rating_explanation={},
        )

    seo_scores = [p.seo_score for p in pages]
    design_scores = [p.design_score for p in pages]
    overall_seo = round(sum(seo_scores) / total)
    overall_design = round(sum(design_scores) / total)
    overall = round((overall_seo * 0.6) + (overall_design * 0.4))

    # aggregate issues
    cat_counter: Counter[str] = Counter()
    sev_counter: Counter[str] = Counter()
    all_suggestions: List[str] = []
    all_friction: List[str] = []
    for p in pages:
        for issue in p.issues:
            cat_counter[issue.category] += 1
            sev_counter[issue.severity] += 1
        all_suggestions.extend(p.suggestions)
        all_friction.extend(p.friction_points)

    # de-dupe suggestions preserving order
    seen = set()
    top_suggestions = []
    for s in all_suggestions:
        if s not in seen:
            seen.add(s)
            top_suggestions.append(s)
    top_suggestions = top_suggestions[:10]

    seen_f = set()
    top_friction = []
    for f in all_friction:
        if f not in seen_f:
            seen_f.add(f)
            top_friction.append(f)
    top_friction = top_friction[:10]

    summary = _summary_lines(total, overall_seo, overall_design, overall,
                             sev_counter, cat_counter)

    rating_explanation = {
        "overall": _explain_overall(overall),
        "seo": _explain_seo(overall_seo, sev_counter, cat_counter),
        "design": _explain_design(overall_design),
        "friction": _explain_friction(cat_counter),
    }

    return SiteReport(
        job_id=job_id,
        site_url=site_url,
        crawled_at=_now(),
        total_pages=total,
        pages=pages,
        overall_seo_score=overall_seo,
        overall_design_score=overall_design,
        overall_score=overall,
        summary=summary,
        top_suggestions=top_suggestions,
        top_friction_points=top_friction,
        issues_by_category=dict(cat_counter),
        rating_explanation=rating_explanation,
    )


# ---------------------------------------------------------------------- #
# helpers
# ---------------------------------------------------------------------- #
def _now() -> str:
    from datetime import datetime, timezone
    return datetime.now(timezone.utc).isoformat()


def _grade(score: int) -> str:
    if score >= 90:
        return "A"
    if score >= 80:
        return "B"
    if score >= 70:
        return "C"
    if score >= 60:
        return "D"
    return "F"


def _summary_lines(total: int, seo: int, design: int, overall: int,
                   sev: Counter[str], cat: Counter[str]) -> List[str]:
    lines = [
        f"Analyzed {total} page(s).",
        f"Overall score: {overall}/100 (Grade {_grade(overall)}).",
        f"SEO score: {seo}/100 | Design score: {design}/100.",
    ]
    crit = sev.get("critical", 0)
    major = sev.get("major", 0)
    if crit:
        lines.append(f"{crit} critical issue(s) found — fix these first; they block indexing or sales.")
    if major:
        lines.append(f"{major} major issue(s) — these meaningfully hurt rankings and conversions.")
    if cat.get("friction", 0):
        lines.append(f"{cat['friction']} purchase-friction point(s) detected — these directly affect sales.")
    if seo >= 80:
        lines.append("Strong SEO foundation; keep content fresh and monitor Core Web Vitals.")
    elif seo < 50:
        lines.append("SEO needs significant work before the site can compete in search results.")
    return lines


def _explain_overall(score: int) -> str:
    if score >= 85:
        return ("Excellent overall health. The site is well optimized for search and usability, "
                "which supports strong traffic, reputation, and sales.")
    if score >= 70:
        return ("Good overall health with room for improvement. Fixing the major issues below will "
                "boost rankings and conversion rate.")
    if score >= 50:
        return ("Fair overall health. Several SEO, design, or friction issues are holding the site back "
                "from reaching its traffic and sales potential.")
    return ("Poor overall health. Critical issues are likely preventing the site from ranking, "
            "gaining trust, and converting visitors into customers.")


def _explain_seo(score: int, sev: Counter[str], cat: Counter[str]) -> str:
    base = ("SEO measures how easily search engines can find, read, and rank your pages. "
            "It factors in titles, meta descriptions, headings, image alt text, HTTPS, "
            "structured data, internal linking, and content depth.")
    if score >= 80:
        return base + " Your pages are well optimized for search."
    if score >= 50:
        return base + " Several on-page SEO elements are missing or suboptimal."
    return base + " Major SEO gaps exist; search engines will struggle to rank these pages."


def _explain_design(score: int) -> str:
    base = ("Design measures usability and mobile-readiness: responsive viewport, scalable typography, "
            "clean CSS, and accessible touch targets. Good design keeps visitors on the page longer.")
    if score >= 80:
        return base + " The design is modern and mobile-friendly."
    if score >= 50:
        return base + " There are usability issues that may frustrate visitors."
    return base + " Significant design flaws—especially missing mobile viewport—will drive visitors away."


def _explain_friction(cat: Counter[str]) -> str:
    count = cat.get("friction", 0)
    if count == 0:
        return ("Friction points are obstacles that stop a visitor from buying (hidden prices, missing trust "
                "signals, no contact info, slow pages, long forms). None were strongly detected here.")
    if count >= 4:
        return (f"Friction points are obstacles that stop a visitor from buying (hidden prices, missing trust "
                f"signals, no contact info, slow pages, long forms). {count} friction issue(s) detected—these "
                f"directly reduce sales and should be addressed immediately.")
    return (f"Friction points are obstacles that stop a visitor from buying. {count} friction issue(s) detected "
            f"—fixing them can meaningfully improve conversion.")
