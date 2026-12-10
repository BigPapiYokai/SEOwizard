/* SEOwizard v2 dashboard frontend */
const BASE = "";
let charts = {};
let currentReport = null;
let currentJobId = null;
let pollTimer = null;
let pageSort = { key: "issues", dir: -1 };
let issueFilter = { cat: "all", severity: "all", q: "", group: false };

const $ = (id) => document.getElementById(id);
const escapeHtml = (t) => { if (t == null) return ""; const d = document.createElement("div"); d.textContent = String(t); return d.innerHTML; };
const fmt = (n) => Number(n || 0).toLocaleString();
const pct = (n) => `${n || 0}/100`;

function toast(msg, ms = 3500) {
  const t = $("toast"); t.textContent = msg; t.classList.remove("hidden");
  setTimeout(() => t.classList.add("hidden"), ms);
}
function scoreColor(s) { return s >= 80 ? "#10b981" : s >= 60 ? "#f59e0b" : "#ef4444"; }
function grade(s) { return s >= 90 ? "A" : s >= 80 ? "B" : s >= 70 ? "C" : s >= 60 ? "D" : "F"; }
function scoreWord(s) { return s >= 85 ? "Excellent" : s >= 70 ? "Good" : s >= 50 ? "Fair" : "Poor"; }
function chipClass(s) { return s >= 70 ? "good" : s >= 50 ? "mid" : "bad"; }

/* ---------------- theme ---------------- */
function applyTheme(dark) {
  document.body.classList.toggle("dark", dark);
  $("themeToggle").textContent = dark ? "☀️ Light" : "🌙 Dark";
  localStorage.setItem("seowizard_theme", dark ? "dark" : "light");
  if (Chart.defaults) Chart.defaults.color = dark ? "#cbd5e1" : "#475569";
}
$("themeToggle").addEventListener("click", () => applyTheme(!document.body.classList.contains("dark")));

/* ---------------- charts ---------------- */
function destroyChart(id) { if (charts[id]) { charts[id].destroy(); delete charts[id]; } }
function makeChart(id, cfg) {
  const el = document.getElementById(id); if (!el || typeof Chart === "undefined") return;
  cfg.options = Object.assign({ responsive: true, maintainAspectRatio: false }, cfg.options || {});
  destroyChart(id); charts[id] = new Chart(el.getContext("2d"), cfg);
}
function donut(id, score, color) {
  makeChart(id, { type: "doughnut",
    data: { labels: ["Score", "Remaining"], datasets: [{ data: [score, Math.max(0, 100 - score)], backgroundColor: [color, "#e5e7eb"], borderWidth: 0 }] },
    options: { responsive: true, maintainAspectRatio: true, animation: { duration: 600 }, cutout: "80%", plugins: { legend: { display: false }, tooltip: { enabled: false } } } });
}
function bar(id, labels, data, colors, horizontal = false) {
  makeChart(id, { type: "bar",
    data: { labels, datasets: [{ data, backgroundColor: colors, borderRadius: 6, maxBarThickness: 34 }] },
    options: { responsive: true, indexAxis: horizontal ? "y" : "x", plugins: { legend: { display: false } },
      scales: horizontal ? { x: { beginAtZero: true } } : { y: { beginAtZero: true } } } });
}

function renderScoreCards(r) {
  const defs = [
    ["seo", "SEO Rating", r.overall_seo_score, "#2563eb"],
    ["design", "Design Rating", r.overall_design_score, "#0ea5e9"],
    ["performance", "Performance Rating", r.overall_performance_score, "#f59e0b"],
    ["friction", "Conversion Readiness", r.overall_friction_score, "#ec4899"],
    ["accessibility", "Accessibility Rating", r.overall_accessibility_score, "#8b5cf6"],
  ];
  $("miniScores").innerHTML = defs.map(([k, label, v]) => `
    <div class="mini-score" style="border-top-color:${scoreColor(v)}">
      <div class="score-label">${label}</div><div class="score-value" style="color:${scoreColor(v)}">${v}</div>
      <div class="score-grade">${grade(v)} · ${scoreWord(v)}</div><div class="donut-box-sm"><canvas id="miniChart-${k}"></canvas></div>
    </div>`).join("");
  defs.forEach(([k, , v]) => donut(`miniChart-${k}`, v, scoreColor(v)));
  $("scoreOverall").textContent = r.overall_score;
  $("scoreOverall").style.color = scoreColor(r.overall_score);
  $("gradeOverall").textContent = `${grade(r.overall_score)} · ${scoreWord(r.overall_score)}`;
  $("noteOverall").textContent = r.overall_score >= 70 ? "Fix major issues below to climb a grade." : "Critical fixes first — they unlock traffic and sales.";
  donut("chartOverall", r.overall_score, scoreColor(r.overall_score));
}

function renderKpis(r) {
  const m = r.metrics || {};
  const tiles = [
    ["Pages crawled", fmt(r.total_pages), `${fmt(m.total_words)} words`],
    ["Avg load", `${fmt(m.avg_load_ms)} ms`, `median ${fmt(m.median_load_ms)} ms`],
    ["Slow pages >3s", fmt(m.slow_pages_over_3s), `p90 ${fmt(m.p90_load_ms)} ms`],
    ["Critical issues", fmt(m.critical_issues), `${fmt(m.major_issues)} major`],
    ["HTTPS", `${m.https_pct || 0}%`, "of crawled pages"],
    ["Alt coverage", `${m.alt_coverage_pct || 0}%`, `${fmt(m.missing_alt)} images missing alt`],
    ["Internal links", fmt(m.total_internal_links), `${fmt(m.total_external_links)} external`],
    ["With schema", `${m.pages_with_schema || 0}/${r.total_pages}`, "structured data"],
    ["Reading time", `${fmt(m.estimated_reading_minutes_total)} min`, "all pages combined"],
    ["Est. scan time", `${m.scan_seconds || "—"}s`, `${fmt(m.sitemap_urls_found || 0)} sitemap URLs`],
  ];
  $("kpiGrid").innerHTML = tiles.map(([k, v, s]) => `<div class="kpi"><div class="k">${k}</div><div class="v">${v}</div><div class="s">${escapeHtml(String(s))}</div></div>`).join("");
}

