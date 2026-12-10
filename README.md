# SEOwizard — Entire Site Analytic Dashboard

**v2.0.0** · Crawl a website page by page and get a full SEO, design, performance,
accessibility and purchase-friction analysis — with ratings, explanations,
prioritized recommendations, and a rich visualization dashboard.

## Get the builds

| Build | Where | What it is |
|---|---|---|
| 🖥️ Desktop EXE | branch [`desktop`](https://github.com/BigPapiYokai/SEOwizard/tree/desktop) → `releases/SEOwizard-Desktop-v2.0.0.exe` | Single-file windowed EXE. Double-click and go. |
| 🎒 Portable ZIP | branch [`portable`](https://github.com/BigPapiYokai/SEOwizard/tree/portable) → `releases/SEOwizard-Portable-v2.0.0.zip` | Folder build — unzip anywhere (USB stick friendly), run the EXE inside. Scan history is saved next to the EXE. |
| 🐙 Source | branch [`main`](https://github.com/BigPapiYokai/SEOwizard) | This code. Run from source with Python. |

Both builds also ship as assets on the
[v2.0.0 GitHub Release](https://github.com/BigPapiYokai/SEOwizard/releases/tag/v2.0.0).

## Features

- **Search bar** — enter any website URL (`Ctrl+K` focuses it)
- **Smart crawler** — page-by-page walk with `robots.txt` respect, sitemap.xml
  seeding, redirect/size/header capture, optional subdomains, live progress + cancel
- **Scan presets** — ⚡ Quick (10 pages), 🎯 Standard (60), 🕷 Deep (250)
- **Five ratings** — SEO, Design, Performance, Conversion readiness, Accessibility
  (+ weighted Overall, 0–100 with letter grades)
- **Explanations** — plain-English "why this score" for every rating
- **Visualizations** — score radar, donut gauges, KPI tiles, slowest-pages bars,
  words-vs-SEO and load-vs-SEO scatters, score/load distributions, HTTP status mix,
  stacked issues-per-page, top issues, top external domains
- **Deep checks** — titles/meta lengths, heading hierarchy, alt-text coverage,
  schema.org, Open Graph/Twitter cards, canonical, HTTPS, mixed content,
  security headers, duplicate titles/meta, thin content, generic anchors
- **Best / worst / slowest pages**, duplicate finder, e-commerce signals panel
- **Prioritized recommendations** — sorted by impact × pages affected
- **Purchase-friction detection** — hidden prices, missing buy CTAs, few trust
  signals, no contact info, long forms, slow pages, missing shipping/returns info
- **Issues explorer** — filter by category/severity, search, group by issue type
- **Page-by-page table** — sortable, filterable, click a row for full page details
- **Scan history** — saved on disk; reload old scans or **compare** two scans
  (score deltas show whether your fixes worked)
- **Export** — JSON, CSV, Markdown, standalone HTML, or print
- **Dark mode**, toast notifications, fully offline (Chart.js vendored locally)

## Quick start (from source)

```bash
python -m pip install -r requirements.txt
python run.py            # http://127.0.0.1:8000
```

Enter a website (e.g. `https://example.com`), pick a preset, click
**Start Analysis**, and watch the crawl progress live.

Or just run a build: `SEOwizard-Desktop-v2.0.0.exe` (or the EXE inside the
portable ZIP) — it opens the dashboard in your browser automatically. Builds
find a free port automatically if 8000 is busy.

## How ratings are calculated

| Rating | Weight | What it measures |
|---|---|---|
| SEO | 35% | title, meta description, `<h1>` + hierarchy, alt text, HTTPS, canonical, social tags, schema.org, content depth, indexability |
| Design | 20% | mobile viewport, semantic landmarks, inline-style/!important hygiene, scalable fonts, contrast hints |
| Performance | 15% | load-time tiers, render-blocking scripts, HTML size, lazy-loaded images |
| Conversion readiness | 20% | visible prices, cart/buy CTAs, trust signals, contact info, shipping/returns, form length, speed |
| Accessibility | 10% | form labels, accessible names on icon buttons/links |
| **Overall** | — | weighted blend of the five |

Every finding is labeled **critical / major / minor / info** with a concrete fix.

## Project structure

```
SEOwizard/
├── app/
│   ├── main.py       # FastAPI app: analyze jobs, progress, cancel, history, compare, export
│   ├── crawler.py    # robots.txt + sitemap aware crawler (headers, sizes, redirects)
│   ├── analyzer.py   # per-page SEO/design/performance/accessibility/security/friction checks
│   ├── report.py     # aggregation: scores, metrics, chart data, duplicates, recommendations
│   ├── models.py     # Pydantic models (v2 rich report)
│   ├── storage.py    # persistent scan history (data/ folder)
│   ├── export.py     # CSV / Markdown / HTML report exporters
│   └── version.py    # single source of truth for the version number
├── static/           # dashboard (index.html, css/style.css, js/app.js, vendor/chart.min.js)
├── launch.py         # desktop/portable EXE entry point (free port + browser open)
├── run.py            # dev entry point (python run.py)
├── build.py          # builds Desktop EXE + Portable ZIP into releases/
├── seo_wizard.ico    # app icon
└── requirements.txt
```

## Building the EXEs yourself

```bash
python build.py            # both builds -> releases/
python build.py desktop    # just SEOwizard-Desktop-v<version>.exe
python build.py portable   # just SEOwizard-Portable-v<version>.zip
```

Desktop = PyInstaller `--onefile --windowed`; Portable = `--onedir` folder zipped.

## Notes

- Crawling is polite and capped (Quick 10 / Standard 60 / Deep 250 pages).
- Scan history is stored in `data/reports/` next to the app (or next to the EXE
  for desktop/portable builds) — delete a scan anytime from the History panel.
- Only same-domain HTML pages are crawled by default; assets are skipped.
- See [CHANGELOG.md](CHANGELOG.md) for what changed in each version.
