/**
 * AI Daily Radar — UI Rendering Module (Pure DOM helpers, XSS-safe)
 */
import { APP_CONFIG } from "./config.js";

function escapeHtml(str) {
  return String(str ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function formatDateTime(isoString) {
  if (!isoString) return "Chưa rõ";
  try {
    const dt = new Date(isoString);
    return new Intl.DateTimeFormat("vi-VN", {
      day: "2-digit",
      month: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
    }).format(dt);
  } catch {
    return isoString;
  }
}

function getSourceLabel(source) {
  return APP_CONFIG.sourceLabels[source] || source;
}

function getTypeBadgeClass(itemType) {
  const lower = String(itemType || "").toLowerCase();
  if (lower === "model") return "badge-type-model";
  if (lower === "paper") return "badge-type-paper";
  return "badge-type-repo";
}

export function renderStatusHeader(status) {
  const pill = document.getElementById("status-indicator");
  const textEl = document.getElementById("status-text");
  const listEl = document.getElementById("fetcher-status-list");

  if (!status) {
    pill.className = "status-pill status-partial";
    textEl.textContent = "Chưa có dữ liệu trạng thái";
    return;
  }

  pill.className = `status-pill status-${status.overall_status || "ok"}`;
  const timeStr = formatDateTime(status.last_run);
  const itemsNote =
    status.items_published > 0
      ? `${status.items_published} tin`
      : "0 tin mới";
  textEl.textContent = `Cập nhật ${timeStr} · ${itemsNote}`;

  if (Array.isArray(status.fetchers) && status.fetchers.length > 0) {
    listEl.innerHTML = status.fetchers
      .map((f) => {
        const cls = `fetcher-${f.status || "skipped"}`;
        const detail =
          f.status === "ok"
            ? `${f.items_fetched} mục`
            : f.status === "skipped"
              ? "Đã tắt"
              : "Lỗi";
        return `
          <div class="fetcher-row">
            <div>
              <strong>${escapeHtml(getSourceLabel(f.name))}</strong>
              ${f.error_message ? `<div class="muted-text" style="margin:2px 0 0;font-size:0.75rem">${escapeHtml(f.error_message)}</div>` : ""}
            </div>
            <span class="fetcher-badge ${cls}">${escapeHtml(detail)}</span>
          </div>
        `;
      })
      .join("");
  }
}

export function renderArchiveSelect(indexData, selectedDate) {
  const select = document.getElementById("archive-select");
  const archives = indexData?.archives || [];

  const options = ['<option value="latest">Mới nhất</option>'];
  for (const entry of archives) {
    const label = `${entry.date} (${entry.count} tin)`;
    const selectedAttr = selectedDate === entry.date ? "selected" : "";
    options.push(
      `<option value="${escapeHtml(entry.date)}" ${selectedAttr}>${escapeHtml(label)}</option>`
    );
  }
  select.innerHTML = options.join("");
  if (selectedDate === "latest") {
    select.value = "latest";
  }
}

export function renderSourceFilters(activeSource, availableSources, onSelect) {
  const container = document.getElementById("source-filters");
  const sources = ["all", ...availableSources];

  container.innerHTML = sources
    .map((src) => {
      const active = src === activeSource ? "active" : "";
      return `<button class="chip-btn ${active}" data-source="${escapeHtml(src)}">${escapeHtml(getSourceLabel(src))}</button>`;
    })
    .join("");

  container.querySelectorAll(".chip-btn").forEach((btn) => {
    btn.addEventListener("click", () => onSelect(btn.dataset.source));
  });
}

export function renderDigestMeta(digest, viewMode) {
  const metaEl = document.getElementById("digest-meta");
  if (viewMode === "bookmarks" || !digest) {
    metaEl.classList.add("hidden");
    return;
  }

  const summarizerBadge =
    digest.summarizer_used === "gemini"
      ? "Gemini AI"
      : digest.summarizer_used === "keyword_fallback"
        ? "Keyword Fallback"
        : digest.summarizer_used;

  metaEl.innerHTML = `
    <span>Ngày bản tin: <strong>${escapeHtml(digest.date)}</strong></span>
    <span>Tóm tắt: <strong>${escapeHtml(summarizerBadge)}</strong> · ${digest.items?.length || 0} mục</span>
  `;
  metaEl.classList.remove("hidden");
}

export function renderFeed(items, bookmarkedIds, { emptyMessage, onToggleBookmark }) {
  const container = document.getElementById("feed-container");

  if (!items || items.length === 0) {
    container.innerHTML = `<div class="empty-state">${escapeHtml(emptyMessage)}</div>`;
    return;
  }

  container.innerHTML = items
    .map((item) => {
      const isSaved = bookmarkedIds.has(item.id);
      const starsText =
        item.stars_or_likes > 0
          ? `<span class="metric-badge">★ ${Number(item.stars_or_likes).toLocaleString("vi-VN")}</span>`
          : "";
      const bullets = (item.summary_vi || [])
        .map((line) => `<li>${escapeHtml(line)}</li>`)
        .join("");
      const tagsHtml = (item.tags || [])
        .slice(0, 4)
        .map((t) => `<span class="mini-tag">#${escapeHtml(t)}</span>`)
        .join("");

      return `
        <article class="digest-card" data-item-id="${escapeHtml(item.id)}">
          <div class="card-top">
            <div class="source-meta">
              <span class="source-tag">${escapeHtml(getSourceLabel(item.source))}</span>
              ${starsText}
            </div>
            <button class="bookmark-btn ${isSaved ? "saved" : ""}" data-bookmark-id="${escapeHtml(item.id)}" aria-label="Lưu mục yêu thích">
              ${isSaved ? "★ Đã lưu" : "☆ Lưu"}
            </button>
          </div>

          <h2 class="card-title">
            <a href="${escapeHtml(item.url)}" target="_blank" rel="noopener noreferrer">
              ${escapeHtml(item.title)}
            </a>
          </h2>

          <div class="badges-row">
            <span class="tech-badge ${getTypeBadgeClass(item.item_type)}">${escapeHtml(item.item_type)}</span>
            <span class="tech-badge badge-hw">⚙ ${escapeHtml(item.hardware_note || "Không rõ")}</span>
            <span class="tech-badge badge-license">⚖ ${escapeHtml(item.license || "Không rõ")}</span>
          </div>

          <ul class="summary-list">${bullets}</ul>

          <div class="why-box">
            <strong>Vì sao đáng quan tâm:</strong> ${escapeHtml(item.why_it_matters)}
          </div>

          <div class="card-footer">
            <div class="card-tags">${tagsHtml}</div>
            <a class="source-link-btn" href="${escapeHtml(item.url)}" target="_blank" rel="noopener noreferrer">
              Mở link gốc ↗
            </a>
          </div>
        </article>
      `;
    })
    .join("");

  container.querySelectorAll("[data-bookmark-id]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const id = btn.dataset.bookmarkId;
      const target = items.find((x) => x.id === id);
      if (target) onToggleBookmark(target);
    });
  });
}

export function updateBookmarkCount(count) {
  const el = document.getElementById("bookmark-count");
  if (el) el.textContent = String(count);
}

let toastTimer = null;
export function showToast(message) {
  const toast = document.getElementById("toast");
  toast.textContent = message;
  toast.classList.remove("hidden");
  if (toastTimer) clearTimeout(toastTimer);
  toastTimer = setTimeout(() => toast.classList.add("hidden"), 2600);
}
