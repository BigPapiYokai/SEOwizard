/* SEOwizard dashboard frontend logic */

const BASE = ""; // same-origin API
let charts = {};
let currentReport = null;

// ------------------------------------------------------------------ //
// elements
// ------------------------------------------------------------------ //
const $ = (id) => document.getElementById(id);
const urlInput = $("urlInput");
const analyzeBtn = $("analyzeBtn");
const statusBox = $("statusBox");
const results = $("results");

function setStatus(html, cls) {
  statusBox.innerHTML = html;
  statusBox.className = "status " + (cls || "");
  statusBox.classList.remove("hidden");
}

function hideStatus() {
  statusBox.classList.add("hidden");
}

// ------------------------------------------------------------------ //
// charts
// ------------------------------------------------------------------ //
function scoreColor(score) {
  if (score >= 80) return "#10b981";
  if (score >= 60) return "#f59e0b";
  return "#ef4444";
}

function grade(score) {
  if (score >= 90) return "A";
  if (score >= 80) return "B";
  if (score >= 70) return "C";
  if (score >= 60) return "D";
  return "F";
}

function scoreNote(kind, score) {
  const map = {
    seo: [
      "Strong SEO foundation.",
      "Decent, but several quick wins available.",
      "Needs work before it can compete in search.",
      "Major SEO gaps — rankings are at risk.",
    ],
    design: [
      "Clean, mobile-friendly design.",
      "Mostly good with minor usability flaws.",
      "Usability issues may frustrate visitors.",
      "Major design flaws will drive visitors away.",
    ],
    overall: [
      "Excellent overall health.",
      "Good overall — fix major issues to improve.",
      "Fair — several issues hold it back.",
      "Poor — critical issues block growth.",
    ],
  };
  const arr = map[kind] || [];
  if (score >= 85) return arr[0];
  if (score >= 70) return arr[1];
  if (score >= 50) return arr[2];
  return arr[3];
}

function makeDonut(canvasId, score, labelColor) {
  const canvas = document.getElementById(canvasId);
  if (!canvas) return;
  const ctx = canvas.getContext("2d");
  if (charts[canvasId]) charts[canvasId].destroy();
  charts[canvasId] = new Chart(ctx, {
    type: "doughnut",
    data: {
      labels: ["Score", "Remaining"],
      datasets: [
        {
          data: [score, 100 - score],
          backgroundColor: [labelColor, "#e5e7eb"],
          borderWidth: 0,
          cutout: "82%",
        },
      ],
    },
    options: {
      responsive: true,
      cutout: "82%",
      plugins: { legend: { display: false }, tooltip: { enabled: false } },
    },
  });
}

function renderScoreCard(kind, score) {
  const cap = kind.charAt(0).toUpperCase() + kind.slice(1);
  $(`score${cap}`).textContent = score;
  $(`grade${cap}`).textContent = grade(score);
  $(`note${cap}`).textContent = scoreNote(kind, score);
  $(`score${cap}`).style.color = scoreColor(score);
  makeDonut(`chart${cap}`, score, scoreColor(score));
}

