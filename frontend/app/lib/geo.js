"use client";

import { useCallback, useEffect, useState } from "react";

/** Lokasi pengguna. Tidak meminta izin otomatis kecuali izin sudah pernah diberikan. */
export function useLocation() {
  const [pos, setPos] = useState(null);
  const [status, setStatus] = useState("idle"); // idle | loading | granted | denied | unavailable

  const request = useCallback(() => {
    if (!("geolocation" in navigator)) {
      setStatus("unavailable");
      return;
    }
    setStatus("loading");
    navigator.geolocation.getCurrentPosition(
      (p) => {
        setPos({ lat: p.coords.latitude, lng: p.coords.longitude });
        setStatus("granted");
      },
      (err) => setStatus(err.code === 1 ? "denied" : "unavailable"),
      { enableHighAccuracy: false, timeout: 10000, maximumAge: 120000 }
    );
  }, []);

  useEffect(() => {
    if (!navigator.permissions?.query) return;
    navigator.permissions
      .query({ name: "geolocation" })
      .then((r) => {
        if (r.state === "granted") request();
        else if (r.state === "denied") setStatus("denied");
      })
      .catch(() => {});
  }, [request]);

  return { pos, status, request };
}

export function formatKm(km) {
  if (km == null) return null;
  if (km < 1) return { value: String(Math.max(10, Math.round((km * 1000) / 10) * 10)), unit: "m" };
  return { value: km.toFixed(1).replace(".", ","), unit: "km" };
}

export function formatRupiah(n) {
  if (n >= 1000) return `${Math.round(n / 1000)}rb`;
  return String(n);
}

export function priceLabel(w) {
  if (!w.harga_max) return "Harga belum diisi";
  return `Rp ${formatRupiah(w.harga_min)} sampai ${formatRupiah(w.harga_max)}`;
}