function urlShort(u) { try { return new URL(u).pathname || u; } catch { return u; } }

function renderCharts(r) {
  const c = r.charts || {};
  const cat = r.issues_by_category || {};
  const sev = r.issues_by_severity || {};

  makeChart("chartRadar", { type: "radar",
    data: { labels: ["SEO", "Design", "Performance", "Conversion", "Accessibility"],
      datasets: [{ label: "This site", data: [r.overall_seo_score, r.overall_design_score, r.overall_performance_score, r.overall_friction_score, r.overall_accessibility_score],
        backgroundColor: "rgba(37,99,235,.22)", borderColor: "#2563eb", pointBackgroundColor: "#2563eb" }] },
    options: { responsive: true, maintainAspectRatio: true, scales: { r: { min: 0, max: 100, ticks: { stepSize: 25 } } }, plugins: { legend: { display: false } } } });

  bar("chartCategories", ["SEO", "Design", "Friction", "Performance", "Accessibility", "Security"],
      [cat.seo || 0, cat.design || 0, cat.friction || 0, cat.performance || 0, cat.accessibility || 0, cat.security || 0],
      ["#2563eb", "#0ea5e9", "#ef4444", "#f59e0b", "#8b5cf6", "#ec4899"]);
  makeChart("chartSeverity", { type: "doughnut",
    data: { labels: ["Critical", "Major", "Minor", "Info"],
      datasets: [{ data: [sev.critical || 0, sev.major || 0, sev.minor || 0, sev.info || 0], backgroundColor: ["#ef4444", "#f59e0b", "#9ca3af", "#0ea5e9"] }] },
    options: { responsive: true, maintainAspectRatio: true, plugins: { legend: { position: "bottom" } } } });

  const slow = c.slowest || [];
  bar("chartSlowest", slow.map(s => urlShort(s.url)), slow.map(s => s.load_time_ms),
      slow.map(s => s.load_time_ms > 3000 ? "#ef4444" : s.load_time_ms > 1500 ? "#f59e0b" : "#10b981"), true);

  const scatterOpts = (xTitle) => ({ responsive: true, plugins: { legend: { display: false },
      tooltip: { callbacks: { label: (ctx) => `${ctx.raw.url || ""} — (${ctx.raw.x}, ${ctx.raw.y})` } } },
    scales: { x: { title: { display: true, text: xTitle } }, y: { title: { display: true, text: "SEO score" }, min: 0, max: 100 } } });
  makeChart("chartScatterWords", { type: "scatter",
    data: { datasets: [{ data: c.words_vs_seo || [], backgroundColor: "rgba(37,99,235,.65)", pointRadius: 5 }] },
    options: scatterOpts("Words on page") });
  makeChart("chartScatterLoad", { type: "scatter",
    data: { datasets: [{ data: c.load_vs_seo || [], backgroundColor: "rgba(245,158,11,.7)", pointRadius: 5 }] },
    options: scatterOpts("Load time (ms)") });

  const sd = c.score_distribution || {};
  bar("chartScoreDist", sd.labels || [], sd.data || [], ["#ef4444", "#f97316", "#f59e0b", "#0ea5e9", "#10b981"]);
  const ld = c.load_distribution || {};
  bar("chartLoadDist", ld.labels || [], ld.data || [], ["#10b981", "#0ea5e9", "#f59e0b", "#ef4444"]);

  const st = (r.metrics || {}).status_distribution || {};
  makeChart("chartStatus", { type: "doughnut",
    data: { labels: Object.keys(st), datasets: [{ data: Object.values(st), backgroundColor: ["#10b981", "#f59e0b", "#ef4444", "#8b5cf6", "#0ea5e9", "#ec4899"] }] },
    options: { responsive: true, maintainAspectRatio: true, plugins: { legend: { position: "bottom" } } } });

  const ipp = c.issues_per_page || [];
  makeChart("chartIssuesPerPage", { type: "bar",
    data: { labels: ipp.map(p => urlShort(p.url)),
      datasets: [
        { label: "Critical", data: ipp.map(p => p.critical), backgroundColor: "#ef4444" },
        { label: "Major", data: ipp.map(p => p.major), backgroundColor: "#f59e0b" },
        { label: "Other", data: ipp.map(p => Math.max(0, p.issues - p.critical - p.major)), backgroundColor: "#93c5fd" }] },
    options: { responsive: true, plugins: { legend: { position: "bottom" } }, scales: { x: { stacked: true }, y: { stacked: true, beginAtZero: true } } } });

  const ti = c.top_issues || [];
  bar("chartTopIssues", ti.map(t => t.title), ti.map(t => t.count), "#8b5cf6", true);

  const doms = r.top_external_domains || [];
  bar("chartDomains", doms.map(d => d.domain), doms.map(d => d.count), "#0ea5e9", true);
}