// ------------------------------------------------------------------ //
// charts: categories & severity
// ------------------------------------------------------------------ //
function renderCharts(report) {
  const cat = report.issues_by_category || {};
  const sevCrit = (report.pages || []).reduce(
    (s, p) => s + p.issues.filter((i) => i.severity === "critical").length,
    0
  );
  const sevMaj = (report.pages || []).reduce(
    (s, p) => s + p.issues.filter((i) => i.severity === "major").length,
    0
  );
  const sevMin = (report.pages || []).reduce(
    (s, p) => s + p.issues.filter((i) => i.severity === "minor").length,
    0
  );
  const sevInfo = (report.pages || []).reduce(
    (s, p) => s + p.issues.filter((i) => i.severity === "info").length,
    0
  );

  const catCtx = document.getElementById("chartCategories").getContext("2d");
  if (charts.chartCategories) charts.chartCategories.destroy();
  charts.chartCategories = new Chart(catCtx, {
    type: "bar",
    data: {
      labels: ["SEO", "Design", "Friction", "Performance"],
      datasets: [
        {
          label: "Issues",
          data: [cat.seo || 0, cat.design || 0, cat.friction || 0, cat.performance || 0],
          backgroundColor: ["#2563eb", "#0ea5e9", "#ef4444", "#f59e0b"],
        },
      ],
    },
    options: {
      responsive: true,
      plugins: { legend: { display: false } },
      scales: { y: { beginAtZero: true, ticks: { stepSize: 1 } } },
    },
  });

  const sevCtx = document.getElementById("chartSeverity").getContext("2d");
  if (charts.chartSeverity) charts.chartSeverity.destroy();
  charts.chartSeverity = new Chart(sevCtx, {
    type: "pie",
    data: {
      labels: ["Critical", "Major", "Minor", "Info"],
      datasets: [
        {
          data: [sevCrit, sevMaj, sevMin, sevInfo],
          backgroundColor: ["#ef4444", "#f59e0b", "#9ca3af", "#0ea5e9"],
        },
      ],
    },
    options: { responsive: true, plugins: { legend: { position: "bottom" } } },
  });
}

// ------------------------------------------------------------------ //
// render full report
// ------------------------------------------------------------------ //
function renderReport(report) {
  currentReport = report;

  $("reportSite").textContent = report.site_url;
  $("pageCount").textContent = report.total_pages;
  $("issueCount").textContent = (report.pages || []).reduce(
    (s, p) => s + p.issues.length,
    0
  );

  renderScoreCard("seo", report.overall_seo_score);
  renderScoreCard("design", report.overall_design_score);
  renderScoreCard("overall", report.overall_score);

  const exp = report.rating_explanation || {};
  $("expOverall").textContent = exp.overall || "";
  $("expSeo").textContent = exp.seo || "";
  $("expDesign").textContent = exp.design || "";
  $("expFriction").textContent = exp.friction || "";

  const summaryList = $("summaryList");
  summaryList.innerHTML = "";
  (report.summary || []).forEach((line) => {
    const li = document.createElement("li");
    li.textContent = line;
    summaryList.appendChild(li);
  });

  renderCharts(report);

  renderIssues("all");

  const sugList = $("suggestionsList");
  sugList.innerHTML = "";
  if ((report.top_suggestions || []).length === 0) {
    sugList.innerHTML = '<li class="empty">No specific suggestions — keep monitoring.</li>';
  } else {
    (report.top_suggestions || []).forEach((s) => {
      const li = document.createElement("li");
      li.textContent = s;
      sugList.appendChild(li);
    });
  }

  const friList = $("frictionList");
  friList.innerHTML = "";
  if ((report.top_friction_points || []).length === 0) {
    friList.innerHTML = '<li class="empty">No major purchase-friction points detected.</li>';
  } else {
    (report.top_friction_points || []).forEach((f) => {
      const li = document.createElement("li");
      li.textContent = f;
      friList.appendChild(li);
    });
  }

  const tbody = $("pagesTbody");
  tbody.innerHTML = "";
  (report.pages || []).forEach((p) => {
    const tr = document.createElement("tr");
    const issueCount = p.issues.length;
    const crit = p.issues.filter((i) => i.severity === "critical").length;
    const maj = p.issues.filter((i) => i.severity === "major").length;
    let rowClass = "";
    if (crit > 0) rowClass = "severity-critical";
    else if (maj > 0) rowClass = "severity-major";
    else if (issueCount > 0) rowClass = "severity-minor";
    tr.className = rowClass;
    tr.innerHTML = `
      <td class="url-cell">${escapeHtml(p.url)}</td>
      <td><span class="badge badge-http">${p.status_code || 0}</span></td>
      <td>${p.load_time_ms} ms</td>
      <td><span class="badge badge-seo">${p.seo_score}</span></td>
      <td><span class="badge badge-design">${p.design_score}</span></td>
      <td>${p.word_count}</td>
      <td>${issueCount}</td>
    `;
    tbody.appendChild(tr);
  });

  results.classList.remove("hidden");
  results.scrollIntoView({ behavior: "smooth" });
}

