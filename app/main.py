"""SEOwizard FastAPI app v2: crawl, analyze, history, compare, export, dashboard."""

import asyncio
import sys
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import BackgroundTasks, FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.analyzer import Analyzer
from app.crawler import Crawler
from app.export import report_to_csv, report_to_html, report_to_markdown
from app.models import PageResult, SiteReport
from app.report import build_report
from app.storage import compare_reports, data_dir, delete_report, list_reports, load_report, save_report
from app.version import __version__

app = FastAPI(title="SEOwizard - Entire Site Analytic Dashboard", version=__version__)

if getattr(sys, "frozen", False):
    BASE_DIR = Path(sys._MEIPASS)
else:
    BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"

JOBS: Dict[str, Dict[str, Any]] = {}
CRAWLERS: Dict[str, Crawler] = {}
STATS = {"scans_run": 0, "pages_analyzed": 0, "started_at": time.time()}
analyzer = Analyzer()


class AnalyzeRequest(BaseModel):
    url: str
    max_pages: int = 60
    max_depth: int = 3
    respect_robots: bool = True
    include_sitemap: bool = True
    include_subdomains: bool = False


def _clamp(req: AnalyzeRequest):
    req.max_pages = max(1, min(int(req.max_pages or 60), 1000))
    req.max_depth = max(0, min(int(req.max_depth if req.max_depth is not None else 3), 10))
    return req


@app.get("/")
def index():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/health")
def health():
    return {"status": "ok", "version": __version__, "uptime_s": round(time.time() - STATS["started_at"])}


@app.get("/api/version")
def version_info():
    return {"name": "SEOwizard", "version": __version__, "data_dir": str(data_dir())}


@app.get("/api/stats")
def global_stats():
    hist = list_reports(500)
    scores = [h.get("overall_score", 0) for h in hist]
    return {
        "version": __version__,
        "scans_this_session": STATS["scans_run"],
        "pages_this_session": STATS["pages_analyzed"],
        "scans_total_saved": len(hist),
        "sites_scanned": len({h.get("site_url") for h in hist}),
        "avg_overall_score_saved": round(sum(scores) / len(scores)) if scores else 0,
        "running_jobs": sum(1 for j in JOBS.values() if j["status"] == "running"),
    }


@app.post("/analyze")
def start_analyze(req: AnalyzeRequest, background_tasks: BackgroundTasks):
    req = _clamp(req)
    url = (req.url or "").strip()
    if not url:
        raise HTTPException(status_code=400, detail="URL is required")
    job_id = str(uuid.uuid4())[:8]
    JOBS[job_id] = {
        "status": "running", "progress": 0, "report": None, "error": None,
        "pages_crawled": 0, "pages_queued": 0, "current_url": "",
        "cancelled": False, "started_at": time.time(), "site_url": url,
        "options": req.model_dump(),
    }
    STATS["scans_run"] += 1
    background_tasks.add_task(_run_analysis, job_id, req)
    return {"job_id": job_id, "version": __version__}


@app.get("/analyze/{job_id}")
def get_status(job_id: str):
    job = JOBS.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return {
        "job_id": job_id, "status": job["status"], "progress": job["progress"],
        "error": job["error"], "pages_crawled": job.get("pages_crawled", 0),
        "pages_queued": job.get("pages_queued", 0), "current_url": job.get("current_url", ""),
        "cancelled": job.get("cancelled", False),
        "elapsed_s": round(time.time() - job.get("started_at", time.time())),
    }


@app.delete("/analyze/{job_id}")
def cancel_job(job_id: str):
    job = JOBS.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    job["cancelled"] = True
    crawler = CRAWLERS.get(job_id)
    if crawler:
        crawler.cancel()
    if job["status"] == "running":
        job["status"] = "cancelled"
        job["progress"] = 100
    return {"job_id": job_id, "status": job["status"]}


@app.get("/report/{job_id}", response_model=SiteReport)
def get_report(job_id: str):
    job = JOBS.get(job_id)
    if job and job["status"] == "done" and job.get("report") is not None:
        return job["report"]
    saved = load_report(job_id)
    if saved is not None:
        return saved
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    raise HTTPException(status_code=400, detail="Analysis not finished yet")


@app.get("/jobs")
def list_jobs():
    return [
        {"job_id": jid, "status": j["status"], "progress": j["progress"],
         "site_url": j.get("site_url"), "pages_crawled": j.get("pages_crawled", 0)}
        for jid, j in JOBS.items()
    ]


# ---------------- history / compare / export ---------------- #
@app.get("/history")
def history(limit: int = 50):
    return list_reports(max(1, min(limit, 500)))


@app.delete("/history/{job_id}")
def delete_history(job_id: str):
    ok = delete_report(job_id)
    if job_id in JOBS:
        del JOBS[job_id]
    return {"deleted": ok}