/* ---------------- report rendering ---------------- */
function renderReport(r) {
  currentReport = r;
  $("reportSite").textContent = r.site_url;
  $("reportMeta").textContent = `${r.version ? "v" + r.version + " · " : ""}Crawled ${r.crawled_at || ""} · Job ${r.job_id || "demo"} · ${r.total_pages} page(s)`;
  $("pageCount").textContent = r.total_pages;
  $("issueCount").textContent = (r.pages || []).reduce((s, p) => s + p.issues.length, 0);

  renderScoreCards(r);
  renderKpis(r);

  const exp = r.rating_explanation || {};
  const expDefs = [["Overall", exp.overall], ["SEO", exp.seo], ["Design", exp.design],
    ["Performance", exp.performance], ["Conversion / friction", exp.friction], ["Accessibility", exp.accessibility]];
  $("explainGrid").innerHTML = expDefs.filter(([, v]) => v).map(([k, v]) =>
    `<div class="explain-box"><span class="explain-title">${k}</span><div class="explain-text">${escapeHtml(v)}</div></div>`).join("");

  $("summaryList").innerHTML = (r.summary || []).map(s => `<li>${escapeHtml(s)}</li>`).join("");

  renderCharts(r);

  const scoreOf = (u) => { const p = (r.pages || []).find(x => x.url === u); return p ? Math.round(p.seo_score * .35 + p.design_score * .2 + p.performance_score * .15 + p.friction_score * .2 + p.accessibility_score * .1) : ""; };
  const listItem = (u, extra) => `<li><span class="mono">${escapeHtml(u)}</span> ${extra || ""}</li>`;
  $("bestList").innerHTML = (r.best_pages || []).map(u => listItem(u, `<span class="chip good">${scoreOf(u)}</span>`)).join("") || '<li class="empty">—</li>';
  $("worstList").innerHTML = (r.worst_pages || []).map(u => listItem(u, `<span class="chip bad">${scoreOf(u)}</span>`)).join("") || '<li class="empty">—</li>';
  $("slowList").innerHTML = (r.slowest_pages || []).map(u => { const p = r.pages.find(x => x.url === u); return listItem(u, `<span class="chip mid">${p ? fmt(p.load_time_ms) : ""} ms</span>`); }).join("") || '<li class="empty">—</li>';

  const dup = r.duplicates || {};
  const dupHtml = (arr, label) => (arr || []).length
    ? arr.map(d => `<div class="dup-item"><span class="count badge">${d.count}×</span> <strong>${label}:</strong> ${escapeHtml(String(d.value).slice(0, 120))}<div class="muted mono">${(d.urls || []).map(escapeHtml).join("<br>")}</div></div>`).join("")
    : `<p class="empty">No duplicated ${label.toLowerCase()}s found 🎉</p>`;
  $("dupList").innerHTML = dupHtml(dup.titles, "Title") + dupHtml(dup.meta_descriptions, "Meta description");

  const doms = r.top_external_domains || [];
  $("domainList").innerHTML = doms.length
    ? doms.map(d => `<div class="domain-row"><span>${escapeHtml(d.domain)}</span><b>${d.count}</b></div>`).join("")
    : '<p class="empty">No external links found.</p>';

  const e = r.ecommerce || {};
  $("ecomPanel").innerHTML = `<div class="ecom-grid">
    <div class="cell"><div class="v">${e.ecommerce_pages ?? 0}</div><div class="k">Commerce pages</div></div>
    <div class="cell"><div class="v">${e.pages_with_price ?? 0}</div><div class="k">With visible price</div></div>
    <div class="cell"><div class="v">${e.pages_with_cart_action ?? 0}</div><div class="k">With cart / buy CTA</div></div>
    <div class="cell"><div class="v">${e.avg_trust_signals ?? 0}</div><div class="k">Avg trust signals</div></div>
  </div>`;

  const recs = r.recommendations || [];
  $("recommendationsList").innerHTML = recs.length ? recs.map(rec => `
    <div class="rec p${Math.min(4, rec.priority || 3)}">
      <span class="badge badge-impact-${rec.impact || "medium"}">${escapeHtml(rec.impact || "")}</span>
      <div class="rec-body"><div class="rec-text">${escapeHtml(rec.text)}</div>
      <div class="rec-meta">${escapeHtml(rec.category || "")} · ${rec.pages_affected || 0} page(s) affected · effort: ${escapeHtml(rec.effort || "low")}${rec.example_url ? " · e.g. <span class='mono'>" + escapeHtml(rec.example_url) + "</span>" : ""}</div></div>
    </div>`).join("") : '<p class="empty">No priority recommendations — nice work!</p>';

  renderIssues();
  $("suggestionsList").innerHTML = (r.top_suggestions || []).length
    ? r.top_suggestions.map(s => `<li>${escapeHtml(s)}</li>`).join("") : '<li class="empty">No specific suggestions.</li>';
  $("frictionList").innerHTML = (r.top_friction_points || []).length
    ? r.top_friction_points.map(f => `<li>${escapeHtml(f)}</li>`).join("") : '<li class="empty">No major purchase-friction points detected.</li>';

  renderPages();
  $("results").classList.remove("hidden");
  $("results").scrollIntoView({ behavior: "smooth" });
}

