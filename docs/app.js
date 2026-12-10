/**
 * AI Daily Radar — PWA Application Logic
 * Quản lý fetch dữ liệu, lọc nguồn, archive, bookmarks (localStorage) và Web Push.
 */
import { APP_CONFIG } from "./config.js";
import {
  renderArchiveSelect,
  renderDigestMeta,
  renderFeed,
  renderSourceFilters,
  renderStatusHeader,
  showToast,
  updateBookmarkCount,
} from "./ui.js";

const state = {
  viewMode: "feed", // "feed" | "bookmarks"
  selectedArchive: "latest",
  selectedSource: "all",
  currentDigest: null,
  indexData: null,
  statusData: null,
  bookmarks: new Map(), // id -> DigestItem
  swRegistration: null,
};

function loadBookmarks() {
  try {
    const raw = localStorage.getItem(APP_CONFIG.storageKeys.bookmarks);
    if (!raw) return;
    const arr = JSON.parse(raw);
    if (Array.isArray(arr)) {
      arr.forEach((item) => {
        if (item && item.id) state.bookmarks.set(item.id, item);
      });
    }
  } catch (err) {
    console.warn("Could not read bookmarks from localStorage:", err);
  }
  updateBookmarkCount(state.bookmarks.size);
}

function saveBookmarks() {
  try {
    const arr = Array.from(state.bookmarks.values());
    localStorage.setItem(APP_CONFIG.storageKeys.bookmarks, JSON.stringify(arr));
  } catch (err) {
    console.warn("Could not save bookmarks:", err);
  }
  updateBookmarkCount(state.bookmarks.size);
}

function toggleBookmark(item) {
  if (state.bookmarks.has(item.id)) {
    state.bookmarks.delete(item.id);
    showToast("Đã bỏ khỏi danh sách yêu thích");
  } else {
    state.bookmarks.set(item.id, item);
    showToast("Đã lưu vào mục yêu thích");
  }
  saveBookmarks();
  renderCurrentView();
}

async function fetchJson(url) {
  const response = await fetch(url, { cache: "no-store" });
  if (!response.ok) {
    throw new Error(`HTTP ${response.status} khi tải ${url}`);
  }
  return response.json();
}

function getAvailableSources(items) {
  const seen = new Set();
  for (const item of items || []) {
    if (item.source) seen.add(item.source);
  }
  return Array.from(seen);
}

function renderCurrentView() {
  const isBookmarks = state.viewMode === "bookmarks";
  document.getElementById("archive-picker-wrap").classList.toggle("hidden", isBookmarks);

  const sourceItems = isBookmarks
    ? Array.from(state.bookmarks.values())
    : state.currentDigest?.items || [];

  const availableSources = getAvailableSources(sourceItems);
  if (state.selectedSource !== "all" && !availableSources.includes(state.selectedSource)) {
    state.selectedSource = "all";
  }

  renderSourceFilters(state.selectedSource, availableSources, (src) => {
    state.selectedSource = src;
    renderCurrentView();
  });

  renderDigestMeta(state.currentDigest, state.viewMode);

  const filtered =
    state.selectedSource === "all"
      ? sourceItems
      : sourceItems.filter((item) => item.source === state.selectedSource);

  const emptyMessage = isBookmarks
    ? "Bạn chưa lưu mục yêu thích nào. Bấm nút ☆ Lưu trên thẻ tin để đọc lại sau."
    : "Chưa có bản tin nào cho bộ lọc hiện tại.";

  renderFeed(filtered, new Set(state.bookmarks.keys()), {
    emptyMessage,
    onToggleBookmark: toggleBookmark,
  });
}

async function loadDigest(targetDate) {
  state.selectedArchive = targetDate;
  const path =
    targetDate === "latest"
      ? APP_CONFIG.dataPaths.latest
      : `${APP_CONFIG.dataPaths.archivePrefix}${targetDate}.json`;

  try {
    state.currentDigest = await fetchJson(path);
    state.selectedSource = "all";
    renderCurrentView();
  } catch (err) {
    console.warn("Could not load digest:", err);
    state.currentDigest = null;
    renderFeed([], new Set(state.bookmarks.keys()), {
      emptyMessage: "Chưa có dữ liệu bản tin. Hãy chạy Agent hoặc kiểm tra kết nối mạng.",
      onToggleBookmark: toggleBookmark,
    });
  }
}

