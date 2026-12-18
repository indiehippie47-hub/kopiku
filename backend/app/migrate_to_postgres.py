"""Salin seluruh data dari SQLite (kopiku.db) ke PostgreSQL.

Pemakaian (dari folder `backend/`):

    # 1. Isi DATABASE_URL PostgreSQL di backend/.env (lihat .env.example)
    # 2. Pasang dependency: pip install -r requirements.txt
    # 3. Salin data:
    python -m app.migrate_to_postgres --truncate

Yang dilakukan skrip:
1. Membuat tabel + tipe ENUM di PostgreSQL jika belum ada.
2. Menyalin semua baris dengan urutan aman terhadap foreign key.
3. Menyelaraskan sequence id supaya INSERT berikutnya tidak bentrok.

Tanpa `--truncate`, skrip berhenti bila tabel tujuan sudah berisi data.
Gunakan `--dry-run` untuk mencoba tanpa menyimpan perubahan.
"""
from __future__ import annotations

import argparse
import sys
from datetime import date, datetime
from pathlib import Path

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Enum as SAEnum,
    Integer,
    MetaData,
    create_engine,
    func,
    select,
    text,
)
from sqlalchemy.engine import Connection, Engine

from . import config
from . import models  # noqa: F401  (mendaftarkan semua tabel ke Base.metadata)
from .database import Base
from .migrate import ensure_columns

# Induk → anak (aman terhadap foreign key).
TABLE_ORDER = [
    "users",
    "facilities",
    "warkop",
    "warkop_facilities",
    "warkop_photos",
    "menu_images",
    "reviews",
    "review_photos",
    "review_reports",
    "favorites",
    "reservations",
]

BATCH_SIZE = 500


class _RollbackDryRun(Exception):
    """Dipakai untuk membatalkan transaksi saat --dry-run."""


def _coerce(column, value):
    """Ubah nilai hasil baca SQLite ke tipe yang diharapkan kolom PostgreSQL."""
    if value is None:
        return None

    col_type = column.type

    if isinstance(col_type, Boolean) and not isinstance(value, bool):
        return bool(value)

    if isinstance(col_type, SAEnum) and getattr(col_type, "enum_class", None) and isinstance(value, str):
        enum_cls = col_type.enum_class
        try:
            return enum_cls(value)
        except ValueError:
            return enum_cls[value]

    if isinstance(col_type, DateTime) and isinstance(value, str):
        return datetime.fromisoformat(value)

    if isinstance(col_type, Date) and isinstance(value, str):
        return date.fromisoformat(value)

    return value


def _reset_sequences(conn: Connection, table_names: list[str]) -> None:
    """Samakan sequence SERIAL/IDENTITY dengan MAX(id) setelah salin data."""
    prep = conn.dialect.identifier_preparer
    for name in table_names:
        table = Base.metadata.tables[name]
        if len(table.primary_key.columns) != 1:
            continue

        column = next(iter(table.primary_key.columns))
        if not isinstance(column.type, Integer):
            continue

        sequence = conn.execute(
            text("SELECT pg_get_serial_sequence(:table_name, :column_name)"),
            {"table_name": name, "column_name": column.name},
        ).scalar()
        if not sequence:
            continue

        quoted_table = prep.quote(name)
        quoted_column = prep.quote(column.name)
        conn.execute(
            text(
                f"SELECT setval("
                f"CAST(:seq AS regclass), "
                f"COALESCE((SELECT MAX({quoted_column}) FROM {quoted_table}), 1), "
                f"(SELECT MAX({quoted_column}) FROM {quoted_table}) IS NOT NULL"
                f")"
            ),
            {"seq": sequence},
        )


def _counts(conn: Connection, metadata) -> dict[str, int]:
    return {
        name: conn.execute(select(func.count()).select_from(metadata.tables[name])).scalar_one()
        for name in TABLE_ORDER
        if name in metadata.tables
    }


def _copy(
    source_conn: Connection,
    target_engine: Engine,
    source_metadata: MetaData,
    *,
    truncate: bool,
    dry_run: bool,
) -> dict[str, int]:
    copied: dict[str, int] = {}

    with target_engine.begin() as target_conn:
        if truncate:
            quoted = ", ".join(target_conn.dialect.identifier_preparer.quote(t) for t in TABLE_ORDER)
            target_conn.execute(text(f"TRUNCATE TABLE {quoted} RESTART IDENTITY CASCADE"))

        for name in TABLE_ORDER:
            source_table = source_metadata.tables[name]
            target_table = Base.metadata.tables[name]

            columns = [c.name for c in source_table.columns if c.name in target_table.c]
            if not columns:
                continue

            rows = source_conn.execute(
                select(*[source_table.c[c] for c in columns])
            ).mappings().all()
            if not rows:
                copied[name] = 0
                continue

            payload = [
                {c: _coerce(target_table.c[c], row[c]) for c in columns}
                for row in rows
            ]
            for start in range(0, len(payload), BATCH_SIZE):
                target_conn.execute(target_table.insert(), payload[start:start + BATCH_SIZE])
            copied[name] = len(payload)

        _reset_sequences(target_conn, TABLE_ORDER)

        if dry_run:
            raise _RollbackDryRun

    return copied