/* ---------------- issues ---------------- */
function allIssues() {
  const out = [];
  (currentReport?.pages || []).forEach(p => p.issues.forEach(i => out.push({ ...i, page: p.url })));
  return out;
}
function renderIssues() {
  const list = $("issuesList"); if (!list) return;
  let issues = allIssues();
  if (issueFilter.cat !== "all") issues = issues.filter(i => i.category === issueFilter.cat);
  if (issueFilter.severity !== "all") issues = issues.filter(i => i.severity === issueFilter.severity);
  if (issueFilter.q) { const q = issueFilter.q.toLowerCase(); issues = issues.filter(i => (i.title + " " + i.description + " " + i.fix).toLowerCase().includes(q)); }
  list.innerHTML = "";
  if (!issues.length) { list.innerHTML = '<div class="empty">No issues match these filters.</div>'; return; }

  const renderOne = (i, pill) => {
    const d = document.createElement("div"); d.className = `issue severity-${i.severity}`;
    d.innerHTML = `<span class="issue-badge">${i.severity}</span>
      <div class="issue-body"><div class="issue-title">${escapeHtml(i.title)} ${pill || ""}</div>
      <div class="issue-desc">${escapeHtml(i.description)}</div>
      ${i.location ? `<div class="issue-loc">${escapeHtml(i.location)}</div>` : ""}
      <div class="issue-fix">Fix: ${escapeHtml(i.fix || "N/A")}</div></div>`;
    list.appendChild(d);
  };
  if (issueFilter.group) {
    const groups = new Map();
    issues.forEach(i => { const k = i.title + "::" + i.category; if (!groups.has(k)) groups.set(k, { ...i, count: 0, pages: [] }); const g = groups.get(k); g.count++; g.pages.push(i.page); });
    [...groups.values()].sort((a, b) => b.count - a.count).forEach(g =>
      renderOne({ ...g, description: `${g.description} — affecting ${g.count} page(s): ${g.pages.slice(0, 3).join(", ")}${g.pages.length > 3 ? " …" : ""}` },
        `<span class="issue-count-pill">${g.category} ×${g.count}</span>`));
  } else {
    issues.forEach(i => renderOne(i));
  }
}
document.querySelectorAll("#issueTabs .tab").forEach(btn => btn.addEventListener("click", () => {
  document.querySelectorAll("#issueTabs .tab").forEach(b => b.classList.remove("active"));
  btn.classList.add("active"); issueFilter.cat = btn.dataset.cat; renderIssues();
}));
$("severityFilter")?.addEventListener("change", e => { issueFilter.severity = e.target.value; renderIssues(); });
$("issueSearch")?.addEventListener("input", e => { issueFilter.q = e.target.value; renderIssues(); });
$("groupIssues")?.addEventListener("change", e => { issueFilter.group = e.target.checked; renderIssues(); });

/* ---------------- pages table ---------------- */
function pageOverall(p) { return Math.round(p.seo_score * .35 + p.design_score * .2 + (p.performance_score ?? 100) * .15 + (p.friction_score ?? 100) * .2 + (p.accessibility_score ?? 100) * .1); }
function filteredPages() {
  let pages = [...(currentReport?.pages || [])];
  const q = ($("pageSearch")?.value || "").toLowerCase();
  const f = $("pageFilter")?.value || "all";
  if (q) pages = pages.filter(p => p.url.toLowerCase().includes(q));
  if (f === "failing") pages = pages.filter(p => pageOverall(p) < 60);
  if (f === "slow") pages = pages.filter(p => p.load_time_ms > 3000);
  if (f === "errors") pages = pages.filter(p => p.status_code >= 400 || p.status_code === 0);
  if (f === "ecommerce") pages = pages.filter(p => p.meta?.is_ecommerce);
  const key = pageSort.key, dir = pageSort.dir;
  const val = (p) => key === "issues" ? p.issues.length : (p[key] ?? (key === "overall" ? pageOverall(p) : 0));
  pages.sort((a, b) => {
    const va = val(a), vb = val(b);
    return (typeof va === "string" ? String(va).localeCompare(String(vb)) : va - vb) * dir;
  });
  return pages;
}
function badge(v, cls) { return `<span class="badge ${cls}">${v}</span>`; }
function renderPages() {
  const tbody = $("pagesTbody"); tbody.innerHTML = "";
  filteredPages().forEach(p => {
    const tr = document.createElement("tr"); tr.className = "page-row"; tr.dataset.url = p.url;
    const crit = p.issues.filter(i => i.severity === "critical").length;
    const maj = p.issues.filter(i => i.severity === "major").length;
    tr.innerHTML = `
      <td class="url-cell">${escapeHtml(p.url)}</td>
      <td>${badge(p.status_code || 0, "badge-http")}</td>
      <td>${fmt(p.load_time_ms)} ms</td>
      <td>${badge(p.seo_score, "badge-seo")}</td><td>${badge(p.design_score, "badge-design")}</td>
      <td>${badge(p.performance_score ?? "—", "badge-perf")}</td><td>${badge(p.friction_score ?? "—", "badge-conv")}</td>
      <td>${badge(p.accessibility_score ?? "—", "badge-a11y")}</td>
      <td>${fmt(p.word_count)}</td>
      <td>${p.issues.length} ${crit ? `<span class="chip bad">${crit} crit</span>` : ""} ${maj ? `<span class="chip mid">${maj} maj</span>` : ""}</td>`;
    tbody.appendChild(tr);
    tr.addEventListener("click", () => togglePageDetail(tr, p));
  });
  if (!tbody.children.length) tbody.innerHTML = '<tr><td colspan="10" class="empty">No pages match.</td></tr>';
}
function togglePageDetail(tr, p) {
  const next = tr.nextElementSibling;
  if (next && next.classList.contains("expanded-row")) { next.remove(); return; }
  document.querySelectorAll(".expanded-row").forEach(r => r.remove());
  const m = p.meta || {};
  const row = document.createElement("tr"); row.className = "expanded-row";
  const kv = (k, v) => `<div class="box"><b>${k}</b>${escapeHtml(v ?? "—")}</div>`;
  row.innerHTML = `<td colspan="10"><div class="detail-grid">
    ${kv("Title", p.title)} ${kv("Meta description", p.meta_description)}
    ${kv("H1s", (m.h1_texts || []).join(" | ") || p.h1_count)}
    ${kv("Headings", JSON.stringify(m.headings || {}))}
    ${kv("Images", `${p.images_without_alt} missing alt of ${m.total_images || 0} (${m.alt_coverage_pct ?? 0}% coverage)`)}
    ${kv("Links", `${p.internal_links} internal · ${p.external_links} external`)}
    ${kv("External domains", ((m.external_domains || []).map(d => d.domain).join(", ") || "—"))}
    ${kv("Resources", `${m.scripts || 0} scripts · ${m.stylesheets || 0} CSS · ${m.render_blocking_scripts || 0} render-blocking · HTML ${m.html_size_kb || 0} KB`)}
    ${kv("E-commerce", m.is_ecommerce ? `Yes · price ${m.price_found ? "visible" : "MISSING"} · cart CTA ${m.has_cart_action ? "yes" : "no"}` : "No")}
    ${kv("Trust signals", (m.trust_signals || []).join(", ") || "none")}
    ${kv("Server / type", `${m.server || "—"} · ${m.content_type || "—"}${m.redirected ? " · redirected to " + m.final_url : ""}`)}
    <div class="box"><b>Top issues</b>${p.issues.slice(0, 6).map(i => `• [${i.severity}] ${escapeHtml(i.title)}`).join("<br>") || "None"}</div>
  </div></td>`;
  tr.after(row);
}
document.querySelectorAll("#pagesTable th[data-sort]").forEach(th => th.addEventListener("click", () => {
  const k = th.dataset.sort;
  if (pageSort.key === k) pageSort.dir *= -1; else pageSort = { key: k, dir: 1 };
  renderPages();
}));
$("pageSearch")?.addEventListener("input", renderPages);
$("pageFilter")?.addEventListener("change", renderPages);

