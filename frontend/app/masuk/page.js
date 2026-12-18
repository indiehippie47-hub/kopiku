"use client";

import { Suspense, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { useAuth } from "../lib/auth";

function Form() {
  const { login, register } = useAuth();
  const router = useRouter();
  const params = useSearchParams();
  const next = params.get("next");
  const dest = next && next.startsWith("/") && !next.startsWith("//") ? next : "/";

  const [mode, setMode] = useState("masuk");
  const [form, setForm] = useState({ name: "", email: "", password: "", role: "user" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.value }));

  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      if (mode === "masuk") await login(form.email, form.password);
      else await register(form);
      router.replace(dest);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  const isLogin = mode === "masuk";
  return (
    <div className="page auth">
      <h1>{isLogin ? "Masuk ke KopiKu" : "Buat akun"}</h1>
      <p className="hint">Simpan favorit dan tulis ulasan untuk warkop yang pernah Anda kunjungi.</p>
      <div className="segmented" style={{ marginTop: 16 }} role="group" aria-label="Pilih tindakan">
        <button aria-pressed={isLogin} onClick={() => setMode("masuk")}>Masuk</button>
        <button aria-pressed={!isLogin} onClick={() => setMode("daftar")}>Daftar</button>
      </div>
      <form className="panel form-grid" onSubmit={submit}>
        {!isLogin && (
          <div className="field">
            <label htmlFor="name">Nama</label>
            <input id="name" value={form.name} onChange={set("name")} minLength={2} maxLength={80} required autoComplete="name" />
          </div>
        )}
        <div className="field">
          <label htmlFor="email">Email</label>
          <input id="email" type="email" value={form.email} onChange={set("email")} required autoComplete="email" />
        </div>
        <div className="field">
          <label htmlFor="password">Kata sandi</label>
          <input
            id="password" type="password" value={form.password} onChange={set("password")}
            minLength={isLogin ? 1 : 8} required autoComplete={isLogin ? "current-password" : "new-password"}
          />
          {!isLogin && <p className="hint">Minimal 8 karakter.</p>}
        </div>
        {!isLogin && (
          <div className="field">
            <label htmlFor="role">Saya mendaftar sebagai</label>
            <select id="role" value={form.role} onChange={set("role")}>
              <option value="user">Pengunjung</option>
              <option value="merchant">Pemilik warkop</option>
            </select>
          </div>
        )}
        {error && <div className="error-box" role="alert">{error}</div>}
        <button className="btn block" disabled={busy}>{busy ? "Memproses..." : isLogin ? "Masuk" : "Daftar"}</button>
      </form>
    </div>
  );
}

export default function Masuk() {
  return (
    <Suspense fallback={<div className="page" />}>
      <Form />
    </Suspense>
  );
}
