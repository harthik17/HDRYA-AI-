// Set this to your Render backend URL when deploying the frontend on Vercel,
// e.g. "https://your-service.onrender.com" (leave "" for same-origin or Live Server).
window.HRDAYA_BACKEND_URL = window.HRDAYA_BACKEND_URL || "";

window.getHrdayaApiBase = function getHrdayaApiBase() {
  const configured = String(window.HRDAYA_BACKEND_URL || "").trim().replace(/\/+$/, "");
  if (configured) {
    return configured.endsWith("/api") ? configured : `${configured}/api`;
  }
  if (location.port === "5500" || location.port === "5501") {
    const port = location.port === "5501" ? "5001" : "5000";
    return `${location.protocol}//${location.hostname}:${port}/api`;
  }
  return `${location.origin}/api`;
};