/* ---------------- analyze flow ---------------- */
function setStatus(html, cls) {
  const b = $("statusBox"); b.innerHTML = html; b.className = "status " + (cls || ""); b.classList.remove("hidden");
}
function setRunning(running) {
  $("analyzeBtn").disabled = running;
  $("analyzeBtn").textContent = running ? "Crawling…" : "Start Analysis";
  $("cancelBtn").classList.toggle("hidden", !running);
  $("progressWrap").classList.toggle("hidden", !running);
  if (!running) $("progressFill").style.width = "0%";
}
async function startAnalysis() {
  const url = $("urlInput").value.trim();
  if (!url) { $("urlInput").focus(); toast("Enter a website URL first."); return; }
  setRunning(true); $("results").classList.add("hidden"); $("statusBox").classList.add("hidden");
  try {
    const resp = await fetch(`${BASE}/analyze`, { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ url, max_pages: parseInt($("maxPages").value, 10) || 60,
        max_depth: parseInt($("maxDepth").value, 10) || 3,
        respect_robots: $("optRobots").checked, include_sitemap: $("optSitemap").checked,
        include_subdomains: $("optSubdomains").checked }) });
    if (!resp.ok) throw new Error("Failed to start analysis (" + resp.status + ")");
    const data = await resp.json(); currentJobId = data.job_id;
    await pollJob(currentJobId);
  } catch (err) {
    setStatus("Error: " + escapeHtml(err.message), "error"); setRunning(false);
  }
}
$("analyzeBtn").addEventListener("click", startAnalysis);
$("urlInput").addEventListener("keydown", e => { if (e.key === "Enter") { e.preventDefault(); startAnalysis(); } });
$("cancelBtn").addEventListener("click", async () => {
  if (!currentJobId) return;
  try { await fetch(`${BASE}/analyze/${currentJobId}`, { method: "DELETE" }); } catch {}
  clearInterval(pollTimer); setRunning(false);
  setStatus("Analysis cancelled.", "error"); toast("Crawl cancelled.");
});
async function pollJob(jobId) {
  clearInterval(pollTimer);
  pollTimer = setInterval(async () => {
    try {
      const resp = await fetch(`${BASE}/analyze/${jobId}`); const job = await resp.json();
      $("progressFill").style.width = (job.progress || 0) + "%";
      $("progressText").textContent = `${job.progress || 0}%`;
      $("progressPages").textContent = `${job.pages_crawled || 0} crawled${job.pages_queued ? " · " + job.pages_queued + " queued" : ""}`;
      $("progressUrl").textContent = job.current_url || "";
      $("progressElapsed").textContent = `${job.elapsed_s || 0}s elapsed`;
      setStatus(`<div class="spinner"></div><div>Analysis ${job.status} — ${job.pages_crawled || 0} page(s) so far…</div>`, "running");
      if (job.status === "done") {
        clearInterval(pollTimer); setRunning(false); $("statusBox").classList.add("hidden");
        const report = await (await fetch(`${BASE}/report/${jobId}`)).json();
        renderReport(report); refreshHistory(); refreshStats();
        toast("Analysis complete: overall " + report.overall_score + "/100");
      } else if (job.status === "error" || job.status === "cancelled") {
        clearInterval(pollTimer); setRunning(false);
        setStatus("Error: " + escapeHtml(job.error || "Analysis stopped."), "error");
      }
    } catch {}
  }, 1200);
}

/* presets */
const PRESETS = { quick: [10, 2], standard: [60, 3], deep: [250, 5] };
document.querySelectorAll(".preset").forEach(btn => btn.addEventListener("click", () => {
  document.querySelectorAll(".preset").forEach(b => b.classList.remove("active"));
  btn.classList.add("active");
  const [p, d] = PRESETS[btn.dataset.preset] || PRESETS.standard;
  $("maxPages").value = p; $("maxDepth").value = d;
  toast(`${btn.dataset.preset} preset: ${p} pages, depth ${d}`);
}));

