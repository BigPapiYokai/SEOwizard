"""Report exporters: CSV (pages + issues), Markdown summary, standalone HTML."""

import csv
import html as html_lib
import io
from typing import Any, Dict


def _score_word(score: int) -> str:
    return "Excellent" if score >= 85 else "Good" if score >= 70 else "Fair" if score >= 50 else "Poor"


def report_to_csv(report: Dict[str, Any]) -> str:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["SEOwizard Site Report"])
    w.writerow(["Site", report.get("site_url", "")])
    w.writerow(["Crawled at", report.get("crawled_at", "")])
    w.writerow(["Overall", f"{report.get('overall_score', 0)}/100",
                f"SEO {report.get('overall_seo_score', 0)}",
                f"Design {report.get('overall_design_score', 0)}",
                f"Performance {report.get('overall_performance_score', 0)}",
                f"Conversion readiness {report.get('overall_friction_score', 0)}",
                f"Accessibility {report.get('overall_accessibility_score', 0)}"])
    w.writerow([])
    w.writerow(["PAGE", "STATUS", "LOAD_MS", "WORDS", "SEO", "DESIGN", "PERFORMANCE",
                "CONVERSION", "ACCESSIBILITY", "TITLE", "META_DESCRIPTION"])
    for p in report.get("pages", []):
        w.writerow([p.get("url", ""), p.get("status_code", ""), p.get("load_time_ms", ""),
                    p.get("word_count", ""), p.get("seo_score", ""), p.get("design_score", ""),
                    p.get("performance_score", ""), p.get("friction_score", ""),
                    p.get("accessibility_score", ""), p.get("title") or "",
                    p.get("meta_description") or ""])
    w.writerow([])
    w.writerow(["SEVERITY", "CATEGORY", "ISSUE", "PAGE", "DESCRIPTION", "FIX"])
    for p in report.get("pages", []):
        for i in p.get("issues", []):
            w.writerow([i.get("severity", ""), i.get("category", ""), i.get("title", ""),
                        p.get("url", ""), i.get("description", ""), i.get("fix", "")])
    return buf.getvalue()


def report_to_markdown(report: Dict[str, Any]) -> str:
    lines = [
        f"# SEOwizard Report — {report.get('site_url', '')}",
        "",
        f"- Crawled: {report.get('crawled_at', '')}",
        f"- Pages analyzed: {report.get('total_pages', 0)}",
        f"- **Overall: {report.get('overall_score', 0)}/100 ({_score_word(report.get('overall_score', 0))})**",
        f"- SEO: {report.get('overall_seo_score', 0)}/100 · Design: {report.get('overall_design_score', 0)}/100 · "
        f"Performance: {report.get('overall_performance_score', 0)}/100 · "
        f"Conversion readiness: {report.get('overall_friction_score', 0)}/100 · "
        f"Accessibility: {report.get('overall_accessibility_score', 0)}/100",
        "",
        "## Summary",
    ]
    for s in report.get("summary", []):
        lines.append(f"- {s}")
    lines += ["", "## Top recommendations"]
    for r in report.get("recommendations") or []:
        lines.append(f"- [{str(r.get('impact', '')).upper()} impact · {r.get('pages_affected', 0)} page(s)] {r.get('text', '')}")
    if not report.get("recommendations"):
        for s in report.get("top_suggestions", []):
            lines.append(f"- {s}")
    lines += ["", "## Purchase-friction points"]
    for f in report.get("top_friction_points", []):
        lines.append(f"- {f}")
    lines += ["", "## Pages", "", "| Page | Status | Load | SEO | Design | Perf | Conv. | Words | Issues |",
              "|---|---|---|---|---|---|---|---|---|---|"]
    for p in report.get("pages", []):
        url = str(p.get("url", "")).replace("|", "\\|")
        lines.append(
            f"| {url} | {p.get('status_code', '')} | {p.get('load_time_ms', '')}ms | {p.get('seo_score', '')} | "
            f"{p.get('design_score', '')} | {p.get('performance_score', '')} | {p.get('friction_score', '')} | "
            f"{p.get('word_count', '')} | {len(p.get('issues') or [])} |")
    return "\n".join(lines) + "\n"


def report_to_html(report: Dict[str, Any]) -> str:
    e = html_lib.escape
    site = e(str(report.get("site_url", "")))
    rows = ""
    for p in report.get("pages", []):
        rows += (f"<tr><td>{e(str(p.get('url','')))}</td><td>{p.get('status_code','')}</td>"
                 f"<td>{p.get('load_time_ms','')} ms</td><td>{p.get('seo_score','')}</td>"
                 f"<td>{p.get('design_score','')}</td><td>{p.get('performance_score','')}</td>"
                 f"<td>{p.get('friction_score','')}</td><td>{p.get('word_count','')}</td>"
                 f"<td>{len(p.get('issues') or [])}</td></tr>")
    summary = "".join(f"<li>{e(str(s))}</li>" for s in report.get("summary", []))
    recs = "".join(f"<li>{e(str(r.get('text','')))} <em>({r.get('pages_affected',0)} page(s))</em></li>"
                   for r in (report.get("recommendations") or []))
    if not recs:
        recs = "".join(f"<li>{e(str(s))}</li>" for s in report.get("top_suggestions", []))
    friction = "".join(f"<li>{e(str(f))}</li>" for f in report.get("top_friction_points", []))
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>SEOwizard Report — {site}</title>
<style>body{{font-family:Segoe UI,Arial,sans-serif;margin:40px;color:#1f2937}}
table{{border-collapse:collapse;width:100%}}th,td{{border:1px solid #d1d5db;padding:6px 8px;font-size:13px}}
th{{background:#f3f4f6;text-align:left}}.scores{{display:flex;gap:16px;flex-wrap:wrap}}
.score{{border:1px solid #d1d5db;border-radius:10px;padding:14px 20px;text-align:center}}
.score b{{font-size:28px;display:block}}</style></head>
<body><h1>SEOwizard Report</h1><p><strong>{site}</strong> · {e(str(report.get('crawled_at','')))} · {report.get('total_pages',0)} pages</p>
<div class="scores">
<div class="score">Overall<b>{report.get('overall_score',0)}</b></div>
<div class="score">SEO<b>{report.get('overall_seo_score',0)}</b></div>
<div class="score">Design<b>{report.get('overall_design_score',0)}</b></div>
<div class="score">Performance<b>{report.get('overall_performance_score',0)}</b></div>
<div class="score">Conversion<b>{report.get('overall_friction_score',0)}</b></div>
<div class="score">Accessibility<b>{report.get('overall_accessibility_score',0)}</b></div>
</div><h2>Summary</h2><ul>{summary}</ul><h2>Top recommendations</h2><ul>{recs}</ul>
<h2>Purchase-friction points</h2><ul>{friction}</ul><h2>Pages</h2>
<table><tr><th>Page</th><th>Status</th><th>Load</th><th>SEO</th><th>Design</th><th>Perf</th><th>Conv.</th><th>Words</th><th>Issues</th></tr>{rows}</table>
<p style="color:#6b7280">Generated by SEOwizard v{report.get('version','2.0.0')}</p></body></html>"""
