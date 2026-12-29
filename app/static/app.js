/* ResolveIQ — Customer Complaint Resolution System Frontend */

const state = {
  presets: [],
  categories: [],
  teams: [
    "Security & Trust Operations",
    "Incident Response Desk",
    "Billing & Payments Team",
    "Senior Billing Escalations",
    "Refunds & Returns Team",
    "Resolution Lead Desk",
    "Account & Retention Team",
    "Account Recovery Specialists",
    "Technical Support Tier 2",
    "Engineering Escalation",
    "Logistics & Fulfillment Team",
    "Carrier Claims Desk",
    "Product Specialists",
    "Solutions Engineering",
  ],
  activeTicketRef: null,
  queueFilters: {},
};

const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => Array.from(document.querySelectorAll(sel));

function esc(str) {
  if (str === null || str === undefined) return "";
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function showToast(msg) {
  const el = $("#toast");
  el.textContent = msg;
  el.classList.remove("hidden");
  clearTimeout(showToast._timer);
  showToast._timer = setTimeout(() => el.classList.add("hidden"), 2800);
}

function formatSla(mins) {
  if (!mins && mins !== 0) return "—";
  if (mins < 60) return `${mins}m`;
  const hrs = mins / 60;
  return Number.isInteger(hrs) ? `${hrs}h` : `${hrs.toFixed(1)}h`;
}

function formatRelative(iso) {
  if (!iso) return "";
  const dt = new Date(iso);
  const diffMins = Math.max(0, Math.round((Date.now() - dt.getTime()) / 60000));
  if (diffMins < 1) return "just now";
  if (diffMins < 60) return `${diffMins}m ago`;
  const hrs = Math.round(diffMins / 60);
  if (hrs < 24) return `${hrs}h ago`;
  return `${Math.round(hrs / 24)}d ago`;
}

function urgencyClass(u) {
  return `badge-${(u || "medium").toLowerCase()}`;
}

function urgencyColor(u) {
  return {
    Critical: "#dc2626",
    High: "#ea580c",
    Medium: "#2563eb",
    Low: "#059669",
  }[u] || "#2563eb";
}

function statusBadgeClass(s) {
  return `badge-status-${(s || "open").toLowerCase().replace(/\s+/g, "-")}`;
}

async function apiFetch(url, options = {}) {
  const res = await fetch(url, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  if (!res.ok) {
    let errText = `HTTP ${res.status}`;
    try {
      const data = await res.json();
      errText = data.detail || errText;
    } catch (_) {}
    throw new Error(errText);
  }
  return res.json();
}

/* ==================== Navigation ==================== */
function switchTab(tab) {
  $$(".nav-tab").forEach((btn) => {
    const active = btn.dataset.tab === tab;
    btn.classList.toggle("active", active);
    btn.setAttribute("aria-selected", String(active));
  });
  $$(".tab-panel").forEach((panel) => {
    panel.classList.toggle("active", panel.id === `panel-${tab}`);
  });
  if (tab === "queue") loadQueue();
  if (tab === "analytics") loadAnalytics();
}

/* ==================== Init & Presets ==================== */
async function initApp() {
  $$(".nav-tab").forEach((btn) => btn.addEventListener("click", () => switchTab(btn.dataset.tab)));

  const textArea = $("#conversationText");
  textArea.addEventListener("input", () => {
    $("#charCount").textContent = `${textArea.value.length} chars`;
  });

  $("#clearFormBtn").addEventListener("click", () => {
    $("#customerName").value = "";
    $("#customerEmail").value = "";
    $("#channel").value = "Chat";
    $("#conversationText").value = "";
    $("#charCount").textContent = "0 chars";
  });

  $("#analyzeForm").addEventListener("submit", handleAnalyzeSubmit);
  $("#refreshQueueBtn").addEventListener("click", loadQueue);
  $("#exportCsvBtn").addEventListener("click", handleExportCsv);

  ["#filterSearch", "#filterCategory", "#filterUrgency", "#filterStatus", "#filterSort", "#filterNeedsReview"].forEach(
    (sel) => {
      const ev = sel === "#filterSearch" ? "input" : "change";
      $(sel).addEventListener(ev, debounce(loadQueue, sel === "#filterSearch" ? 220 : 0));
    }
  );

  $("#closeDrawerBtn").addEventListener("click", closeDrawer);
  $("#drawerBackdrop").addEventListener("click", closeDrawer);

  $("#loadBatchSampleBtn").addEventListener("click", loadBatchSample);
  $("#runBatchBtn").addEventListener("click", handleBatchRun);

  try {
    const info = await apiFetch("/api/model/info");
    state.presets = info.sample_presets || [];
    state.categories = info.classes || [];
    const unseen = info.metrics?.unseen_benchmark_accuracy;
    const accLabel = unseen ? ` • ${(unseen * 100).toFixed(1)}% unseen` : "";
    $("#modelStatusPill").innerHTML = `<span class="status-dot"></span>${esc(info.model_version.split("-")[0])}${accLabel}`;
    renderPresets();
  } catch (err) {
    $("#modelStatusPill").textContent = "API Error";
    showToast(`Failed to load model info: ${err.message}`);
  }

  refreshQueueBadge();
}

function debounce(fn, delay) {
  let timer;
  return (...args) => {
    clearTimeout(timer);
    timer = setTimeout(() => fn(...args), delay);
  };
}

function renderPresets() {
  const wrap = $("#presetChips");
  wrap.innerHTML = state.presets
    .map(
      (p) => `<button type="button" class="preset-chip" data-preset="${esc(p.id)}">${esc(p.label)}</button>`
    )
    .join("");
  wrap.querySelectorAll(".preset-chip").forEach((btn) => {
    btn.addEventListener("click", () => {
      const preset = state.presets.find((p) => p.id === btn.dataset.preset);
      if (!preset) return;
      $("#customerName").value = preset.customer_name || "";
      $("#customerEmail").value = "";
      $("#channel").value = preset.channel || "Chat";
      $("#conversationText").value = preset.text || "";
      $("#charCount").textContent = `${preset.text.length} chars`;
    });
  });
}

async function refreshQueueBadge() {
  try {
    const res = await apiFetch("/api/complaints?limit=1");
    $("#queueCountBadge").textContent = String(res.total || 0);
  } catch (_) {}
}

/* ==================== Analyze Single ==================== */
async function handleAnalyzeSubmit(e) {
  e.preventDefault();
  const text = $("#conversationText").value.trim();
  if (text.length < 5) {
    showToast("Please enter at least 5 characters.");
    return;
  }

  const btn = $("#analyzeSubmitBtn");
  btn.disabled = true;
  btn.classList.add("loading");

  try {
    const payload = {
      conversation_text: text,
      customer_name: $("#customerName").value.trim() || "Anonymous Customer",
      customer_email: $("#customerEmail").value.trim() || null,
      channel: $("#channel").value,
      save: $("#saveToQueue").checked,
    };
    const result = await apiFetch("/api/analyze", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    renderAnalysisResult(result);
    if (result.saved) {
      showToast(`Saved & routed as ${result.ticket_ref} → ${result.assigned_team}`);
      refreshQueueBadge();
    } else {
      showToast("Preview analysis complete (not saved)");
    }
  } catch (err) {
    showToast(`Analysis failed: ${err.message}`);
  } finally {
    btn.disabled = false;
    btn.classList.remove("loading");
  }
}

function renderAnalysisResult(r) {
  $("#emptyResult").classList.add("hidden");
  const container = $("#resultContent");
  container.classList.remove("hidden");

  const confPct = Math.round((r.category_confidence || 0) * 100);
  const urgColor = urgencyColor(r.urgency);

  const entityEntries = Object.entries(r.entities || {});
  const entityLabels = {
    order_ids: "Order IDs",
    invoice_ids: "Invoice / Ref IDs",
    amounts: "Amounts",
    emails: "Emails",
    phones: "Phones",
    error_codes: "Error Codes",
    timeframes: "Timeframes",
  };

  const scoreBarsHtml = Object.entries(r.all_scores || {})
    .sort((a, b) => b[1] - a[1])
    .map(
      ([cat, prob], i) => `
      <div class="bar-row">
        <span class="bar-label" title="${esc(cat)}">${esc(cat)}</span>
        <div class="bar-track"><div class="bar-fill ${i === 0 ? "top" : ""}" style="width:${Math.max(2, Math.round(prob * 100))}%"></div></div>
        <span class="bar-value">${Math.round(prob * 100)}%</span>
      </div>`
    )
    .join("");

  const issuesHtml = (r.detected_issues || []).length
    ? r.detected_issues
        .map(
          (iss) => `
        <div class="issue-item">
          <div class="issue-item-top">
            <span>${esc(iss.label)}</span>
            <span class="badge badge-neutral">${esc(iss.category_hint)}</span>
          </div>
          ${iss.evidence ? `<div class="issue-evidence">“${esc(iss.evidence)}”</div>` : ""}
        </div>`
        )
        .join("")
    : `<div class="cell-secondary">No specific signature matched — classified via semantic ML model.</div>`;

  const entitiesHtml = entityEntries.length
    ? entityEntries
        .map(
          ([k, vals]) => `
        <div class="entity-group">
          <div class="section-micro-label">${esc(entityLabels[k] || k)}</div>
          <div class="entity-chips">${vals.map((v) => `<span class="entity-chip">${esc(v)}</span>`).join("")}</div>
        </div>`
        )
        .join("")
    : `<div class="cell-secondary">No order IDs, amounts, emails, or error codes detected.</div>`;

  const turnsHtml =
    (r.turns || []).length > 1
      ? `<div class="card">
          <h3 class="section-heading">Conversation Turn Breakdown (${r.turn_count} turns)</h3>
          <div class="turns-list">
            ${r.turns
              .map(
                (t) => `
              <div class="turn-bubble ${esc(t.role)}">
                <div class="turn-speaker">${esc(t.speaker_label)}</div>
                <div>${esc(t.text)}</div>
              </div>`
              )
              .join("")}
          </div>
        </div>`
      : "";

  container.innerHTML = `
    <!-- Routing Hero -->
    <div class="card routing-hero">
      <div class="routing-hero-top">
        <div>
          <div class="hero-eyebrow">Routed Support Team</div>
          <div class="hero-team">${esc(r.assigned_team)}</div>
          <div class="hero-reason">${esc(r.routing_reason)}</div>
        </div>
        <div class="hero-badges">
          ${r.ticket_ref ? `<span class="badge badge-hero">${esc(r.ticket_ref)}</span>` : `<span class="badge badge-hero">Preview</span>`}
          <span class="badge ${r.urgency === "Critical" ? "badge-hero-crit" : "badge-hero"}">${esc(r.priority_queue)}</span>
        </div>
      </div>
      <div class="hero-meta-row">
        <div class="hero-meta-item"><span>First Response SLA</span><strong>${formatSla(r.sla_first_response_mins)}</strong></div>
        <div class="hero-meta-item"><span>Resolution Target</span><strong>${r.sla_resolution_hours}h</strong></div>
        <div class="hero-meta-item"><span>Channel</span><strong>${esc(r.channel)}</strong></div>
        <div class="hero-meta-item"><span>Escalated</span><strong>${r.escalated ? "Yes (Auto)" : "No"}</strong></div>
        <div class="hero-meta-item"><span>Status</span><strong>${esc(r.status)}</strong></div>
      </div>
    </div>

    ${r.escalated ? `<div class="alert-banner critical">Auto-escalated to <strong>${esc(r.assigned_team)}</strong> due to Critical urgency or repeat contact.</div>` : ""}
    ${r.needs_human_review ? `<div class="alert-banner warning">Flagged for <strong>human review</strong> — category confidence (${confPct}%) is below auto-confirm threshold.</div>` : ""}

    <!-- Core Metrics Trio -->
    <div class="metric-trio">
      <div class="card metric-card">
        <div class="section-micro-label">Category</div>
        <div class="metric-value">${esc(r.category)}</div>
        <div class="meter-track"><div class="meter-fill" style="width:${confPct}%; background: var(--primary);"></div></div>
        <div class="meter-sub">${confPct}% confidence</div>
      </div>

      <div class="card metric-card">
        <div class="section-micro-label">Urgency</div>
        <div class="metric-value">
          <span class="badge ${urgencyClass(r.urgency)}">${esc(r.urgency)}</span>
          <span class="mono-id" style="color:${urgColor}">${r.urgency_score}/100</span>
        </div>
        <div class="meter-track"><div class="meter-fill" style="width:${r.urgency_score}%; background: ${urgColor};"></div></div>
        <div class="meter-sub">${r.is_repeat_contact ? "Repeat follow-up detected" : "First-time contact"}</div>
      </div>

      <div class="card metric-card">
        <div class="section-micro-label">Sentiment</div>
        <div class="metric-value">${esc(r.sentiment)}</div>
        <div class="meter-track"><div class="meter-fill" style="width:${Math.round(((r.sentiment_score + 1) / 2) * 100)}%; background: ${r.sentiment === "Angry" ? "#dc2626" : r.sentiment === "Negative" ? "#f59e0b" : r.sentiment === "Positive" ? "#10b981" : "#64748b"};"></div></div>
        <div class="meter-sub">Polarity: ${r.sentiment_score > 0 ? "+" : ""}${r.sentiment_score}</div>
      </div>
    </div>

    <!-- Executive Summary -->
    <div class="card">
      <div class="section-micro-label">Executive Summary</div>
      <div class="summary-box">${esc(r.summary)}</div>
    </div>

    <!-- Issues & Entities -->
    <div class="detail-grid-2">
      <div class="card">
        <h3 class="section-heading">Detected Issues</h3>
        <div class="issue-list">${issuesHtml}</div>
      </div>
      <div class="card">
        <h3 class="section-heading">Extracted Entities</h3>
        ${entitiesHtml}
      </div>
    </div>

    <!-- Scores & Urgency Reasons -->
    <div class="detail-grid-2">
      <div class="card">
        <h3 class="section-heading">Category Probabilities</h3>
        <div class="bar-chart">${scoreBarsHtml}</div>
      </div>
      <div class="card">
        <h3 class="section-heading">Urgency Score Factors</h3>
        <ul class="clean-list">
          ${(r.urgency_reasons || []).map((x) => `<li>${esc(x)}</li>`).join("")}
        </ul>
      </div>
    </div>

    <!-- Recommended Actions & Draft Reply -->
    <div class="detail-grid-2">
      <div class="card">
        <h3 class="section-heading">Recommended Agent Actions</h3>
        <div class="action-checklist">
          ${(r.recommended_actions || [])
            .map((a) => `<label class="action-item"><input type="checkbox" /><span>${esc(a)}</span></label>`)
            .join("")}
        </div>
      </div>
      <div class="card">
        <div class="card-header" style="margin-bottom:8px;">
          <h3 class="section-heading" style="margin:0;">Suggested Customer Reply</h3>
          <button type="button" class="btn btn-ghost btn-sm" id="copyReplyBtn">Copy</button>
        </div>
        <div class="reply-box" id="suggestedReplyText">${esc(r.suggested_reply)}</div>
      </div>
    </div>

    ${turnsHtml}
  `;

  const copyBtn = $("#copyReplyBtn");
  if (copyBtn) {
    copyBtn.addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(r.suggested_reply || "");
        showToast("Suggested reply copied to clipboard");
      } catch (_) {
        showToast("Copy failed — please select text manually");
      }
    });
  }
}