/* ---------------- export ---------------- */
document.querySelectorAll("[data-export]").forEach(btn => btn.addEventListener("click", () => {
  const fmt = btn.dataset.export;
  if (!currentReport) return;
  if (currentJobId && currentReport.job_id === currentJobId) {
    const a = document.createElement("a");
    a.href = `${BASE}/report/${currentJobId}/export?format=${fmt}`;
    a.download = `seowizard-${currentJobId}.${fmt === "markdown" ? "md" : fmt}`; a.click();
    toast("Export started (" + fmt.toUpperCase() + ")");
    return;
  }
  const blob = new Blob([JSON.stringify(currentReport, null, 2)], { type: "application/json" });
  const a = document.createElement("a"); a.href = URL.createObjectURL(blob);
  a.download = "seowizard-report.json"; a.click(); URL.revokeObjectURL(a.href);
}));
$("printBtn")?.addEventListener("click", () => window.print());

/* ---------------- history & compare ---------------- */
let compareSelected = [];
async function refreshHistory() {
  const list = $("historyList"); if (!list) return;
  try {
    const items = await (await fetch(`${BASE}/history?limit=100`)).json();
    if (!items.length) { list.innerHTML = '<p class="empty">No saved scans yet — run an analysis.</p>'; $("compareBtn").disabled = true; return; }
    list.innerHTML = items.map(h => `
      <div class="hist-row">
        <input type="checkbox" class="hist-check" value="${h.job_id}" data-url="${escapeHtml(h.site_url || "")}" aria-label="Select for compare">
        <div class="grow"><div class="url">${escapeHtml(h.site_url || "")}</div>
        <div class="muted">${escapeHtml(h.crawled_at || "")} · ${h.total_pages} pages · job ${h.job_id}</div></div>
        <span class="chip ${chipClass(h.overall_score)}">Overall ${h.overall_score}</span>
        <span class="chip">SEO ${h.overall_seo_score}</span>
        <button class="btn btn-ghost hist-load" data-job="${h.job_id}" type="button">Load</button>
        <button class="btn btn-ghost hist-del" data-job="${h.job_id}" type="button">Delete</button>
      </div>`).join("");
    list.querySelectorAll(".hist-load").forEach(b => b.addEventListener("click", async () => {
      const report = await (await fetch(`${BASE}/report/${b.dataset.job}`)).json();
      currentJobId = b.dataset.job; renderReport(report); toast("Loaded saved scan.");
    }));
    list.querySelectorAll(".hist-del").forEach(b => b.addEventListener("click", async () => {
      await fetch(`${BASE}/history/${b.dataset.job}`, { method: "DELETE" }); refreshHistory(); toast("Deleted scan.");
    }));
    list.querySelectorAll(".hist-check").forEach(c => c.addEventListener("change", () => {
      compareSelected = [...list.querySelectorAll(".hist-check:checked")].map(x => ({ id: x.value, url: x.dataset.url }));
      $("compareBtn").disabled = compareSelected.length !== 2;
      $("compareHint").textContent = compareSelected.length === 2
        ? (compareSelected[0].url === compareSelected[1].url ? "Ready to compare ✓" : "⚠ Different sites selected — pick two scans of the same site.")
        : `Selected ${compareSelected.length}/2 — pick two scans to compare.`;
    }));
  } catch { list.innerHTML = '<p class="empty">History unavailable (running demo mode?).</p>'; }
}
$("compareBtn")?.addEventListener("click", async () => {
  if (compareSelected.length !== 2) return;
  const [a, b] = compareSelected;
  try {
    const res = await (await fetch(`${BASE}/compare?a=${a.id}&b=${b.id}`)).json();
    const labels = { overall_score: "Overall", overall_seo_score: "SEO", overall_design_score: "Design",
      overall_performance_score: "Performance", overall_friction_score: "Conversion", overall_accessibility_score: "Accessibility" };
    $("compareResult").classList.remove("hidden");
    $("compareResult").innerHTML = `<h3 style="margin-top:16px">📊 Comparison — ${escapeHtml(res.to.site_url || "")}</h3>
      <p class="muted">${escapeHtml(res.from.crawled_at || "")} → ${escapeHtml(res.to.crawled_at || "")} · pages ${res.pages_delta >= 0 ? "+" : ""}${res.pages_delta}</p>
      ${Object.entries(labels).map(([k, label]) => { const d = res.deltas[k]; const cls = d > 0 ? "delta-pos" : d < 0 ? "delta-neg" : "delta-zero";
        return `<div class="domain-row"><span>${label}</span><span class="${cls}">${d > 0 ? "+" : ""}${d} pts</span></div>`; }).join("")}`;
    $("compareResult").scrollIntoView({ behavior: "smooth" });
  } catch { toast("Could not compare these scans."); }
});
$("historyBtn")?.addEventListener("click", () => { $("historyPanel").classList.remove("hidden"); refreshHistory(); });
$("historyClose")?.addEventListener("click", () => $("historyPanel").classList.add("hidden"));

