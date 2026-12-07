"""Pydantic data models for SEOwizard analysis results."""

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel


class Issue(BaseModel):
    """A single finding on a page."""
    severity: str  # "critical" | "major" | "minor" | "info"
    category: str  # "seo" | "design" | "friction" | "performance"
    title: str
    description: str
    location: Optional[str] = None  # page url or CSS selector hint
    fix: str


class PageResult(BaseModel):
    """Analysis result for a single page."""
    url: str
    status_code: int
    load_time_ms: int
    word_count: int
    seo_score: int
    design_score: int
    title: Optional[str] = None
    meta_description: Optional[str] = None
    h1_count: int = 0
    images_without_alt: int = 0
    internal_links: int = 0
    external_links: int = 0
    issues: List[Issue] = []
    suggestions: List[str] = []
    friction_points: List[str] = []
    meta: Dict[str, Any] = {}


class SiteReport(BaseModel):
    """Aggregated report for an entire site."""
    job_id: str
    site_url: str
    crawled_at: str
    total_pages: int
    pages: List[PageResult] = []
    overall_seo_score: int = 0
    overall_design_score: int = 0
    overall_score: int = 0
    summary: List[str] = []
    top_suggestions: List[str] = []
    top_friction_points: List[str] = []
    issues_by_category: Dict[str, int] = {}
    rating_explanation: Dict[str, str] = {}
