"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import { api, ApiError } from "./api";

const AuthContext = createContext(null);
const KEY = "kopiku.session";

function load() {
  try {
    return JSON.parse(localStorage.getItem(KEY) || "null");
  } catch {
    return null;
  }
}
function save(s) {
  try {
    if (s) localStorage.setItem(KEY, JSON.stringify(s));
    else localStorage.removeItem(KEY);
  } catch {}
}

// Catatan keamanan: token disimpan di localStorage agar sederhana untuk tugas kuliah.
// Untuk produksi, pindahkan refresh token ke cookie httpOnly (lihat SRS 2.4).
export function AuthProvider({ children }) {
  const [session, setSession] = useState(null); // { access, refresh, user }
  const [favIds, setFavIds] = useState(() => new Set());
  const [ready, setReady] = useState(false);
  const sessionRef = useRef(null);
  sessionRef.current = session;

  const apply = useCallback((s) => {
    sessionRef.current = s;
    setSession(s);
    save(s);
  }, []);

  const logout = useCallback(() => {
    apply(null);
    setFavIds(new Set());
  }, [apply]);

  /** Panggil endpoint ber-auth; jika token kedaluwarsa, refresh sekali lalu ulangi. */
  const call = useCallback(
    async (path, opts = {}) => {
      const s = sessionRef.current;
      if (!s) throw new ApiError("Silakan masuk terlebih dahulu", 401);
      try {
        return await api(path, { ...opts, token: s.access });
      } catch (e) {
        if (e.status !== 401) throw e;
        try {
          const t = await api("/api/auth/refresh", { method: "POST", body: { refresh_token: s.refresh } });
          apply({ access: t.access_token, refresh: t.refresh_token, user: t.user });
          return await api(path, { ...opts, token: t.access_token });
        } catch (e2) {
          logout();
          throw e2;
        }
      }
    },
    [apply, logout]
  );

  // pulihkan sesi saat halaman dibuka
  useEffect(() => {
    const s = load();
    if (s) {
      sessionRef.current = s;
      setSession(s);
      call("/api/users/me/favorites/ids")
        .then((ids) => setFavIds(new Set(ids)))
        .catch(() => {})
        .finally(() => setReady(true));
    } else {
      setReady(true);
    }
  }, [call]);

  const finishLogin = useCallback(
    async (t) => {
      apply({ access: t.access_token, refresh: t.refresh_token, user: t.user });
      try {
        setFavIds(new Set(await api("/api/users/me/favorites/ids", { token: t.access_token })));
      } catch {}
      return t.user;
    },
    [apply]
  );

  const login = useCallback(
    async (email, password) => finishLogin(await api("/api/auth/login", { method: "POST", body: { email, password } })),
    [finishLogin]
  );
  const register = useCallback(
    async (data) => finishLogin(await api("/api/auth/register", { method: "POST", body: data })),
    [finishLogin]
  );

  /** Tambah/hapus favorit. Mengembalikan false jika belum login. */
  const toggleFav = useCallback(
    async (id) => {
      if (!sessionRef.current) return false;
      const has = favIds.has(id);
      setFavIds((prev) => {
        const next = new Set(prev);
        has ? next.delete(id) : next.add(id);
        return next;
      });
      try {
        await call(`/api/users/me/favorites/${id}`, { method: has ? "DELETE" : "PUT" });
      } catch {
        setFavIds((prev) => {
          const next = new Set(prev);
          has ? next.add(id) : next.delete(id);
          return next;
        });
      }
      return true;
    },
    [call, favIds]
  );

  const value = useMemo(
    () => ({ user: session?.user || null, ready, favIds, call, login, register, logout, toggleFav }),
    [session, ready, favIds, call, login, register, logout, toggleFav]
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export const useAuth = () => useContext(AuthContext);
