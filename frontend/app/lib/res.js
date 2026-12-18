export const STATUS = {
  pending: ["Menunggu konfirmasi", "wait"],
  confirmed: ["Dikonfirmasi", "ok"],
  rejected: ["Ditolak", "no"],
  cancelled: ["Dibatalkan", "no"],
};

export const fmtTgl = (iso) =>
  new Date(iso + "T00:00:00").toLocaleDateString("id-ID", { weekday: "long", day: "numeric", month: "long", year: "numeric" });