/* ==================== Complaint Queue ==================== */
function buildFilterQuery() {
  const params = new URLSearchParams();
  const q = $("#filterSearch").value.trim();
  const cat = $("#filterCategory").value;
  const urg = $("#filterUrgency").value;
  const status = $("#filterStatus").value;
  const sort = $("#filterSort").value;
  const rev = $("#filterNeedsReview").checked;

  if (q) params.set("q", q);
  if (cat) params.set("category", cat);
  if (urg) params.set("urgency", urg);
  if (status) params.set("status", status);
  if (sort) params.set("sort", sort);
  if (rev) params.set("needs_review", "true");
  return params.toString();
}

async function loadQueue() {
  const qs = buildFilterQuery();
  const tbody = $("#queueTableBody");
  try {
    const data = await apiFetch(`/api/complaints?${qs}`);
    $("#queueCountBadge").textContent = String(data.total || 0);
    $("#queueSummaryText").textContent = `Showing ${data.items.length} of ${data.total} ticket${data.total === 1 ? "" : "s"}`;

    if (!data.items.length) {
      tbody.innerHTML = `<tr><td colspan="7" class="table-empty">No matching complaints found.</td></tr>`;
      return;
    }

    tbody.innerHTML = data.items
      .map((item) => {
        const fallbackSnippet = (item.conversation_text || "").replace(/\s+/g, " ").trim();
        const topIssue = item.detected_issues?.[0]?.label
          || (fallbackSnippet.length > 58 ? `${fallbackSnippet.slice(0, 58)}…` : fallbackSnippet);
        return `
        <tr class="clickable" data-ref="${esc(item.ticket_ref)}">
          <td>
            <div class="mono-id">${esc(item.ticket_ref)}</div>
            <div class="cell-secondary">${formatRelative(item.created_at)}</div>
          </td>
          <td>
            <div class="cell-primary">${esc(item.customer_name)}</div>
            <div class="cell-secondary">${esc(item.channel)}${item.needs_human_review ? " · ⚠ Review" : ""}</div>
          </td>
          <td>
            <div class="cell-primary">${esc(item.category)}</div>
            <div class="cell-secondary">${esc(topIssue)}</div>
          </td>
          <td>
            <span class="badge ${urgencyClass(item.urgency)}">${esc(item.urgency)} · ${item.urgency_score}</span>
          </td>
          <td>
            <div class="cell-primary">${esc(item.assigned_team)}</div>
            <div class="cell-secondary">${esc(item.priority_queue)}</div>
          </td>
          <td><span class="mono-id" style="color:var(--text-secondary)">${formatSla(item.sla_first_response_mins)}</span></td>
          <td><span class="badge ${statusBadgeClass(item.status)}">${esc(item.status)}</span></td>
        </tr>`;
      })
      .join("");

    tbody.querySelectorAll("tr.clickable").forEach((tr) => {
      tr.addEventListener("click", () => openTicketDrawer(tr.dataset.ref));
    });
  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="7" class="table-empty">Error loading queue: ${esc(err.message)}</td></tr>`;
  }
}

function handleExportCsv() {
  const qs = buildFilterQuery();
  window.location.href = `/api/complaints/export/csv?${qs}`;
}

/* ==================== Ticket Detail Drawer ==================== */
async function openTicketDrawer(ticketRef) {
  state.activeTicketRef = ticketRef;
  $("#drawerBackdrop").classList.remove("hidden");
  $("#ticketDrawer").classList.remove("hidden");
  $("#drawerTicketRef").textContent = ticketRef;
  $("#drawerTitle").textContent = "Loading…";
  $("#drawerBody").innerHTML = `<div class="cell-secondary">Fetching ticket details…</div>`;

  try {
    const t = await apiFetch(`/api/complaints/${encodeURIComponent(ticketRef)}`);
    renderDrawerContent(t);
  } catch (err) {
    $("#drawerBody").innerHTML = `<div class="alert-banner critical">${esc(err.message)}</div>`;
  }
}

function closeDrawer() {
  $("#drawerBackdrop").classList.add("hidden");
  $("#ticketDrawer").classList.add("hidden");
  state.activeTicketRef = null;
}

function renderDrawerContent(t) {
  $("#drawerTitle").textContent = `${t.customer_name} — ${t.category}`;
  const catOpts = (state.categories.length ? state.categories : [
    "Security & Fraud",
    "Billing & Payments",
    "Refund & Return",
    "Cancellation & Account",
    "Technical Issue",
    "Delivery & Shipping",
    "Product Inquiry",
  ])
    .map((c) => `<option value="${esc(c)}" ${c === t.category ? "selected" : ""}>${esc(c)}</option>`)
    .join("");

  const teamSet = new Set(state.teams);
  teamSet.add(t.assigned_team);
  const teamOpts = Array.from(teamSet)
    .map((tm) => `<option value="${esc(tm)}" ${tm === t.assigned_team ? "selected" : ""}>${esc(tm)}</option>`)
    .join("");

  const statusOpts = ["Open", "In Progress", "Escalated", "Resolved", "Closed"]
    .map((s) => `<option value="${s}" ${s === t.status ? "selected" : ""}>${s}</option>`)
    .join("");

  const urgOpts = ["Critical", "High", "Medium", "Low"]
    .map((u) => `<option value="${u}" ${u === t.urgency ? "selected" : ""}>${u}</option>`)
    .join("");

  const issues = (t.detected_issues || [])
    .map((i) => `<span class="badge badge-neutral">${esc(i.label)}</span>`)
    .join(" ");

  const logsHtml = (t.audit_logs || [])
    .map(
      (l) => `
      <div class="audit-item">
        <div><strong>${esc(l.action)}</strong> · ${esc(l.actor)} · <span class="cell-secondary">${formatRelative(l.created_at)}</span></div>
        <div class="cell-secondary">${esc(l.detail)}</div>
      </div>`
    )
    .join("");

  $("#drawerBody").innerHTML = `
    <div class="drawer-section">
      <div style="display:flex; gap:8px; flex-wrap:wrap; margin-bottom:10px;">
        <span class="badge ${urgencyClass(t.urgency)}">${esc(t.urgency)} (${t.urgency_score}/100)</span>
        <span class="badge ${statusBadgeClass(t.status)}">${esc(t.status)}</span>
        <span class="badge badge-neutral">${esc(t.channel)}</span>
        <span class="badge badge-neutral">${Math.round(t.category_confidence * 100)}% conf</span>
        ${t.needs_human_review ? `<span class="badge badge-high">Needs Review</span>` : ""}
      </div>
      <div class="summary-box">${esc(t.summary)}</div>
      ${issues ? `<div style="margin-top:10px; display:flex; gap:6px; flex-wrap:wrap;">${issues}</div>` : ""}
    </div>

    <div class="drawer-section">
      <div class="section-micro-label">Original Conversation</div>
      <div class="reply-box">${esc(t.conversation_text)}</div>
    </div>

    <div class="drawer-section">
      <div class="section-micro-label">Update Triage &amp; Routing</div>
      <div class="override-grid">
        <div class="field">
          <label for="dwStatus">Status</label>
          <select id="dwStatus">${statusOpts}</select>
        </div>
        <div class="field">
          <label for="dwTeam">Assigned Team</label>
          <select id="dwTeam">${teamOpts}</select>
        </div>
        <div class="field">
          <label for="dwCategory">Category Override</label>
          <select id="dwCategory">${catOpts}</select>
        </div>
        <div class="field">
          <label for="dwUrgency">Urgency Override</label>
          <select id="dwUrgency">${urgOpts}</select>
        </div>
      </div>
      <div class="field" style="margin-top:10px;">
        <label for="dwNotes">Resolution Notes</label>
        <textarea id="dwNotes" rows="3" style="min-height:80px;" placeholder="Add investigation or resolution notes…">${esc(t.resolution_notes || "")}</textarea>
      </div>
      <div class="form-footer" style="margin-top:12px;">
        <button type="button" class="btn btn-danger btn-sm" id="dwDeleteBtn">Delete Ticket</button>
        <button type="button" class="btn btn-primary" id="dwSaveBtn">Save Changes</button>
      </div>
    </div>

    <div class="drawer-section">
      <div class="section-micro-label">Suggested Reply</div>
      <div class="reply-box">${esc(t.suggested_reply)}</div>
    </div>

    <div class="drawer-section">
      <div class="section-micro-label">Audit Trail</div>
      <div style="display:flex; flex-direction:column; gap:7px;">${logsHtml || '<span class="cell-secondary">No events yet.</span>'}</div>
    </div>
  `;

  $("#dwSaveBtn").addEventListener("click", async () => {
    try {
      const updated = await apiFetch(`/api/complaints/${encodeURIComponent(t.ticket_ref)}`, {
        method: "PATCH",
        body: JSON.stringify({
          status: $("#dwStatus").value,
          assigned_team: $("#dwTeam").value,
          category: $("#dwCategory").value,
          urgency: $("#dwUrgency").value,
          resolution_notes: $("#dwNotes").value,
        }),
      });
      showToast(`Updated ${t.ticket_ref}`);
      renderDrawerContent(updated);
      loadQueue();
    } catch (err) {
      showToast(`Update failed: ${err.message}`);
    }
  });

  $("#dwDeleteBtn").addEventListener("click", async () => {
    if (!confirm(`Delete ticket ${t.ticket_ref}?`)) return;
    try {
      await apiFetch(`/api/complaints/${encodeURIComponent(t.ticket_ref)}`, { method: "DELETE" });
      showToast(`Deleted ${t.ticket_ref}`);
      closeDrawer();
      loadQueue();
      refreshQueueBadge();
    } catch (err) {
      showToast(`Delete failed: ${err.message}`);
    }
  });
}

/* ==================== Batch Triage ==================== */
function loadBatchSample() {
  $("#batchInput").value = [
    "My account was hacked from another country and an unauthorized purchase of $390 was made!",
    "I got charged twice ($49.00 each) for invoice INV-2026-5012 on my credit card statement.",
    "Order ORD-44901 says delivered on tracking but nothing arrived at my apartment door.",
    "The mobile app crashes every time I click export CSV with error HTTP 500.",
    "Quick question: does the SmartWatch Pro support swimming waterproofing and fast charging?",
  ].join("\n---\n");
}

async function handleBatchRun() {
  const raw = $("#batchInput").value.trim();
  if (!raw) {
    showToast("Paste at least one complaint first.");
    return;
  }

  let chunks = raw.includes("---")
    ? raw.split(/\n?---+\n?/)
    : raw.split(/\n\s*\n|\n/);
  chunks = chunks.map((s) => s.trim()).filter((s) => s.length >= 5);

  if (!chunks.length) {
    showToast("No valid complaint texts found.");
    return;
  }

  const btn = $("#runBatchBtn");
  btn.disabled = true;
  btn.textContent = "Processing…";

  try {
    const res = await apiFetch("/api/analyze/batch", {
      method: "POST",
      body: JSON.stringify({
        items: chunks.map((text, idx) => ({
          conversation_text: text,
          customer_name: `Batch Customer ${idx + 1}`,
          channel: "Batch Import",
        })),
        save: $("#batchSaveToggle").checked,
      }),
    });

    const critCount = res.results.filter((x) => x.urgency === "Critical").length;
    const highCount = res.results.filter((x) => x.urgency === "High").length;
    const out = $("#batchResults");
    out.classList.remove("hidden");
    out.innerHTML = `
      <div class="batch-summary-bar">
        <strong>${res.count} analyzed</strong>
        <span>•</span>
        <span style="color:var(--crit-fg)"><strong>${critCount}</strong> Critical</span>
        <span style="color:var(--high-fg)"><strong>${highCount}</strong> High</span>
        <span>•</span>
        <span>${res.saved ? "Saved to Complaint Queue" : "Preview only"}</span>
      </div>
      <div class="table-wrap">
        <table class="data-table">
          <thead>
            <tr>
              <th>Ref</th>
              <th>Complaint Snippet</th>
              <th>Category</th>
              <th>Urgency</th>
              <th>Routed Team</th>
              <th>SLA</th>
            </tr>
          </thead>
          <tbody>
            ${res.results
              .map(
                (r) => `
              <tr>
                <td><span class="mono-id">${esc(r.ticket_ref || "Preview")}</span></td>
                <td>${esc(r.conversation_text.slice(0, 75))}${r.conversation_text.length > 75 ? "…" : ""}</td>
                <td><strong>${esc(r.category)}</strong><div class="cell-secondary">${Math.round(r.category_confidence * 100)}% conf</div></td>
                <td><span class="badge ${urgencyClass(r.urgency)}">${esc(r.urgency)} · ${r.urgency_score}</span></td>
                <td>${esc(r.assigned_team)}</td>
                <td><span class="mono-id" style="color:var(--text-secondary)">${formatSla(r.sla_first_response_mins)}</span></td>
              </tr>`
              )
              .join("")}
          </tbody>
        </table>
      </div>
    `;
    showToast(`Batch complete: ${res.count} tickets routed`);
    if (res.saved) refreshQueueBadge();
  } catch (err) {
    showToast(`Batch triage failed: ${err.message}`);
  } finally {
    btn.disabled = false;
    btn.textContent = "Run Batch Triage";
  }
}

/* ==================== Analytics & Routing Rules ==================== */
async function loadAnalytics() {
  try {
    const [overview, rulesRes] = await Promise.all([
      apiFetch("/api/analytics/overview"),
      apiFetch("/api/routing-rules"),
    ]);

    const k = overview.kpis;
    $("#kpiGrid").innerHTML = `
      <div class="kpi-card"><div class="kpi-label">Total Complaints</div><div class="kpi-val">${k.total_complaints}</div></div>
      <div class="kpi-card"><div class="kpi-label">Active Queue</div><div class="kpi-val primary">${k.active_complaints}</div></div>
      <div class="kpi-card"><div class="kpi-label">Critical</div><div class="kpi-val crit">${k.critical_count}</div></div>
      <div class="kpi-card"><div class="kpi-label">Escalated</div><div class="kpi-val crit">${k.escalated_count}</div></div>
      <div class="kpi-card"><div class="kpi-label">Resolved</div><div class="kpi-val ok">${k.resolved_count}</div></div>
      <div class="kpi-card"><div class="kpi-label">Avg Confidence</div><div class="kpi-val">${Math.round(k.avg_confidence * 100)}%</div></div>
    `;

    renderBarChart("#chartCategories", overview.by_category);
    renderBarChart("#chartUrgency", overview.by_urgency, {
      Critical: "#dc2626",
      High: "#ea580c",
      Medium: "#2563eb",
      Low: "#059669",
    });
    renderBarChart("#chartStatus", overview.by_status);
    renderBarChart("#chartChannels", overview.by_channel);

    // Model Diagnostics
    const m = overview.model?.metrics || {};
    const audit = m.original_kaggle_audit || {};
    $("#modelDiagnostics").innerHTML = `
      <div class="diag-grid">
        <div class="diag-box">
          <div class="section-micro-label">Original Kaggle Baseline (v1)</div>
          <div class="diag-metric" style="color:var(--crit-fg)">${audit.baseline_v1_cv_accuracy ? `${(audit.baseline_v1_cv_accuracy * 100).toFixed(1)}%` : "18.6%"}</div>
          <div class="cell-secondary">Random chance: 20.0% (5 classes)</div>
        </div>
        <div class="diag-box highlight">
          <div class="section-micro-label">Production Model (v2) Unseen</div>
          <div class="diag-metric" style="color:var(--primary)">${m.unseen_benchmark_accuracy ? `${(m.unseen_benchmark_accuracy * 100).toFixed(1)}%` : "—"}</div>
          <div class="cell-secondary">Macro F1: ${m.unseen_benchmark_macro_f1 ?? "—"} (${m.unseen_benchmark_count ?? 35} unseen cases)</div>
        </div>
      </div>
      <div class="diag-note">
        <strong>Root-cause finding:</strong> Statistical independence check on <code>customer_support_tickets.csv</code> (${audit.rows || 8469} rows) found <em>Ticket Subject vs Type</em> χ² = ${audit.subject_vs_type_chi2 ?? "39.57"} (<strong>p = ${audit.subject_vs_type_p_value ?? "0.9807"}</strong>) and <em>Subject vs Priority</em> p = ${audit.subject_vs_priority_p_value ?? "0.6480"} — labels behave like uniform random noise. ResolveIQ v2 trains word + character n-gram TF-IDF with Logistic Regression on ${m.total_samples ?? 2380} curated multi-turn conversations, fused with high-precision issue signature detection.
      </div>
    `;

    // Team Workload
    $("#teamWorkloadBody").innerHTML = (overview.team_workload || [])
      .map(
        (w) => `
      <tr>
        <td class="cell-primary">${esc(w.team)}</td>
        <td><span class="mono-id" style="color:var(--text)">${w.total}</span></td>
        <td>${w.open}</td>
        <td>${w.critical ? `<span class="badge badge-critical">${w.critical}</span>` : "0"}</td>
        <td><span class="mono-id" style="color:var(--text-secondary)">${formatSla(w.avg_sla_mins)}</span></td>
      </tr>`
      )
      .join("");

    // Routing Rules
    $("#routingRulesBody").innerHTML = (rulesRes.items || [])
      .map(
        (rule) => `
      <tr data-rule-id="${rule.id}">
        <td class="cell-primary">${esc(rule.category)}</td>
        <td><input type="text" class="rr-team" value="${esc(rule.team_name)}" /></td>
        <td><input type="text" class="rr-esc" value="${esc(rule.escalation_team)}" /></td>
        <td><input type="number" class="rr-crit" min="5" max="1440" value="${rule.sla_critical_mins}" /></td>
        <td><input type="number" class="rr-high" min="5" max="2880" value="${rule.sla_high_mins}" /></td>
        <td><input type="number" class="rr-med" min="15" max="4320" value="${rule.sla_medium_mins}" /></td>
        <td style="text-align:center;"><input type="checkbox" class="rr-auto" style="width:auto; accent-color:var(--primary);" ${rule.auto_escalate_on_critical ? "checked" : ""} /></td>
        <td><button type="button" class="btn btn-secondary btn-sm rr-save-btn">Save</button></td>
      </tr>`
      )
      .join("");

    $$("#routingRulesBody .rr-save-btn").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const tr = btn.closest("tr");
        const id = tr.dataset.ruleId;
        try {
          await apiFetch(`/api/routing-rules/${id}`, {
            method: "PATCH",
            body: JSON.stringify({
              team_name: tr.querySelector(".rr-team").value.trim(),
              escalation_team: tr.querySelector(".rr-esc").value.trim(),
              sla_critical_mins: Number(tr.querySelector(".rr-crit").value),
              sla_high_mins: Number(tr.querySelector(".rr-high").value),
              sla_medium_mins: Number(tr.querySelector(".rr-med").value),
              auto_escalate_on_critical: tr.querySelector(".rr-auto").checked,
            }),
          });
          showToast("Routing rule saved");
        } catch (err) {
          showToast(`Failed to save rule: ${err.message}`);
        }
      });
    });
  } catch (err) {
    showToast(`Analytics error: ${err.message}`);
  }
}

function renderBarChart(selector, countsObj, colorMap = {}) {
  const el = $(selector);
  const entries = Object.entries(countsObj || {});
  const maxVal = Math.max(1, ...entries.map(([, v]) => v));
  if (!entries.length) {
    el.innerHTML = `<div class="cell-secondary">No data yet.</div>`;
    return;
  }
  el.innerHTML = entries
    .map(([label, count]) => {
      const pct = Math.max(count ? 4 : 0, Math.round((count / maxVal) * 100));
      const color = colorMap[label] || "var(--primary)";
      return `
      <div class="bar-row">
        <span class="bar-label" title="${esc(label)}">${esc(label)}</span>
        <div class="bar-track"><div class="bar-fill" style="width:${pct}%; background:${color};"></div></div>
        <span class="bar-value">${count}</span>
      </div>`;
    })
    .join("");
}

document.addEventListener("DOMContentLoaded", initApp);