/* ---------------- demo report ---------------- */
$("demoBtn")?.addEventListener("click", () => {
  currentJobId = null; renderReport(demoReport()); toast("Demo report loaded");
});
function demoReport() {
  const mkIssue = (severity, category, title, description, fix) => ({ severity, category, title, description, location: "https://demo-shop.example/", fix });
  const pages = [
    { url: "https://demo-shop.example/", status_code: 200, load_time_ms: 1420, word_count: 620, seo_score: 78, design_score: 85, performance_score: 82, friction_score: 88, accessibility_score: 90,
      title: "Demo Shop — Quality Goods Delivered Fast", meta_description: "Shop quality goods with free returns, secure checkout and 2-day delivery. Rated 4.8 by 12,000 customers.",
      h1_count: 1, images_without_alt: 2, internal_links: 24, external_links: 3,
      issues: [mkIssue("minor", "seo", "2 image(s) missing alt text", "Product photos without alt text miss image search.", "Add descriptive alt text to product images.")],
      suggestions: ["Add alt text to the 2 product images."], friction_points: [],
      meta: { total_images: 14, alt_coverage_pct: 86, https: true, has_schema: true, schema_types: ["Organization", "WebSite"], has_og: true, has_twitter_card: true, has_canonical: true, has_favicon: true, lang: "en", viewport: true, is_ecommerce: true, price_found: true, has_cart_action: true, trust_signals: ["secure", "refund", "review", "warranty"], has_contact: true, social_links: 3, scripts: 9, stylesheets: 3, render_blocking_scripts: 0, html_size_kb: 64, headings: { h1: 1, h2: 5, h3: 8, h4: 0, h5: 0, h6: 0 }, h1_texts: ["Quality goods, delivered fast"], external_domains: [{ domain: "facebook.com", count: 1 }, { domain: "instagram.com", count: 1 }, { domain: "twitter.com", count: 1 }], reading_minutes: 3 } },
    { url: "https://demo-shop.example/products/widget", status_code: 200, load_time_ms: 3900, word_count: 180, seo_score: 44, design_score: 62, performance_score: 48, friction_score: 35, accessibility_score: 66,
      title: "Widget", meta_description: "", h1_count: 0, images_without_alt: 6, internal_links: 4, external_links: 1,
      issues: [
        mkIssue("critical", "friction", "No visible price", "Product page shows no price near the title.", "Show the price next to the add-to-cart button."),
        mkIssue("major", "seo", "Missing meta description", "No meta description snippet control.", "Add a 120-160 char meta description."),
        mkIssue("major", "performance", "Slow page (3.9s)", "Loads over 3 seconds.", "Compress images and use a CDN."),
        mkIssue("minor", "seo", "6 image(s) missing alt text", "Alt text missing.", "Add alt attributes."),
      ],
      suggestions: ["Show a visible price.", "Speed up the page."], friction_points: ["No visible price on a product page."],
      meta: { total_images: 7, alt_coverage_pct: 14, https: true, has_schema: false, schema_types: [], has_og: false, has_twitter_card: false, has_canonical: false, has_favicon: true, lang: "en", viewport: true, is_ecommerce: true, price_found: false, has_cart_action: true, trust_signals: ["secure"], has_contact: false, social_links: 0, scripts: 22, stylesheets: 5, render_blocking_scripts: 4, html_size_kb: 210, headings: { h1: 0, h2: 2, h3: 1, h4: 0, h5: 0, h6: 0 }, h1_texts: [], external_domains: [{ domain: "cdn.example.net", count: 1 }], reading_minutes: 1 } },
    { url: "https://demo-shop.example/about", status_code: 200, load_time_ms: 980, word_count: 540, seo_score: 72, design_score: 90, performance_score: 91, friction_score: 74, accessibility_score: 95,
      title: "About Demo Shop — Our Story", meta_description: "Learn how Demo Shop started, what we stand for, and meet the team behind 12,000 happy customers.", h1_count: 1, images_without_alt: 0, internal_links: 12, external_links: 2,
      issues: [mkIssue("info", "seo", "No structured data (schema.org)", "Missing JSON-LD.", "Add Organization schema.")],
      suggestions: ["Add Organization schema.org JSON-LD."], friction_points: [],
      meta: { total_images: 5, alt_coverage_pct: 100, https: true, has_schema: false, schema_types: [], has_og: true, has_twitter_card: false, has_canonical: true, has_favicon: true, lang: "en", viewport: true, is_ecommerce: false, price_found: false, has_cart_action: false, trust_signals: ["trusted", "review"], has_contact: true, social_links: 2, scripts: 6, stylesheets: 2, render_blocking_scripts: 0, html_size_kb: 41, headings: { h1: 1, h2: 3, h3: 2, h4: 0, h5: 0, h6: 0 }, h1_texts: ["Our story"], external_domains: [{ domain: "linkedin.com", count: 1 }], reading_minutes: 3 } },
  ];
  const avg = (k) => Math.round(pages.reduce((s, p) => s + p[k], 0) / pages.length);
  const issuesByCat = {}, issuesBySev = {};
  pages.forEach(p => p.issues.forEach(i => { issuesByCat[i.category] = (issuesByCat[i.category] || 0) + 1; issuesBySev[i.severity] = (issuesBySev[i.severity] || 0) + 1; }));
  return {
    job_id: "demo", site_url: "https://demo-shop.example/", crawled_at: new Date().toISOString(), total_pages: pages.length, pages, version: "2.0.0",
    overall_seo_score: avg("seo_score"), overall_design_score: avg("design_score"), overall_performance_score: avg("performance_score"),
    overall_friction_score: avg("friction_score"), overall_accessibility_score: avg("accessibility_score"),
    overall_score: Math.round(avg("seo_score") * .35 + avg("design_score") * .2 + avg("performance_score") * .15 + avg("friction_score") * .2 + avg("accessibility_score") * .1),
    summary: ["Demo report — 3 pages (2 good, 1 that needs work).", "Overall score: 71/100 (Grade C)."],
    top_suggestions: ["Show a visible price on product pages.", "Speed up slow product pages (compress images, CDN).", "Add alt text to images.", "Add a meta description to every page."],
    top_friction_points: ["No visible price on a product page — shoppers will bounce."],
    issues_by_category: issuesByCat, issues_by_severity: issuesBySev,
    rating_explanation: { overall: "Demo overall explanation.", seo: "Demo SEO explanation.", design: "Demo design explanation.", performance: "Demo performance explanation.", friction: "Demo friction explanation.", accessibility: "Demo accessibility explanation." },
    metrics: { total_words: 1340, avg_words_per_page: 447, avg_load_ms: 2100, median_load_ms: 1420, p90_load_ms: 3900, slow_pages_over_3s: 1, https_pct: 100, total_images: 26, missing_alt: 8, alt_coverage_pct: 69, total_internal_links: 40, total_external_links: 6, top_external_domains: [{ domain: "facebook.com", count: 1 }, { domain: "instagram.com", count: 1 }], pages_with_title: 3, pages_with_meta_desc: 2, pages_with_h1: 2, pages_with_schema: 1, pages_with_og: 2, pages_with_viewport: 3, total_scripts: 37, total_stylesheets: 10, status_distribution: { "200": 3 }, total_issues: 5, critical_issues: 1, major_issues: 2, estimated_reading_minutes_total: 7, sitemap_urls_found: 3, scan_seconds: 2.4 },
    charts: { score_distribution: { labels: ["0-19", "20-39", "40-59", "60-79", "80-100"], data: [0, 0, 1, 1, 1] },
      load_distribution: { labels: ["<1s", "1-2s", "2-3s", ">3s"], data: [1, 1, 0, 1] },
      issues_by_category: issuesByCat, issues_by_severity: issuesBySev,
      top_issues: [{ title: "Missing meta description", count: 1 }, { title: "No visible price", count: 1 }],
      slowest: pages.map(p => ({ url: p.url, load_time_ms: p.load_time_ms })).sort((a, b) => b.load_time_ms - a.load_time_ms),
      issues_per_page: pages.map(p => ({ url: p.url, issues: p.issues.length, critical: p.issues.filter(i => i.severity === "critical").length, major: p.issues.filter(i => i.severity === "major").length })),
      words_vs_seo: pages.map(p => ({ x: p.word_count, y: p.seo_score, url: p.url })),
      load_vs_seo: pages.map(p => ({ x: p.load_time_ms, y: p.seo_score, url: p.url })),
      page_scores: pages.map(p => ({ url: p.url, seo: p.seo_score, design: p.design_score, performance: p.performance_score, friction: p.friction_score, accessibility: p.accessibility_score, overall: 60 })) },
    recommendations: [
      { priority: 1, category: "friction", impact: "high", effort: "low", text: "Show the price next to the add-to-cart button.", pages_affected: 1, example_url: pages[1].url },
      { priority: 2, category: "performance", impact: "high", effort: "medium", text: "Compress images and use a CDN.", pages_affected: 1, example_url: pages[1].url },
    ],
    duplicates: { titles: [], meta_descriptions: [] },
    slowest_pages: [pages[1].url, pages[0].url, pages[2].url],
    best_pages: [pages[0].url, pages[2].url, pages[1].url],
    worst_pages: [pages[1].url, pages[2].url, pages[0].url],
    top_issues: [{ title: "No visible price", category: "friction", count: 1 }],
    top_external_domains: [{ domain: "facebook.com", count: 1 }, { domain: "instagram.com", count: 1 }],
    ecommerce: { pages_with_cart_action: 2, pages_with_price: 1, ecommerce_pages: 2, avg_trust_signals: 2.3 },
  };
}