@app.get("/compare")
def compare(a: str = Query(...), b: str = Query(...)):
    ra, rb = load_report(a), load_report(b)
    if ra is None:
        ra = (JOBS.get(a) or {}).get("report")
        ra = ra.model_dump() if ra is not None else None
    if rb is None:
        rb = (JOBS.get(b) or {}).get("report")
        rb = rb.model_dump() if rb is not None else None
    if ra is None or rb is None:
        raise HTTPException(status_code=404, detail="One or both reports not found")
    return compare_reports(ra, rb)


@app.get("/report/{job_id}/export")
def export_report(job_id: str, format: str = "json"):
    report = get_report(job_id)
    data = report.model_dump() if hasattr(report, "model_dump") else dict(report)
    fmt = (format or "json").lower()
    safe = "".join(c if c.isalnum() or c in "-_." else "_" for c in str(job_id))
    if fmt == "csv":
        return Response(report_to_csv(data), media_type="text/csv",
                        headers={"Content-Disposition": f"attachment; filename=seowizard-{safe}.csv"})
    if fmt == "markdown" or fmt == "md":
        return PlainTextResponse(report_to_markdown(data),
                                 headers={"Content-Disposition": f"attachment; filename=seowizard-{safe}.md"})
    if fmt == "html":
        return Response(report_to_html(data), media_type="text/html; charset=utf-8",
                        headers={"Content-Disposition": f"attachment; filename=seowizard-{safe}.html"})
    return data


# ---------------- background worker ---------------- #
async def _run_analysis(job_id: str, req: AnalyzeRequest) -> None:
    job = JOBS[job_id]
    url = req.url.strip()

    def on_progress(done: int, queued: int, current: str) -> None:
        job["pages_crawled"] = done
        job["pages_queued"] = queued + done
        job["current_url"] = current
        denom = max(req.max_pages, done + queued, 1)
        job["progress"] = min(85, round(10 + 75 * done / denom))

    try:
        crawler = Crawler(
            start_url=url, max_pages=req.max_pages, max_depth=req.max_depth,
            respect_robots=req.respect_robots, include_sitemap=req.include_sitemap,
            include_subdomains=req.include_subdomains, on_progress=on_progress,
        )
        CRAWLERS[job_id] = crawler
        fetched = await crawler.crawl()
        if job.get("cancelled"):
            job["status"] = "cancelled"
            job["progress"] = 100
            return
        job["progress"] = 88

        pages: List[PageResult] = []
        for entry in fetched:
            if entry.get("error") or entry.get("status_code", 0) == 0:
                pages.append(PageResult(
                    url=entry.get("url", ""), status_code=int(entry.get("status_code", 0) or 0),
                    load_time_ms=int(entry.get("load_time_ms", 0) or 0), word_count=0,
                    seo_score=0, design_score=0, performance_score=0, friction_score=0,
                    accessibility_score=0,
                    issues=[{
                        "severity": "critical", "category": "performance",
                        "title": "Page could not be fetched",
                        "description": entry.get("error") or "Unknown fetch error",
                        "location": entry.get("url", ""),
                        "fix": "Check the URL is online and reachable.",
                    }],
                    suggestions=["Verify the site is online and try again."],
                    friction_points=["Unreachable pages block traffic and sales."],
                    meta={"final_url": entry.get("final_url", entry.get("url", ""))},
                ))
                continue
            try:
                pages.append(analyzer.analyze(entry, url))
            except Exception as exc:  # keep crawl alive on a single bad page
                pages.append(PageResult(
                    url=entry.get("url", ""), status_code=int(entry.get("status_code", 0) or 0),
                    load_time_ms=int(entry.get("load_time_ms", 0) or 0), word_count=0,
                    seo_score=0, design_score=0, performance_score=0, friction_score=0,
                    accessibility_score=0,
                    issues=[{"severity": "major", "category": "seo", "title": "Analysis error on this page",
                             "description": str(exc), "location": entry.get("url", ""),
                             "fix": "Re-run the analysis; if it persists, the page HTML may be malformed."}],
                    suggestions=[], friction_points=[],
                ))

        job["progress"] = 96
        report = build_report(job_id, url, pages)
        report_dict = report.model_dump()
        report_dict["metrics"]["sitemap_urls_found"] = crawler.sitemap_urls_found
        report_dict["metrics"]["blocked_by_robots"] = crawler.blocked_by_robots
        report_dict["metrics"]["scan_seconds"] = round(time.time() - job.get("started_at", time.time()), 1)
        report_dict["metrics"]["options"] = req.model_dump()
        # rebuild SiteReport so extra metrics are retained in the typed model
        report = SiteReport(**report_dict)
        job["report"] = report
        STATS["pages_analyzed"] += len(pages)
        save_report(report.model_dump())
        job["progress"] = 100
        job["status"] = "done"
    except Exception as exc:  # noqa: BLE001
        if job.get("cancelled"):
            job["status"] = "cancelled"
        else:
            job["status"] = "error"
            job["error"] = str(exc)
        job["progress"] = 100
    finally:
        CRAWLERS.pop(job_id, None)


app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
