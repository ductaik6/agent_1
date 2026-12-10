/**
 * AI Daily Radar — PWA Frontend Configuration
 * Sau khi chạy `python scripts/generate_vapid.py`, dán VAPID_PUBLIC_KEY vào bên dưới.
 */
export const APP_CONFIG = {
  appName: "AI Daily Radar",
  // Thay chuỗi rỗng bằng VAPID_PUBLIC_KEY (base64url 1 dòng) từ scripts/generate_vapid.py
  VAPID_PUBLIC_KEY: "BLwUzUnIicHvKYUoTdx8AajOtqtgVx8AU0l7IL3skH5bdyLJ5j6cjtyHnbq-3ssAPppelTOXGZzx1LOX-6kdPL4",
  dataPaths: {
    latest: "./data/latest.json",
    index: "./data/index.json",
    status: "./data/status.json",
    archivePrefix: "./data/archive/",
  },
  storageKeys: {
    bookmarks: "ai_daily_radar_bookmarks_v1",
  },
  sourceLabels: {
    all: "Tất cả",
    huggingface_models: "HF Models",
    huggingface_papers: "HF Papers",
    github: "GitHub",
    arxiv: "arXiv",
  },
};
