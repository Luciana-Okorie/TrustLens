const BASE_URL = import.meta.env.VITE_API_BASE_URL || "/api";

function authHeaders(token) {
  return token ? { Authorization: `Bearer ${token}` } : {};
}

async function handle(res) {
  if (!res.ok) {
    let detail;
    try {
      detail = await res.json();
    } catch {
      detail = { error: res.statusText };
    }
    const err = new Error(detail.error?.formErrors?.join(", ") || detail.error || "Request failed");
    err.status = res.status;
    throw err;
  }
  return res.json();
}

export async function signup(email, password) {
  const res = await fetch(`${BASE_URL}/auth/signup`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
  return handle(res);
}

export async function login(email, password) {
  const res = await fetch(`${BASE_URL}/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
  return handle(res);
}

export async function createVerification(token, text) {
  const res = await fetch(`${BASE_URL}/verifications`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...authHeaders(token) },
    body: JSON.stringify({ text }),
  });
  return handle(res);
}

export async function getVerification(token, id) {
  const res = await fetch(`${BASE_URL}/verifications/${id}`, {
    headers: authHeaders(token),
  });
  return handle(res);
}

export async function getClaims(token, id) {
  const res = await fetch(`${BASE_URL}/verifications/${id}/claims`, {
    headers: authHeaders(token),
  });
  return handle(res);
}

export function streamProgress(token, id, { onProgress, onDone }) {
  // EventSource can't send auth headers, so pass the token as a query param
  // for the SSE connection specifically (fine for a short-lived dev token;
  // in production prefer a signed short-lived stream ticket instead).
  const url = `${BASE_URL}/verifications/${id}/stream?token=${encodeURIComponent(token)}`;
  const source = new EventSource(url);

  source.addEventListener("progress", (e) => onProgress?.(JSON.parse(e.data)));
  source.addEventListener("status", (e) => onProgress?.(JSON.parse(e.data)));
  source.addEventListener("done", (e) => {
    onDone?.(JSON.parse(e.data));
    source.close();
  });
  source.onerror = () => {
    // Fall back to polling if the SSE connection drops — handled by caller.
    source.close();
    onDone?.({ status: "unknown" });
  };

  return () => source.close();
}
