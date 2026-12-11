/**
 * KisanAI — API Client
 */

// Without a configured URL, use port 8000 on whatever host served the page, so a phone
// opening http://<pc-ip>:3000 reaches the API on the same PC instead of itself.
const API_BASE =
  process.env.NEXT_PUBLIC_API_URL ||
  (typeof window !== "undefined"
    ? `${window.location.protocol}//${window.location.hostname}:8000/api/v1`
    : "http://localhost:8000/api/v1");

// The crops the v1 model was trained on. Other crops in the database are hidden.
export const V1_CROPS = ["Rice", "Wheat", "Potato"];

/** status 0 means the server could not be reached at all. */
export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.status = status;
  }
}

class ApiClient {
  async request(endpoint, options = {}) {
    const config = { ...options, headers: { ...options.headers } };
    const token = getToken();
    if (token) config.headers.Authorization = `Bearer ${token}`;
    const demoKey = getDemoKey();
    if (demoKey) config.headers["X-Demo-Key"] = demoKey;
    // FormData sets its own Content-Type with the boundary.
    // Only JSON bodies get the header: a GET without it needs no CORS preflight.
    if (options.body && !(options.body instanceof FormData)) {
      config.headers["Content-Type"] = "application/json";
    }

    let response;
    try {
      response = await fetch(`${API_BASE}${endpoint}`, config);
    } catch {
      throw new ApiError("Cannot reach the server.", 0);
    }
    if (!response.ok) {
      const error = await response.json().catch(() => ({}));
      const detail = typeof error.detail === "string" ? error.detail : `Request failed (${response.status}).`;
      // The demo password changed while this page was open: ask for it again.
      if (detail === "demo_locked" && endpoint !== "/demo-check") {
        setDemoKey(null);
        window.location.reload();
      }
      throw new ApiError(detail, response.status);
    }
    return response.json();
  }

  diagnose(formData) {
    return this.request("/diagnose", { method: "POST", body: formData });
  }

  getDiagnosis(diagnosisId) {
    return this.request(`/diagnoses/${encodeURIComponent(diagnosisId)}`);
  }

  submitFeedback(data) {
    return this.request("/feedback", { method: "POST", body: JSON.stringify(data) });
  }

  register(data) {
    return this.request("/auth/register", { method: "POST", body: JSON.stringify(data) });
  }

  login(phone, pin) {
    return this.request("/auth/login", { method: "POST", body: JSON.stringify({ phone, pin }) });
  }

  logout() {
    return this.request("/auth/logout", { method: "POST" });
  }

  getMe() {
    return this.request("/me");
  }

  updateMe(data) {
    return this.request("/me", { method: "PUT", body: JSON.stringify(data) });
  }

  getSummary() {
    return this.request("/me/summary");
  }

  getHistory(deviceId, page = 1, perPage = 20) {
    const params = new URLSearchParams({ device_id: deviceId, page, per_page: perPage });
    return this.request(`/history?${params}`);
  }

  getDistricts() {
    return this.request("/districts");
  }

  getCrops() {
    return this.request("/crops");
  }

  getDiseases() {
    return this.request("/diseases");
  }

  demoCheck() {
    return this.request("/demo-check");
  }
}

const api = new ApiClient();
export default api;

/** Sign-in token from /auth/login or /auth/register, kept until sign out. */
export function getToken() {
  return typeof window !== "undefined" ? localStorage.getItem("kisanai_token") : null;
}

export function setToken(token) {
  if (token) localStorage.setItem("kisanai_token", token);
  else localStorage.removeItem("kisanai_token");
}

/** Shared demo password, asked for by DemoGate when the server has one set. */
export function getDemoKey() {
  return typeof window !== "undefined" ? localStorage.getItem("kisanai_demo_key") : null;
}

export function setDemoKey(key) {
  if (key) localStorage.setItem("kisanai_demo_key", key);
  else localStorage.removeItem("kisanai_demo_key");
}

/** Anonymous id kept in this browser so history can be listed without an account. */
export function getDeviceId() {
  let id = localStorage.getItem("kisanai_device_id");
  if (!id) {
    // getRandomValues, not randomUUID: the latter is missing on plain http, e.g. a phone on the LAN.
    id = Array.from(crypto.getRandomValues(new Uint8Array(16)), (b) => b.toString(16).padStart(2, "0")).join("");
    localStorage.setItem("kisanai_device_id", id);
  }
  return id;
}