async function initData() {
  const [statusRes, indexRes] = await Promise.allSettled([
    fetchJson(APP_CONFIG.dataPaths.status),
    fetchJson(APP_CONFIG.dataPaths.index),
  ]);

  if (statusRes.status === "fulfilled") {
    state.statusData = statusRes.value;
    renderStatusHeader(state.statusData);
  } else {
    renderStatusHeader(null);
  }

  if (indexRes.status === "fulfilled") {
    state.indexData = indexRes.value;
    renderArchiveSelect(state.indexData, "latest");
  }

  await loadDigest("latest");
}

function urlBase64ToUint8Array(base64String) {
  const padding = "=".repeat((4 - (base64String.length % 4)) % 4);
  const base64 = (base64String + padding).replaceAll("-", "+").replaceAll("_", "/");
  const rawData = atob(base64);
  const outputArray = new Uint8Array(rawData.length);
  for (let i = 0; i < rawData.length; ++i) {
    outputArray[i] = rawData.charCodeAt(i);
  }
  return outputArray;
}

function showPushFeedback(message, type = "") {
  const box = document.getElementById("push-feedback");
  box.textContent = message;
  box.className = `feedback-box ${type}`;
  box.classList.remove("hidden");
}

async function enableWebPush() {
  const publicKey = (APP_CONFIG.VAPID_PUBLIC_KEY || "").trim();
  if (!publicKey) {
    showPushFeedback(
      "Chưa cấu hình VAPID_PUBLIC_KEY trong docs/config.js. Hãy chạy python scripts/generate_vapid.py và dán khóa Public vào docs/config.js trước.",
      "error"
    );
    return;
  }

  if (!("serviceWorker" in navigator) || !("PushManager" in window)) {
    showPushFeedback(
      "Trình duyệt chưa hỗ trợ Web Push. Nếu bạn dùng iPhone (iOS), hãy bấm Chia sẻ -> Thêm vào Màn hình chính (Add to Home Screen) rồi mở app từ màn hình chính.",
      "error"
    );
    return;
  }

  try {
    const permission = await Notification.requestPermission();
    if (permission !== "granted") {
      showPushFeedback("Bạn chưa cấp quyền thông báo cho ứng dụng.", "error");
      return;
    }

    const registration = state.swRegistration || (await navigator.serviceWorker.ready);
    let subscription = await registration.pushManager.getSubscription();
    if (!subscription) {
      subscription = await registration.pushManager.subscribe({
        userVisibleOnly: true,
        applicationServerKey: urlBase64ToUint8Array(publicKey),
      });
    }

    const subJson = JSON.stringify(subscription.toJSON());
    const textarea = document.getElementById("subscription-json");
    textarea.value = subJson;
    document.getElementById("subscription-output-wrap").classList.remove("hidden");
    showPushFeedback(
      "Đăng ký thông báo thành công! Hãy bấm 'Copy 1 chạm' và dán vào GitHub Secret PUSH_SUBSCRIPTION_JSON.",
      "success"
    );
  } catch (err) {
    console.error("Web Push subscribe failed:", err);
    showPushFeedback(`Không thể đăng ký thông báo: ${err.message}`, "error");
  }
}

async function registerServiceWorker() {
  if (!("serviceWorker" in navigator)) return;
  try {
    state.swRegistration = await navigator.serviceWorker.register("./sw.js");
  } catch (err) {
    console.warn("Service Worker registration failed:", err);
  }
}

function bindEvents() {
  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".tab-btn").forEach((b) => {
        b.classList.remove("active");
        b.setAttribute("aria-selected", "false");
      });
      btn.classList.add("active");
      btn.setAttribute("aria-selected", "true");
      state.viewMode = btn.dataset.view;
      renderCurrentView();
    });
  });

  document.getElementById("archive-select").addEventListener("change", (e) => {
    loadDigest(e.target.value);
  });

  const modal = document.getElementById("settings-modal");
  document.getElementById("btn-open-settings").addEventListener("click", () => {
    modal.classList.remove("hidden");
  });
  document.getElementById("btn-close-settings").addEventListener("click", () => {
    modal.classList.add("hidden");
  });
  modal.addEventListener("click", (e) => {
    if (e.target === modal) modal.classList.add("hidden");
  });

  document.getElementById("btn-enable-push").addEventListener("click", enableWebPush);

  document.getElementById("btn-copy-subscription").addEventListener("click", async () => {
    const value = document.getElementById("subscription-json").value;
    if (!value) return;
    try {
      await navigator.clipboard.writeText(value);
      showToast("Đã copy PushSubscription JSON!");
    } catch {
      const textarea = document.getElementById("subscription-json");
      textarea.select();
      document.execCommand("copy");
      showToast("Đã copy PushSubscription JSON!");
    }
  });
}

document.addEventListener("DOMContentLoaded", async () => {
  loadBookmarks();
  bindEvents();
  await registerServiceWorker();
  await initData();
});
