"use client";

import { useRouter } from "next/navigation";
import { useAuth } from "../lib/auth";
import { Heart } from "./Icons";

export default function FavButton({ id, className = "" }) {
  const { favIds, toggleFav, user } = useAuth();
  const router = useRouter();
  const on = favIds.has(id);

  async function onClick(e) {
    e.preventDefault();
    e.stopPropagation();
    if (!user) {
      router.push(`/masuk?next=${encodeURIComponent(window.location.pathname)}`);
      return;
    }
    toggleFav(id);
  }

  return (
    <button
      type="button"
      className={`fav ${on ? "on" : ""} ${className}`}
      aria-pressed={on}
      aria-label={on ? "Hapus dari favorit" : "Simpan ke favorit"}
      onClick={onClick}
    >
      <Heart width={18} height={18} />
    </button>
  );
}
