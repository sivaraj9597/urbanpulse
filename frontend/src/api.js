const KEY = "urbanpulse_token";
export const getToken = () => localStorage.getItem(KEY);
export const setToken = (t) => (t ? localStorage.setItem(KEY, t) : localStorage.removeItem(KEY));

// Flatten DRF error payloads ({field: [msgs]} or {detail}) into one readable string.
export function errorText(data) {
  if (!data) return "Something went wrong. Try again.";
  if (typeof data === "string") return data;
  if (data.detail) return data.detail;
  return Object.entries(data)
    .map(([k, v]) => `${k === "non_field_errors" ? "" : k + ": "}${[].concat(v).join(" ")}`)
    .join("  ");
}

export const LOGOUT_EVENT = "urbanpulse:logout";
const NO_TOKEN = ["/auth/login/", "/auth/register/"];

export async function api(path, { method = "GET", body, _retry = true } = {}) {
  const headers = {};
  const token = NO_TOKEN.includes(path) ? null : getToken();
  if (token) headers.Authorization = `Token ${token}`;
  let payload;
  if (body instanceof FormData) payload = body;
  else if (body) {
    headers["Content-Type"] = "application/json";
    payload = JSON.stringify(body);
  }
  let res;
  try {
    res = await fetch(`/api${path}`, { method, headers, body: payload });
  } catch {
    throw Object.assign(new Error("Cannot reach the server. Check your connection and try again."), { status: 0 });
  }
  const data = await res.json().catch(() => null);
  if (res.status === 401 && token) {
    // The stored token is no longer valid: sign out, and let public pages keep working anonymously.
    setToken(null);
    window.dispatchEvent(new Event(LOGOUT_EVENT));
    if (method === "GET" && _retry) return api(path, { method, body, _retry: false });
  }
  if (!res.ok) throw Object.assign(new Error(errorText(data)), { status: res.status, data });
  return data;
}