def main(argv: list[str] | None = None) -> int:
    default_source = Path(__file__).resolve().parents[1] / "kopiku.db"

    parser = argparse.ArgumentParser(
        description="Salin data SQLite KopiKu ke PostgreSQL.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("--source", default=str(default_source), help="File SQLite sumber")
    parser.add_argument("--target", default=config.DATABASE_URL, help="URL PostgreSQL tujuan")
    parser.add_argument("--truncate", action="store_true", help="Kosongkan tabel tujuan dulu")
    parser.add_argument("--dry-run", action="store_true", help="Coba tanpa menyimpan perubahan")
    args = parser.parse_args(argv)

    source_path = Path(args.source).resolve()
    if not source_path.exists():
        print(f"ERROR: file SQLite tidak ditemukan: {source_path}", file=sys.stderr)
        return 1

    target_url = config.normalize_database_url(args.target)
    if not target_url.startswith("postgresql"):
        print(
            "ERROR: tujuan harus PostgreSQL. Set DATABASE_URL di backend/.env atau pakai --target.\n"
            f"       Nilai sekarang: {target_url}",
            file=sys.stderr,
        )
        return 1

    source_engine = create_engine(f"sqlite:///{source_path.as_posix()}")
    target_engine = create_engine(
        target_url,
        pool_pre_ping=True,
        connect_args={"options": "-c timezone=UTC"},
    )

    # Skema tujuan: tabel + tipe ENUM + kolom baru (jika database lama).
    try:
        Base.metadata.create_all(target_engine)
        ensure_columns(target_engine)
    except Exception as exc:  # koneksi/izin/skema
        print(f"ERROR: gagal menyiapkan skema PostgreSQL: {exc}", file=sys.stderr)
        return 1

    source_metadata = MetaData()
    source_metadata.reflect(bind=source_engine)
    missing = [t for t in TABLE_ORDER if t not in source_metadata.tables]
    if missing:
        print(f"ERROR: tabel berikut tidak ada di SQLite: {', '.join(missing)}", file=sys.stderr)
        return 1

    with source_engine.connect() as source_conn:
        source_counts = _counts(source_conn, source_metadata)

        with target_engine.connect() as target_conn:
            target_counts = _counts(target_conn, Base.metadata)

        if not args.truncate:
            nonempty = {t: n for t, n in target_counts.items() if n}
            if nonempty:
                detail = ", ".join(f"{t}={n}" for t, n in nonempty.items())
                print(
                    "ERROR: tabel tujuan sudah berisi data "
                    f"({detail}).\n"
                    "       Tambahkan --truncate untuk mengosongkan dulu "
                    "(RESTART IDENTITY CASCADE).",
                    file=sys.stderr,
                )
                return 1

        print(f"Sumber : {source_path}")
        print(f"Tujuan : {target_url}")
        for name in TABLE_ORDER:
            print(f"  {name:<20} {source_counts.get(name, 0):>6} baris")
        print()

        try:
            copied = _copy(
                source_conn,
                target_engine,
                source_metadata,
                truncate=args.truncate,
                dry_run=args.dry_run,
            )
        except _RollbackDryRun:
            print("Dry run selesai — tidak ada perubahan yang disimpan.")
            return 0
        except Exception as exc:
            print(f"ERROR: penyalinan gagal, transaksi dibatalkan: {exc}", file=sys.stderr)
            return 1

    with target_engine.connect() as target_conn:
        final_counts = _counts(target_conn, Base.metadata)

    ok = True
    print("Hasil:")
    for name in TABLE_ORDER:
        expected = source_counts.get(name, 0)
        actual = final_counts.get(name, copied.get(name, 0))
        status = "OK" if expected == actual else "BEDA"
        if expected != actual:
            ok = False
        print(f"  {name:<20} {actual:>6} baris  [{status}]")

    if not ok:
        print("\nERROR: jumlah baris tidak cocok. Periksa pesan di atas.", file=sys.stderr)
        return 1

    print("\nMigrasi selesai. Jalankan backend dengan DATABASE_URL PostgreSQL di backend/.env.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
