import { assetUrl } from "../lib/api";

// Sampul tempat: foto asli jika ada, jika tidak pola tegel (ubin lantai warkop) dengan warna per tempat.
const TILES = [
  ["#1d5c55", "#e39b2d"],
  ["#2f4858", "#e8d9b5"],
  ["#7a2f2a", "#f0c987"],
  ["#3d6b4a", "#f2efe4"],
  ["#274c77", "#e9b44c"],
];

export function tileVars(id) {
  const [c1, c2] = TILES[(id ?? 0) % TILES.length];
  return { "--c1": c1, "--c2": c2 };
}

export default function Cover({ shop, className = "", children }) {
  const hasPhoto = Boolean(shop.foto_utama);
  const initial = shop.nama.replace(/^(warkop|kopi|kedai|cafe)\s+/i, "").trim().charAt(0).toUpperCase();
  return (
    <div
      className={`cover ${hasPhoto ? "" : "tegel"} ${className}`}
      style={hasPhoto ? { backgroundImage: `url(${assetUrl(shop.foto_utama)})` } : tileVars(shop.id)}
      role="img"
      aria-label={`Sampul ${shop.nama}`}
    >
      {!hasPhoto && <span className="cover-initial" aria-hidden="true">{initial}</span>}
      {children}
    </div>
  );
}