function renderIssues(filter) {
  const list = $("issuesList");
  list.innerHTML = "";
  let issues = [];
  if (currentReport && currentReport.pages) {
    currentReport.pages.forEach((p) => {
      p.issues.forEach((i) => {
        issues.push({ ...i, page: p.url });
      });
    });
  }
  if (filter !== "all") {
    issues = issues.filter((i) => i.category === filter);
  }
  if (issues.length === 0) {
    list.innerHTML = '<div class="empty">No issues in this category.</div>';
    return;
  }
  issues.forEach((i) => {
    const div = document.createElement("div");
    div.className = `issue severity-${i.severity}`;
    div.innerHTML = `
      <span class="issue-badge">${i.severity}</span>
      <div class="issue-body">
        <div class="issue-title">${escapeHtml(i.title)}</div>
        <div class="issue-desc">${escapeHtml(i.description)}</div>
        ${i.location ? `<div class="issue-loc">${escapeHtml(i.location)}</div>` : ""}
        <div class="issue-fix">Fix: ${escapeHtml(i.fix || "N/A")}</div>
      </div>
    `;
    list.appendChild(div);
  });
}

document.querySelectorAll(".tab").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".tab").forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    renderIssues(btn.dataset.tab);
  });
});

// ------------------------------------------------------------------ //
// analyze flow
// ------------------------------------------------------------------ //
analyzeBtn.addEventListener("click", async () => {
  const url = urlInput.value.trim();
  if (!url) {
    urlInput.focus();
    return;
  }
  analyzeBtn.disabled = true;
  analyzeBtn.textContent = "Crawling...";
  results.classList.add("hidden");
  hideStatus();

  try {
    const resp = await fetch(`${BASE}/analyze`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        url,
        max_pages: parseInt($("maxPages").value, 10) || 60,
        max_depth: parseInt($("maxDepth").value, 10) || 3,
      }),
    });
    if (!resp.ok) throw new Error("Failed to start analysis");
    const data = await resp.json();
    const jobId = data.job_id;
    await pollJob(jobId);
  } catch (err) {
    setStatus("Error: " + escapeHtml(err.message), "error");
    analyzeBtn.disabled = false;
    analyzeBtn.textContent = "Start Analysis";
  }
});

async function pollJob(jobId) {
  let done = false;
  while (!done) {
    await new Promise((r) => setTimeout(r, 1500));
    const resp = await fetch(`${BASE}/analyze/${jobId}`);
    const job = await resp.json();
    setStatus(
      `<div class="spinner"></div><div>Analysis ${job.status}… ${job.progress}%</div>`,
      "running"
    );
    if (job.status === "done") {
      done = true;
      hideStatus();
      analyzeBtn.disabled = false;
      analyzeBtn.textContent = "Start Analysis";
      const reportResp = await fetch(`${BASE}/report/${jobId}`);
      const report = await reportResp.json();
      renderReport(report);
    } else if (job.status === "error") {
      done = true;
      hideStatus();
      setStatus("Error: " + escapeHtml(job.error || "Unknown error"), "error");
      analyzeBtn.disabled = false;
      analyzeBtn.textContent = "Start Analysis";
    }
  }
}

// ------------------------------------------------------------------ //
// utils
// ------------------------------------------------------------------ //
function escapeHtml(text) {
  if (text == null) return "";
  const div = document.createElement("div");
  div.textContent = String(text);
  return div.innerHTML;
}

urlInput.addEventListener("keydown", (e) => {
  if (e.key === "Enter") {
    e.preventDefault();
    analyzeBtn.click();
  }
});
