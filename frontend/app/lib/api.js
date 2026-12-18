/** Centralized backend API configuration.
 *
 *  The browser-facing base URL is controlled by `NEXT_PUBLIC_API_URL`
 *  (set it in `frontend/.env.local`). Example for network/Tailscale access:
 *
 *      NEXT_PUBLIC_API_URL=http://100.116.202.35:8000
 *
 *  If it is empty, the URL is auto-detected from the page hostname using
 *  `NEXT_PUBLIC_API_PORT` (default 8000):
 *    - localhost / 127.0.0.1  -> http://localhost:8000
 *    - http://<lan-ip>:3000   -> http://<lan-ip>:8000
 *
 *  When the page is opened on localhost, the local backend is used even if
 *  NEXT_PUBLIC_API_URL points at a network address, so local dev keeps working.
 *
 *  This file is used by both server and client components. Server-side
 *  rendering never issues these requests (data is fetched in `useEffect`),
 *  so the browser always resolves the correct, reachable URL.
 */

const DEFAULT_PORT = process.env.NEXT_PUBLIC_API_PORT || "8000";
const REQUEST_TIMEOUT_MS = Math.max(
  1000,
  Number(process.env.NEXT_PUBLIC_API_TIMEOUT_MS) || 15000
);
const ENV_API_URL = (process.env.NEXT_PUBLIC_API_URL || "").trim().replace(/\/+$/, "");

const LOOPBACK_HOSTS = ["localhost", "127.0.0.1", "::1", "[::1]"];

function isLoopback(hostname) {
  return LOOPBACK_HOSTS.includes(hostname);
}

function autoDetectBase() {
  if (typeof window === "undefined") {
    // SSR fallback. Client-side effects fetch data using the browser URL.
    return `http://127.0.0.1:${DEFAULT_PORT}`;
  }
  const { protocol, hostname } = window.location;
  if (isLoopback(hostname)) {
    return `${protocol}//localhost:${DEFAULT_PORT}`;
  }
  // Network devices reach the backend on the same host they used for the frontend.
  return `${protocol}//${hostname}:${DEFAULT_PORT}`;
}

function resolveApiBase() {
  const inBrowser = typeof window !== "undefined";
  const pageIsLoopback = inBrowser && isLoopback(window.location.hostname);

  if (!ENV_API_URL) return autoDetectBase();

  // Local development: always use the local backend so http://localhost:3000
  // keeps working even if the configured network/Tailscale address is down.
  if (pageIsLoopback) return autoDetectBase();

  // Safety net against a stale/mistaken `NEXT_PUBLIC_API_URL=http://localhost:8000`:
  // a browser opened from another device cannot reach *its own* localhost backend.
  if (inBrowser) {
    try {
      const env = new URL(ENV_API_URL);
      if (isLoopback(env.hostname)) {
        const port = env.port || DEFAULT_PORT;
        return `${window.location.protocol}//${window.location.hostname}:${port}`;
      }
    } catch {
      // Malformed env URL: fall back to auto-detection.
      return autoDetectBase();
    }
  }
  return ENV_API_URL;
}

export const API = resolveApiBase();

/** URL gambar: path relatif dari backend (/uploads/...) diberi alamat API; URL http(s) dipakai apa adanya. */
export function assetUrl(u) {
  if (!u) return null;
  return /^https?:\/\//.test(u) ? u : `${API}${u}`;
}

export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.status = status;
  }
}

function errorMessage(data, status) {
  const d = data?.detail;
  if (typeof d === "string") return d;
  if (Array.isArray(d) && d.length) {
    const first = d[0];
    const field = Array.isArray(first.loc) ? first.loc[first.loc.length - 1] : "";
    return field ? `${field}: ${first.msg}` : first.msg;
  }
  if (status === 0) return "Server tidak bisa dihubungi. Pastikan backend berjalan.";
  return `Terjadi kesalahan (${status})`;
}

/** Fetch JSON ke backend. `params` otomatis jadi query string (nilai kosong dilewati).
 *
 *  Requests always time out (default 15s) so a blocked/unreachable backend
 *  shows an error instead of leaving the UI stuck on "Memuat..." forever.
 *  Pass `timeout: 0` to disable the timeout for a specific call.
 */
export async function api(
  path,
  { method = "GET", body, token, params, signal, timeout = REQUEST_TIMEOUT_MS } = {}
) {
  const url = new URL(path, API);
  if (params) {
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== "" && v !== false)
        url.searchParams.set(k, String(v));
    });
  }
  const isForm = typeof FormData !== "undefined" && body instanceof FormData;

  const ctrl = new AbortController();
  let timedOut = false;
  let timer = null;
  if (timeout > 0) {
    timer = setTimeout(() => {
      timedOut = true;
      ctrl.abort();
    }, timeout);
  }
  const forwardAbort = () => ctrl.abort();
  if (signal) {
    if (signal.aborted) ctrl.abort();
    else signal.addEventListener("abort", forwardAbort, { once: true });
  }

  let res;
  try {
    res = await fetch(url, {
      method,
      signal: ctrl.signal,
      headers: {
        // FormData: biarkan browser mengisi Content-Type (beserta boundary)
        ...(body && !isForm ? { "Content-Type": "application/json" } : {}),
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: body ? (isForm ? body : JSON.stringify(body)) : undefined,
    });
  } catch (e) {
    if (e?.name === "AbortError") {
      if (timedOut) {
        throw new ApiError(
          `Server tidak merespons dalam ${Math.round(timeout / 1000)} detik (${API}). ` +
            "Periksa koneksi ke backend.",
          0
        );
      }
      throw e; // caller aborted (e.g. component unmounted / filter changed)
    }
    throw new ApiError(
      `Tidak bisa menghubungi server di ${API}. ` +
        "Pastikan backend berjalan dan dapat diakses dari perangkat ini.",
      0
    );
  } finally {
    if (timer) clearTimeout(timer);
    if (signal) signal.removeEventListener("abort", forwardAbort);
  }

  if (res.status === 204) return null;
  let data = null;
  try {
    data = await res.json();
  } catch {}
  if (!res.ok) throw new ApiError(errorMessage(data, res.status), res.status);
  return data;
}
