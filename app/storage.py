"""Persistent scan history.

Reports are saved next to the app (project/data, or next to the EXE for
desktop/portable builds so a USB portable copy keeps its own history).
"""

import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional


def data_dir() -> Path:
    env = os.environ.get("SEOWIZARD_DATA_DIR")
    if env:
        base = Path(env)
    elif getattr(sys, "frozen", False):
        # folder containing the .exe (portable onedir or desktop onefile)
        base = Path(sys.executable).resolve().parent / "data"
    else:
        base = Path(__file__).resolve().parent.parent / "data"
    base.mkdir(parents=True, exist_ok=True)
    return base


def reports_dir() -> Path:
    d = data_dir() / "reports"
    d.mkdir(parents=True, exist_ok=True)
    return d


def save_report(report: Dict[str, Any]) -> None:
    try:
        path = reports_dir() / f"{report.get('job_id', 'unknown')}.json"
        path.write_text(json.dumps(report, ensure_ascii=False, default=str), encoding="utf-8")
    except Exception:
        pass


def list_reports(limit: int = 50) -> List[Dict[str, Any]]:
    out = []
    try:
        files = sorted(reports_dir().glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    except Exception:
        return out
    for f in files[:limit]:
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
            out.append({
                "job_id": data.get("job_id"),
                "site_url": data.get("site_url"),
                "crawled_at": data.get("crawled_at"),
                "total_pages": data.get("total_pages", 0),
                "overall_score": data.get("overall_score", 0),
                "overall_seo_score": data.get("overall_seo_score", 0),
                "overall_design_score": data.get("overall_design_score", 0),
                "overall_performance_score": data.get("overall_performance_score", 0),
                "overall_friction_score": data.get("overall_friction_score", 0),
                "overall_accessibility_score": data.get("overall_accessibility_score", 0),
                "version": data.get("version", ""),
            })
        except Exception:
            continue
    return out


def load_report(job_id: str) -> Optional[Dict[str, Any]]:
    p = reports_dir() / f"{job_id}.json"
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return None


def delete_report(job_id: str) -> bool:
    p = reports_dir() / f"{job_id}.json"
    if p.exists():
        try:
            p.unlink()
            return True
        except Exception:
            return False
    return False


def compare_reports(a: Dict[str, Any], b: Dict[str, Any]) -> Dict[str, Any]:
    """b minus a for each headline score (positive = improved)."""
    keys = ["overall_score", "overall_seo_score", "overall_design_score",
            "overall_performance_score", "overall_friction_score", "overall_accessibility_score"]
    deltas = {k: int(b.get(k, 0) or 0) - int(a.get(k, 0) or 0) for k in keys}
    return {
        "from": {"job_id": a.get("job_id"), "site_url": a.get("site_url"), "crawled_at": a.get("crawled_at")},
        "to": {"job_id": b.get("job_id"), "site_url": b.get("site_url"), "crawled_at": b.get("crawled_at")},
        "deltas": deltas,
        "pages_delta": int(b.get("total_pages", 0) or 0) - int(a.get("total_pages", 0) or 0),
    }
