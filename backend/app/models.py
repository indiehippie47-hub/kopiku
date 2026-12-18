"""Model database, mengikuti skema di SRS bagian 5 (dengan beberapa tambahan)."""
import enum
from datetime import date, datetime, timezone

from sqlalchemy import (
    BigInteger, Boolean, Column, Date, DateTime, Enum, Float, ForeignKey, Index, Integer, String,
    Table, Text, UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import expression

from .database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Role(str, enum.Enum):
    user = "user"
    merchant = "merchant"
    admin = "admin"
    super_admin = "super_admin"


class VerifStatus(str, enum.Enum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"


class ReportStatus(str, enum.Enum):
    open = "open"
    resolved = "resolved"
    dismissed = "dismissed"


class ResStatus(str, enum.Enum):
    pending = "pending"
    confirmed = "confirmed"
    rejected = "rejected"
    cancelled = "cancelled"


class OsmImportStatus(str, enum.Enum):
    """Status impor OSM ke database KopiKu."""
    pending = "pending"
    imported = "imported"
    updated = "updated"
    duplicate = "duplicate"
    skipped = "skipped"
    failed = "failed"


warkop_facilities = Table(
    "warkop_facilities",
    Base.metadata,
    Column("warkop_id", ForeignKey("warkop.id", ondelete="CASCADE"), primary_key=True),
    Column("facility_id", ForeignKey("facilities.id", ondelete="CASCADE"), primary_key=True),
)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(100))
    role: Mapped[Role] = mapped_column(Enum(Role), default=Role.user)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Facility(Base):
    __tablename__ = "facilities"

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(40), unique=True, index=True)
    nama: Mapped[str] = mapped_column(String(60))


