# SEOwizard — Entire Site Analytic Dashboard

A desktop-friendly web application that crawls a website page by page and produces a full SEO, design, and purchase-friction analysis with ratings, explanations, and improvement suggestions.

## Features

* **Search bar** — enter any website URL
* **Site crawler** — walks the entire site page by page (respects `robots.txt`, same-domain only, polite delays)
* **Three ratings** — SEO rating, Design rating, and Overall rating (0–100 + letter grade)
* **Explanations** — plain-English "why this score" for every rating
* **Issue dashboard** — categorized, severity-colored findings with locations and fixes
* **Improvement suggestions** — prioritized actions to boost SEO ranking and traffic
* **Purchase friction detection** — points out conversion killers (hidden prices, missing trust signals, no contact info, slow pages, long forms)
* **Page-by-page table** — every crawled page with its individual scores
* **Charts** — issues by category and severity distribution (Chart.js)

## Tech stack

* Backend: Python + FastAPI
* Crawling: `aiohttp` + `BeautifulSoup`/`lxml`, `robots.txt` aware
* Frontend: vanilla HTML/CSS/JS + Chart.js

## Quick start

```bash
# clone / open the folder
cd D:\Projects\SEOwizard

# install dependencies
python -m pip install -r requirements.txt

# run the app
python run.py
```

Then open: **http://127.0.0.1:8000**

Enter a website (e.g. `https://example.com`) and click **Start Analysis**. SEOwizard will crawl the site and open the analytic dashboard.

## How ratings are calculated

| Rating | What it measures |
|--------|------------------|
| **SEO** | `<title>`, meta description, `<h1>`, heading hierarchy, image alt text, HTTPS, canonical tags, Open Graph, schema.org, word count, internal/external links, indexability |
| **Design** | Mobile viewport meta, inline-style hygiene, `!important` usage, scalable font units, contrast hints |
| **Overall** | Weighted blend: 60% SEO + 40% Design |

Each finding is labeled **critical / major / minor / info** and includes a plain-English fix.

## Project structure

```
SEOwizard/
├── app/
│   ├── main.py       # FastAPI app + background crawl jobs
│   ├── crawler.py    # polite, robots.txt-respecting site crawler
│   ├── analyzer.py   # per-page SEO / design / performance / friction analysis + scoring
│   ├── report.py     # site-level aggregation, ratings, explanations
│   └── models.py     # Pydantic data models
├── static/
│   ├── index.html    # single-page dashboard
│   ├── css/style.css
│   └── js/app.js     # polling, charts, rendering
├── run.py            # uvicorn entry point
├── requirements.txt
├── README.md
└── .gitignore
```

## Notes

* Crawling is limited (default 60 pages, depth 3) and polite so it won't overwhelm a target server.
* Results are held in memory and reset when the server restarts.
* Only same-domain, HTML pages are crawled; assets (PDF, images, CSS, JS, etc.) are skipped.
