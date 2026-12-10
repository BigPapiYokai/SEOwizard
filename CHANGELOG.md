# Changelog

## 2.0.0 — 2026-12-10

Major expansion and polish release.

### New scores
- **Performance rating** — load-time tiers, render-blocking scripts, HTML payload, lazy images
- **Conversion readiness** — visible price, cart/buy CTA, trust signals, contact info, shipping/returns mentions, long-form detection
- **Accessibility rating** — unlabeled form fields, nameless icon buttons/links
- Overall weighting now: SEO 35% · Design 20% · Performance 15% · Conversion 20% · Accessibility 10%

### Crawler
- Response headers, final URL after redirects, content-type and page size captured
- `sitemap.xml` / sitemap-index seeding (plus sitemap hints from robots.txt)
- Live progress callback and cancellable scans
- Optional subdomain inclusion, robots.txt toggle

### Analyzer
- Security checks: security headers, mixed-content detection
- Duplicate title / meta-description detection across the site
- Schema.org, Open Graph, Twitter Card, canonical, favicon, language checks
- Heading-hierarchy, generic anchor text, thin-content checks

### Dashboard & visualizations
- Score radar, donut gauges for every rating, KPI tiles, global stats strip
- Charts: issues by category/severity, slowest pages, words-vs-SEO and load-vs-SEO
  scatters, score & load-time distributions, HTTP status mix, stacked
  issues-per-page, most-common issues, top external domains
- Best / worst / slowest page panels, e-commerce signals panel, duplicate finder
- Prioritized recommendations (impact × pages affected)
- Filterable/groupable/searchable issues; sortable/filterable/expandable pages table
- Scan presets (Quick / Standard / Deep), live progress bar + cancel, dark mode,
  toast notifications, `Ctrl+K` shortcut, print stylesheet
- Persistent scan history with **compare** (score deltas between scans)
- Export reports as JSON, CSV, Markdown or standalone HTML

### Builds
- `build.py` produces both release artifacts:
  - `SEOwizard-Desktop-v2.0.0.exe` — single-file windowed EXE (branch: `desktop`)
  - `SEOwizard-Portable-v2.0.0.zip` — folder build for USB/portable use (branch: `portable`)
- Chart.js vendored locally so builds work fully offline
- New wizard-hat icon, health/version endpoints, free-port launcher

## 1.0.0

- Initial release: site crawler, SEO + Design ratings, issue dashboard,
  purchase-friction detection, PyInstaller desktop EXE.
