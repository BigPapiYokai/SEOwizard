"""SEOwizard FastAPI application: crawl, analyze, and serve the dashboard."""

import uuid
from pathlib import Path
from typing import Any, Dict, List

from fastapi import BackgroundTasks, FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app.analyzer import Analyzer
from app.crawler import Crawler
from app.models import PageResult, SiteReport
from app.report import build_report

app = FastAPI(title="SEOwizard - Entire Site Analytic Dashboard")

# Resolve the project root so the app works both from source and when frozen
# into a single EXE by PyInstaller (sys._MEIPASS).
if getattr(__import__("sys"), "frozen", False):  # PyInstaller bundle
    BASE_DIR = Path(__import__("sys")._MEIPASS)
else:
    BASE_DIR = Path(__file__).resolve().parent.parent

STATIC_DIR = BASE_DIR / "static"

# In-memory job store (resets on restart). Sufficient for a single-user desktop app.
JOBS: Dict[str, Dict[str, Any]] = {}

analyzer = Analyzer()


class AnalyzeRequest(BaseModel):
    url: str
    max_pages: int = 60
    max_depth: int = 3


@app.get("/")
def index():
    return FileResponse(STATIC_DIR / "index.html")


@app.post("/analyze")
def start_analyze(req: AnalyzeRequest, background_tasks: BackgroundTasks):
    url = req.url.strip()
    if not url:
        raise HTTPException(status_code=400, detail="URL is required")
    job_id = str(uuid.uuid4())[:8]
    JOBS[job_id] = {"status": "running", "progress": 0, "report": None, "error": None}
    background_tasks.add_task(_run_analysis, job_id, url, req.max_pages, req.max_depth)
    return {"job_id": job_id}


@app.get("/analyze/{job_id}")
def get_status(job_id: str):
    job = JOBS.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return {
        "job_id": job_id,
        "status": job["status"],
        "progress": job["progress"],
        "error": job["error"],
    }


@app.get("/report/{job_id}", response_model=SiteReport)
def get_report(job_id: str):
    job = JOBS.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    if job["status"] != "done":
        raise HTTPException(status_code=400, detail="Analysis not finished yet")
    return job["report"]


@app.get("/jobs")
def list_jobs():
    return [{"job_id": j, "status": j and JOBS[j]["status"]} for j in JOBS]


# ---------------------------------------------------------------------- #
# background worker
# ---------------------------------------------------------------------- #
async def _run_analysis(job_id: str, url: str, max_pages: int, max_depth: int) -> None:
    job = JOBS[job_id]
    try:
        crawler = Crawler(start_url=url, max_pages=max_pages, max_depth=max_depth)
        fetched = await crawler.crawl()
        job["progress"] = 60

        pages: List[PageResult] = []
        for entry in fetched:
            if entry.get("error") or entry.get("status_code", 0) == 0:
                # still record a placeholder page so the user sees what failed
                pages.append(PageResult(
                    url=entry.get("url", ""),
                    status_code=int(entry.get("status_code", 0) or 0),
                    load_time_ms=int(entry.get("load_time_ms", 0) or 0),
                    word_count=0,
                    seo_score=0,
                    design_score=0,
                    issues=[{
                        "severity": "critical",
                        "category": "performance",
                        "title": "Page could not be fetched",
                        "description": entry.get("error") or "Unknown fetch error",
                        "location": entry.get("url", ""),
                        "fix": "Check the URL is online and reachable.",
                    }],
                    suggestions=["Verify the site is online and try again."],
                    friction_points=["Unreachable pages block traffic and sales."],
                ))
                continue
            pages.append(analyzer.analyze(entry, url))

        job["progress"] = 90
        report = build_report(job_id, url, pages)
        job["report"] = report
        job["progress"] = 100
        job["status"] = "done"
    except Exception as exc:  # noqa: BLE001
        job["status"] = "error"
        job["error"] = str(exc)
        job["progress"] = 100


# mount static files LAST so API routes take precedence
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