class Warkop(Base):
    __tablename__ = "warkop"
    __table_args__ = (
        Index("ix_warkop_lat_lng", "latitude", "longitude"),
        Index("ix_warkop_status_rating", "status_verifikasi", "rating_avg"),
        # Satu tempat OSM hanya boleh diimpor sekali (NULL berulang tetap boleh).
        Index("ix_warkop_osm", "osm_type", "osm_id", unique=True),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    nama: Mapped[str] = mapped_column(String(120), index=True)
    deskripsi: Mapped[str] = mapped_column(Text, default="")
    kota: Mapped[str] = mapped_column(String(60), index=True)  # Banda Aceh / Aceh Besar
    area: Mapped[str] = mapped_column(String(80), default="")  # kecamatan / kawasan
    alamat: Mapped[str] = mapped_column(String(255))
    latitude: Mapped[float] = mapped_column(Float)
    longitude: Mapped[float] = mapped_column(Float)
    jam_buka: Mapped[str] = mapped_column(String(5), default="08:00")  # HH:MM (WIB)
    jam_tutup: Mapped[str] = mapped_column(String(5), default="22:00")
    buka_24_jam: Mapped[bool] = mapped_column(Boolean, default=False)
    harga_min: Mapped[int] = mapped_column(Integer, default=0)
    harga_max: Mapped[int] = mapped_column(Integer, default=0)
    telepon: Mapped[str | None] = mapped_column(String(30), nullable=True)
    tag: Mapped[str | None] = mapped_column(String(40), nullable=True)
    foto_utama: Mapped[str | None] = mapped_column(String(500), nullable=True)
    website: Mapped[str | None] = mapped_column(String(500), nullable=True)
    # Asal data: "manual" (diisi pengguna/merchant) atau "osm" (impor OpenStreetMap).
    sumber: Mapped[str] = mapped_column(String(20), default="manual", server_default="manual")
    osm_type: Mapped[str | None] = mapped_column(String(20), nullable=True)
    osm_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    status_verifikasi: Mapped[VerifStatus] = mapped_column(Enum(VerifStatus), default=VerifStatus.pending)
    data_terverifikasi: Mapped[bool] = mapped_column(Boolean, default=False)
    rating_avg: Mapped[float] = mapped_column(Float, default=0.0)  # dihitung otomatis (F-20)
    rating_count: Mapped[int] = mapped_column(Integer, default=0)
    views: Mapped[int] = mapped_column(Integer, default=0)
    # Reservasi meja: jumlah_meja = berapa meja yang bisa dipesan pada waktu yang sama
    terima_reservasi: Mapped[bool] = mapped_column(Boolean, default=False, server_default=expression.false())
    jumlah_meja: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    fasilitas: Mapped[list[Facility]] = relationship(secondary=warkop_facilities, lazy="selectin")
    photos: Mapped[list["WarkopPhoto"]] = relationship(
        back_populates="warkop", cascade="all, delete-orphan", order_by="WarkopPhoto.id"
    )
    menu_images: Mapped[list["MenuImage"]] = relationship(
        cascade="all, delete-orphan", order_by="MenuImage.id"
    )


class WarkopPhoto(Base):
    __tablename__ = "warkop_photos"

    id: Mapped[int] = mapped_column(primary_key=True)
    warkop_id: Mapped[int] = mapped_column(ForeignKey("warkop.id", ondelete="CASCADE"), index=True)
    url: Mapped[str] = mapped_column(String(500))

    warkop: Mapped[Warkop] = relationship(back_populates="photos")


class Review(Base):
    __tablename__ = "reviews"
    __table_args__ = (UniqueConstraint("warkop_id", "user_id", name="uq_review_user_warkop"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    warkop_id: Mapped[int] = mapped_column(ForeignKey("warkop.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    rating: Mapped[int] = mapped_column(Integer)
    komentar: Mapped[str] = mapped_column(Text, default="")
    balasan: Mapped[str | None] = mapped_column(Text, nullable=True)
    balasan_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    is_hidden: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    user: Mapped[User] = relationship(lazy="joined")
    photos: Mapped[list["ReviewPhoto"]] = relationship(cascade="all, delete-orphan", lazy="selectin")


class ReviewPhoto(Base):
    __tablename__ = "review_photos"

    id: Mapped[int] = mapped_column(primary_key=True)
    review_id: Mapped[int] = mapped_column(ForeignKey("reviews.id", ondelete="CASCADE"), index=True)
    url_foto: Mapped[str] = mapped_column(String(500))


class ReviewReport(Base):
    __tablename__ = "review_reports"
    __table_args__ = (UniqueConstraint("review_id", "user_id", name="uq_report_user_review"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    review_id: Mapped[int] = mapped_column(ForeignKey("reviews.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    alasan: Mapped[str] = mapped_column(String(300))
    status: Mapped[ReportStatus] = mapped_column(Enum(ReportStatus), default=ReportStatus.open)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Favorite(Base):
    __tablename__ = "favorites"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    warkop_id: Mapped[int] = mapped_column(ForeignKey("warkop.id", ondelete="CASCADE"), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class MenuImage(Base):
    """Foto menu/daftar harga yang diunggah pemilik."""

    __tablename__ = "menu_images"

    id: Mapped[int] = mapped_column(primary_key=True)
    warkop_id: Mapped[int] = mapped_column(ForeignKey("warkop.id", ondelete="CASCADE"), index=True)
    url: Mapped[str] = mapped_column(String(500))
    caption: Mapped[str] = mapped_column(String(100), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Reservation(Base):
    __tablename__ = "reservations"
    __table_args__ = (Index("ix_res_warkop_tanggal", "warkop_id", "tanggal"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    warkop_id: Mapped[int] = mapped_column(ForeignKey("warkop.id", ondelete="CASCADE"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    tanggal: Mapped[date] = mapped_column(Date)
    jam: Mapped[str] = mapped_column(String(5))  # HH:MM (WIB)
    jumlah_orang: Mapped[int] = mapped_column(Integer)
    catatan: Mapped[str] = mapped_column(String(300), default="")
    status: Mapped[ResStatus] = mapped_column(Enum(ResStatus), default=ResStatus.pending)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    warkop: Mapped[Warkop] = relationship(lazy="joined")
    user: Mapped[User] = relationship(lazy="joined")


class OsmImportLog(Base):
    """Log impor/sinkronisasi data dari OpenStreetMap."""

    __tablename__ = "osm_import_log"
    __table_args__ = (
        Index("ix_osm_import_log_osm", "osm_type", "osm_id"),
        Index("ix_osm_import_log_status", "status"),
        Index("ix_osm_import_log_created", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    osm_type: Mapped[str] = mapped_column(String(20), index=True)
    osm_id: Mapped[int] = mapped_column(BigInteger, index=True)
    nama: Mapped[str] = mapped_column(String(120))
    latitude: Mapped[float] = mapped_column(Float)
    longitude: Mapped[float] = mapped_column(Float)
    status: Mapped[OsmImportStatus] = mapped_column(Enum(OsmImportStatus), default=OsmImportStatus.pending)
    warkop_id: Mapped[int | None] = mapped_column(ForeignKey("warkop.id", ondelete="SET NULL"), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    retry_count: Mapped[int] = mapped_column(Integer, default=0)
    last_retry_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    warkop: Mapped[Warkop | None] = relationship(lazy="joined")


class OwnershipClaimStatus(str, enum.Enum):
    """Status klaim kepemilikan warkop."""
    pending = "pending"
    under_review = "under_review"
    approved = "approved"
    rejected = "rejected"
    cancelled = "cancelled"
    disputed = "disputed"


class OwnershipClaim(Base):
    """Klaim kepemilikan warkop oleh merchant."""

    __tablename__ = "ownership_claims"
    __table_args__ = (
        Index("ix_ownership_claims_warkop", "warkop_id"),
        Index("ix_ownership_claims_user", "user_id"),
        Index("ix_ownership_claims_status", "status"),
        UniqueConstraint("warkop_id", "user_id", name="uq_claim_warkop_user_pending"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    warkop_id: Mapped[int] = mapped_column(ForeignKey("warkop.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    status: Mapped[OwnershipClaimStatus] = mapped_column(Enum(OwnershipClaimStatus), default=OwnershipClaimStatus.pending)
    
    # Informasi pendukung
    nama_lengkap: Mapped[str] = mapped_column(String(120))
    nomor_telepon: Mapped[str] = mapped_column(String(30))
    alamat_bisnis: Mapped[str] = mapped_column(String(255))
    hubungan_bisnis: Mapped[str] = mapped_column(String(100))  # pemilik, manajer, franchisee, dll
    bukti_kepemilikan: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON array of file URLs
    catatan_tambahan: Mapped[str | None] = mapped_column(Text, nullable=True)
    
    # Review info
    reviewed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    alasan_penolakan: Mapped[str | None] = mapped_column(Text, nullable=True)
    catatan_admin: Mapped[str | None] = mapped_column(Text, nullable=True)
    
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    warkop: Mapped[Warkop] = relationship(lazy="joined")
    user: Mapped[User] = relationship(foreign_keys=[user_id], lazy="joined")
    reviewer: Mapped[User | None] = relationship(foreign_keys=[reviewed_by], lazy="joined")


class OwnershipHistory(Base):
    """Riwayat perpindahan kepemilikan warkop."""

    __tablename__ = "ownership_history"

    id: Mapped[int] = mapped_column(primary_key=True)
    warkop_id: Mapped[int] = mapped_column(ForeignKey("warkop.id", ondelete="CASCADE"), index=True)
    previous_owner_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    new_owner_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    changed_by: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    alasan: Mapped[str] = mapped_column(Text)
    approved_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    warkop: Mapped[Warkop] = relationship(lazy="joined")
    previous_owner: Mapped[User | None] = relationship(foreign_keys=[previous_owner_id], lazy="joined")
    new_owner: Mapped[User | None] = relationship(foreign_keys=[new_owner_id], lazy="joined")
    changer: Mapped[User] = relationship(foreign_keys=[changed_by], lazy="joined")
    approver: Mapped[User | None] = relationship(foreign_keys=[approved_by], lazy="joined")


class MenuItem(Base):
    """Item menu warkop dengan harga."""

    __tablename__ = "menu_items"
    __table_args__ = (
        Index("ix_menu_items_warkop", "warkop_id"),
        Index("ix_menu_items_category", "kategori"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    warkop_id: Mapped[int] = mapped_column(ForeignKey("warkop.id", ondelete="CASCADE"), index=True)
    nama: Mapped[str] = mapped_column(String(120))
    deskripsi: Mapped[str | None] = mapped_column(Text, nullable=True)
    kategori: Mapped[str | None] = mapped_column(String(60), nullable=True)  # makanan, minuman, snack, dll
    harga: Mapped[int] = mapped_column(Integer, default=0)  # dalam rupiah
    harga_promo: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    urutan: Mapped[int] = mapped_column(Integer, default=0)
    foto_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    updated_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    warkop: Mapped[Warkop] = relationship(lazy="joined")
    creator: Mapped[User] = relationship(foreign_keys=[created_by], lazy="joined")
    updater: Mapped[User | None] = relationship(foreign_keys=[updated_by], lazy="joined")
    price_history: Mapped[list["MenuPriceHistory"]] = relationship(
        back_populates="menu_item", cascade="all, delete-orphan", order_by="MenuPriceHistory.created_at.desc()"
    )


class MenuPriceHistory(Base):
    """Riwayat perubahan harga menu."""

    __tablename__ = "menu_price_history"

    id: Mapped[int] = mapped_column(primary_key=True)
    menu_item_id: Mapped[int] = mapped_column(ForeignKey("menu_items.id", ondelete="CASCADE"), index=True)
    harga_lama: Mapped[int] = mapped_column(Integer)
    harga_baru: Mapped[int] = mapped_column(Integer)
    harga_promo_lama: Mapped[int | None] = mapped_column(Integer, nullable=True)
    harga_promo_baru: Mapped[int | None] = mapped_column(Integer, nullable=True)
    changed_by: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    change_source: Mapped[str] = mapped_column(String(20))  # admin, super_admin, merchant
    catatan: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    menu_item: Mapped[MenuItem] = relationship(back_populates="price_history")
    changer: Mapped[User] = relationship(lazy="joined")


class AdminAuditLog(Base):
    """Log audit untuk tindakan administratif penting."""

    __tablename__ = "admin_audit_logs"
    __table_args__ = (
        Index("ix_admin_audit_logs_user", "user_id"),
        Index("ix_admin_audit_logs_action", "action"),
        Index("ix_admin_audit_logs_entity", "entity_type", "entity_id"),
        Index("ix_admin_audit_logs_created", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    user_role: Mapped[str] = mapped_column(String(20))
    action: Mapped[str] = mapped_column(String(100))
    entity_type: Mapped[str] = mapped_column(String(50))
    entity_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    old_values: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON
    new_values: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON
    description: Mapped[str] = mapped_column(Text)
    ip_address: Mapped[str | None] = mapped_column(String(45), nullable=True)
    user_agent: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    user: Mapped[User] = relationship(lazy="joined")


class Notification(Base):
    """Notifikasi untuk pengguna."""

    __tablename__ = "notifications"
    __table_args__ = (
        Index("ix_notifications_user", "user_id"),
        Index("ix_notifications_read", "is_read"),
        Index("ix_notifications_created", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    message: Mapped[str] = mapped_column(Text)
    type: Mapped[str] = mapped_column(String(50))  # info, success, warning, error, claim_update
    reference_type: Mapped[str | None] = mapped_column(String(50), nullable=True)
    reference_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    user: Mapped[User] = relationship(lazy="joined")