/* ---------------- global stats / version / health ---------------- */
async function refreshStats() {
  const el = $("globalStats"); if (!el) return;
  try {
    const s = await (await fetch(`${BASE}/api/stats`)).json();
    const tiles = [
      ["Version", "v" + (s.version || "2.0.0"), "windowed desktop build"],
      ["Scans this session", s.scans_this_session, `${s.pages_this_session} pages analyzed`],
      ["Saved scans", s.scans_total_saved, `${s.sites_scanned} site(s)`],
      ["Avg overall (saved)", s.avg_overall_score_saved ? s.avg_overall_score_saved + "/100" : "—", "across saved reports"],
      ["Running jobs", s.running_jobs, "live crawls"],
    ];
    el.innerHTML = tiles.map(([k, v, sub]) => `<div class="stat-tile"><div class="k">${k}</div><div class="v">${v}</div><div class="s">${escapeHtml(String(sub))}</div></div>`).join("");
  } catch { el.innerHTML = ""; }
}
async function refreshVersionHealth() {
  try {
    const v = await (await fetch(`${BASE}/api/version`)).json();
    $("versionBadge").textContent = "v" + v.version; $("footerVersion").textContent = "v" + v.version;
  } catch {}
  try {
    await (await fetch(`${BASE}/health`)).json();
    $("healthDot").classList.add("ok"); $("healthDot").title = "Server healthy";
  } catch { $("healthDot").classList.remove("ok"); }
}

/* ---------------- init ---------------- */
document.addEventListener("keydown", e => {
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") { e.preventDefault(); $("urlInput").focus(); $("urlInput").select(); }
});
applyTheme(localStorage.getItem("seowizard_theme") === "dark");
refreshVersionHealth(); refreshStats(); refreshHistory();
setInterval(refreshVersionHealth, 15000);
window.addEventListener("resize", () => { Object.values(charts).forEach(c => { try { c.resize(); } catch {} }); });


