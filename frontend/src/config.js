const rawEnvApiUrl = (process.env.REACT_APP_API_URL || "").trim().replace(/\/+$/, "");

export const API_BASE_URL =
  rawEnvApiUrl || (process.env.NODE_ENV === "production" ? "" : "http://127.0.0.1:8000");

export function buildApiUrl(path) {
  if (!API_BASE_URL) {
    throw new Error("Backend API URL is not configured (set REACT_APP_API_URL).");
  }
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  return `${API_BASE_URL}${normalizedPath}`;
}
