"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect } from "react";
import { API } from "../lib/api";
import { useAuth } from "../lib/auth";
import { Logout } from "../components/Icons";

const ROLE = { user: "Pengunjung", merchant: "Pemilik warkop", admin: "Admin", super_admin: "Super Admin" };

export default function Profil() {
  const { user, ready, logout } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (ready && !user) router.replace("/masuk?next=/profil");
  }, [ready, user, router]);

  if (!user) return <div className="page" />;

  return (
    <div className="page auth">
      <h1>{user.name}</h1>
      <p className="hint">{user.email}</p>
      <section className="panel">
        <dl className="facts" style={{ margin: 0 }}>
          <div className="fact"><dt>Peran</dt><dd>{ROLE[user.role] || user.role}</dd></div>
          <div className="fact"><dt>Bergabung</dt><dd>{new Date(user.created_at).toLocaleDateString("id-ID", { day: "numeric", month: "long", year: "numeric" })}</dd></div>
        </dl>
      </section>
      {user.role !== "user" && (
        <Link className="btn block amber" href="/kelola" style={{ marginBottom: 12 }}>Kelola tempat, menu, dan reservasi</Link>
      )}
      {(user.role === "admin" || user.role === "super_admin") && (
        <div style={{ marginBottom: 16 }}>
          <Link className="btn block primary" href="/admin" style={{ marginBottom: 8 }}>
            🛡️ Dashboard Admin
          </Link>
          <p className="notice" style={{ marginBottom: 0 }}>
            Verifikasi tempat, kelola klaim, dan moderasi lewat{" "}
            <Link href={`${API}/docs`} style={{ textDecoration: "underline" }}>API docs</Link> atau dashboard di atas.
          </p>
        </div>
      )}
      <button className="btn block ghost" onClick={() => { logout(); router.replace("/"); }}>
        <Logout width={18} height={18} /> Keluar
      </button>
    </div>
  );
}
