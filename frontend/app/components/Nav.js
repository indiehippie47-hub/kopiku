"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useAuth } from "../lib/auth";
import { Calendar, Home, MapIcon, Heart, User, Store } from "./Icons";

const items = [
  { href: "/", label: "Beranda", Icon: Home },
  { href: "/peta", label: "Peta", Icon: MapIcon },
  { href: "/favorit", label: "Favorit", Icon: Heart },
  { href: "/reservasi", label: "Reservasi", Icon: Calendar },
];

function Mark() {
  // gelas kopi khas warkop Aceh
  return (
    <svg viewBox="0 0 32 32" width="28" height="28" aria-hidden="true">
      <path d="M7 6h18l-2 19a3 3 0 01-3 2.700h-8A3 3 0 019 25z" fill="currentColor" />
      <path d="M8.400 12h15.200l-.5 5H8.900z" fill="#e39b2d" />
    </svg>
  );
}

export default function Nav() {
  const path = usePathname();
  const { user } = useAuth();
  const account = { href: user ? "/profil" : "/masuk", label: user ? "Akun" : "Masuk", Icon: User };
  // Pemilik warkop (merchant) dan admin punya pintu langsung ke dashboard tempat.
  const manage = user && user.role !== "user" ? [{ href: "/kelola", label: "Kelola", Icon: Store }] : [];
  const all = [...items, ...manage, account];
  const isActive = (href) =>
    href === "/" ? path === "/" || path.startsWith("/kopi") : path.startsWith(href) || (href === "/masuk" && path === "/masuk");

  return (
    <>
      <header className="topbar">
        <Link href="/" className="brand" aria-label="KopiKu, ke beranda">
          <Mark />
          <span>KopiKu</span>
        </Link>
        <nav className="topnav" aria-label="Navigasi utama">
          {all.map(({ href, label }) => (
            <Link key={href} href={href} className={isActive(href) ? "active" : ""} aria-current={isActive(href) ? "page" : undefined}>
              {label}
            </Link>
          ))}
        </nav>
      </header>
      <nav className="bottomnav" style={{ gridTemplateColumns: `repeat(${all.length}, 1fr)` }} aria-label="Navigasi utama">
        {all.map(({ href, label, Icon }) => (
          <Link key={href} href={href} className={isActive(href) ? "active" : ""} aria-current={isActive(href) ? "page" : undefined}>
            <Icon width={22} height={22} />
            <span>{label}</span>
          </Link>
        ))}
      </nav>
    </>
  );
}
