"""Skema request/response (Pydantic). Validasi input dilakukan otomatis di sini."""
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

HHMM = r"^([01]\d|2[0-3]):[0-5]\d$"
EMAIL = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


# ---------- Auth & user ----------
class UserCreate(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    email: str = Field(pattern=EMAIL, max_length=254)
    password: str = Field(min_length=8, max_length=128)
    role: Literal["user", "merchant"] = "user"

    @field_validator("email")
    @classmethod
    def _lower(cls, v: str) -> str:
        return v.strip().lower()

    @field_validator("name")
    @classmethod
    def _strip(cls, v: str) -> str:
        return v.strip()


class LoginIn(BaseModel):
    email: str = Field(pattern=EMAIL, max_length=254)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def _lower(cls, v: str) -> str:
        return v.strip().lower()


class RefreshIn(BaseModel):
    refresh_token: str


class ForgotIn(BaseModel):
    email: str = Field(pattern=EMAIL, max_length=254)


class ResetIn(BaseModel):
    token: str
    new_password: str = Field(min_length=8, max_length=128)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    email: str
    role: str
    is_active: bool = True
    created_at: datetime


class UserWarkopOut(BaseModel):
    id: int
    nama: str
    kota: str = ""
    status_verifikasi: str = "pending"


class AdminUserOut(UserOut):
    jumlah_warkop: int = 0
    warkops: list[UserWarkopOut] = []


class UserPage(BaseModel):
    total: int
    items: list[AdminUserOut]


class UserRoleIn(BaseModel):
    role: Literal["user", "merchant", "admin"]


class UserStatusIn(BaseModel):
    is_active: bool


class UserUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=80)
    password: str | None = Field(default=None, min_length=8, max_length=128)


class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserOut


# ---------- Warkop ----------
class FacilityOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    slug: str
    nama: str


class FacilityIn(BaseModel):
    slug: str = Field(pattern=r"^[a-z0-9-]{2,40}$")
    nama: str = Field(min_length=2, max_length=60)


class WarkopOut(BaseModel):
    id: int
    nama: str
    deskripsi: str
    kota: str
    area: str
    alamat: str
    latitude: float
    longitude: float
    jam_buka: str
    jam_tutup: str
    buka_24_jam: bool
    jam_label: str
    status_buka: bool
    harga_min: int
    harga_max: int
    telepon: str | None
    tag: str | None
    foto_utama: str | None
    website: str | None = None
    sumber: str = "manual"
    osm_type: str | None = None
    osm_id: int | None = None
    fasilitas: list[FacilityOut]
    rating: float
    jumlah_ulasan: int
    jarak_km: float | None = None
    views: int
    data_terverifikasi: bool
    status_verifikasi: str
    terima_reservasi: bool = False
    jumlah_meja: int = 0


class AdminWarkopOut(WarkopOut):
    """Warkop + info pemilik, hanya untuk endpoint admin."""
    owner_id: int | None = None
    owner_nama: str | None = None


class WarkopPage(BaseModel):
    total: int
    items: list[WarkopOut]


# ---------- Penemuan OpenStreetMap ----------
class DiscoveryItemOut(BaseModel):
    osm_type: Literal["node", "way", "relation"]
    osm_id: int
    nama: str
    latitude: float
    longitude: float
    alamat: str
    kota: str
    area: str
    opening_hours: str | None = None
    jam_buka: str
    jam_tutup: str
    buka_24_jam: bool
    website: str | None = None
    telepon: str | None = None
    cuisine: str | None = None
    sudah_ada: bool = False
    warkop_id: int | None = None


class DiscoveryPage(BaseModel):
    total: int
    cached: bool
    items: list[DiscoveryItemOut]


class OsmImportIn(BaseModel):
    osm_type: Literal["node", "way", "relation"]
    osm_id: int = Field(ge=1)
    nama: str = Field(min_length=1, max_length=120)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    alamat: str = Field(default="", max_length=255)
    kota: str = Field(default="", max_length=60)
    area: str = Field(default="", max_length=80)
    opening_hours: str | None = Field(default=None, max_length=200)
    website: str | None = Field(default=None, max_length=500)
    telepon: str | None = Field(default=None, max_length=30)
    cuisine: str | None = Field(default=None, max_length=80)


class OsmImportOut(BaseModel):
    created: bool
    duplicate: bool
    message: str
    warkop: WarkopOut


class WarkopBase(BaseModel):
    nama: str = Field(min_length=2, max_length=120)
    deskripsi: str = Field(default="", max_length=1000)
    kota: str = Field(min_length=2, max_length=60)
    area: str = Field(default="", max_length=80)
    alamat: str = Field(min_length=3, max_length=255)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    jam_buka: str = Field(default="08:00", pattern=HHMM)
    jam_tutup: str = Field(default="22:00", pattern=HHMM)
    buka_24_jam: bool = False
    harga_min: int = Field(default=0, ge=0, le=10_000_000)
    harga_max: int = Field(default=0, ge=0, le=10_000_000)
    telepon: str | None = Field(default=None, max_length=30)
    tag: str | None = Field(default=None, max_length=40)
    foto_utama: str | None = Field(default=None, max_length=500, pattern=r"^https?://")
    fasilitas: list[str] = Field(default_factory=list, max_length=20)

    @model_validator(mode="after")
    def _price_order(self):
        if self.harga_max < self.harga_min:
            raise ValueError("harga_max tidak boleh lebih kecil dari harga_min")
        return self


class WarkopCreate(WarkopBase):
    pass


class WarkopUpdate(BaseModel):
    nama: str | None = Field(default=None, min_length=2, max_length=120)
    deskripsi: str | None = Field(default=None, max_length=1000)
    kota: str | None = Field(default=None, min_length=2, max_length=60)
    area: str | None = Field(default=None, max_length=80)
    alamat: str | None = Field(default=None, min_length=3, max_length=255)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    jam_buka: str | None = Field(default=None, pattern=HHMM)
    jam_tutup: str | None = Field(default=None, pattern=HHMM)
    buka_24_jam: bool | None = None
    harga_min: int | None = Field(default=None, ge=0, le=10_000_000)
    harga_max: int | None = Field(default=None, ge=0, le=10_000_000)
    telepon: str | None = Field(default=None, max_length=30)
    tag: str | None = Field(default=None, max_length=40)
    foto_utama: str | None = Field(default=None, max_length=500, pattern=r"^https?://")
    fasilitas: list[str] | None = Field(default=None, max_length=20)


class PhotoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    url: str


class VerifyIn(BaseModel):
    status: Literal["approved", "rejected"]


class StatsOut(BaseModel):
    views: int
    rating: float
    jumlah_ulasan: int
    jumlah_favorit: int


# ---------- Review ----------
class ReviewCreate(BaseModel):
    rating: int = Field(ge=1, le=5)
    komentar: str = Field(default="", max_length=1000)


class ReviewPhotoIn(BaseModel):
    url: str = Field(max_length=500, pattern=r"^https?://")


class ReplyIn(BaseModel):
    balasan: str = Field(min_length=1, max_length=1000)


class ReportIn(BaseModel):
    alasan: str = Field(min_length=5, max_length=300)


class ReviewOut(BaseModel):
    id: int
    warkop_id: int
    user_nama: str
    rating: int
    komentar: str
    balasan: str | None
    balasan_at: datetime | None
    created_at: datetime
    foto: list[str]


class ReviewPage(BaseModel):
    total: int
    rata_rata: float
    distribusi: dict[str, int]
    items: list[ReviewOut]


class ReportOut(BaseModel):
    id: int
    review_id: int
    review_komentar: str
    alasan: str
    status: str
    created_at: datetime


class ReportResolveIn(BaseModel):
    action: Literal["hide", "dismiss"]


# ---------- Menu & reservasi ----------
class MenuImageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    url: str
    caption: str


class ReservasiSettingIn(BaseModel):
    terima_reservasi: bool
    jumlah_meja: int = Field(ge=0, le=200)


class SlotOut(BaseModel):
    jam: str
    sisa: int
    tersedia: bool


class ReservationCreate(BaseModel):
    tanggal: date
    jam: str = Field(pattern=HHMM)
    jumlah_orang: int = Field(ge=1, le=20)
    catatan: str = Field(default="", max_length=300)


class ReservationOut(BaseModel):
    id: int
    warkop_id: int
    warkop_nama: str
    user_nama: str
    tanggal: date
    jam: str
    jumlah_orang: int
    catatan: str
    status: str
    created_at: datetime


class ReservationStatusIn(BaseModel):
    status: Literal["confirmed", "rejected"]


# ---------- OSM Import Log ----------
class OsmImportLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    osm_type: str
    osm_id: int
    nama: str
    latitude: float
    longitude: float
    status: str
    warkop_id: int | None = None
    error_message: str | None = None
    retry_count: int
    last_retry_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class OsmImportLogPage(BaseModel):
    total: int
    items: list[OsmImportLogOut]


class OsmImportStatsOut(BaseModel):
    total: int
    imported: int
    updated: int
    duplicate: int
    skipped: int
    failed: int
    pending: int


# ---------- Admin Dashboard ----------
class AdminDashboardStatsOut(BaseModel):
    total_warkop: int
    manual_warkop: int
    osm_warkop: int
    verified_warkop: int
    unverified_warkop: int
    total_users: int
    total_merchants: int
    pending_claims: int
    approved_claims: int
    rejected_claims: int
    total_menu_items: int
    recent_imports: int
    failed_imports: int


# ---------- Ownership Claims ----------
class OwnershipClaimCreate(BaseModel):
    warkop_id: int = Field(ge=1)
    nama_lengkap: str = Field(min_length=2, max_length=120)
    nomor_telepon: str = Field(min_length=5, max_length=30)
    alamat_bisnis: str = Field(min_length=5, max_length=255)
    hubungan_bisnis: str = Field(min_length=2, max_length=100)
    bukti_kepemilikan: list[str] = Field(default_factory=list, max_length=10)
    catatan_tambahan: str | None = Field(default=None, max_length=1000)


class OwnershipClaimOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    warkop_id: int
    warkop_nama: str | None = None
    user_id: int
    user_nama: str | None = None
    user_email: str | None = None
    status: str
    nama_lengkap: str
    nomor_telepon: str
    alamat_bisnis: str
    hubungan_bisnis: str
    bukti_kepemilikan: list[str]
    catatan_tambahan: str | None = None
    reviewed_by: int | None = None
    reviewer_nama: str | None = None
    reviewed_at: datetime | None = None
    alasan_penolakan: str | None = None
    catatan_admin: str | None = None
    created_at: datetime
    updated_at: datetime


class OwnershipClaimPage(BaseModel):
    total: int
    items: list[OwnershipClaimOut]


class OwnershipClaimReview(BaseModel):
    action: Literal["approve", "reject", "request_more_info"]
    alasan_penolakan: str | None = Field(default=None, max_length=500)
    catatan_admin: str | None = Field(default=None, max_length=1000)


class OwnershipHistoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    warkop_id: int
    previous_owner_id: int | None = None
    previous_owner_nama: str | None = None
    new_owner_id: int | None = None
    new_owner_nama: str | None = None
    changed_by: int
    changer_nama: str | None = None
    approver_id: int | None = None
    approver_nama: str | None = None
    alasan: str
    created_at: datetime


class OwnershipHistoryPage(BaseModel):
    total: int
    items: list[OwnershipHistoryOut]


# ---------- Menu Items ----------
class MenuItemBase(BaseModel):
    nama: str = Field(min_length=2, max_length=120)
    deskripsi: str | None = Field(default=None, max_length=1000)
    kategori: str | None = Field(default=None, max_length=60)
    harga: int = Field(default=0, ge=0, le=10_000_000)
    harga_promo: int | None = Field(default=None, ge=0, le=10_000_000)
    is_active: bool = True
    urutan: int = Field(default=0, ge=0)
    foto_url: str | None = Field(default=None, max_length=500, pattern=r"^https?://")

    @model_validator(mode="after")
    def _promo_price(self):
        if self.harga_promo is not None and self.harga_promo >= self.harga:
            raise ValueError("harga_promo harus lebih kecil dari harga normal")
        return self


class MenuItemCreate(MenuItemBase):
    pass


class MenuItemUpdate(BaseModel):
    nama: str | None = Field(default=None, min_length=2, max_length=120)
    deskripsi: str | None = Field(default=None, max_length=1000)
    kategori: str | None = Field(default=None, max_length=60)
    harga: int | None = Field(default=None, ge=0, le=10_000_000)
    harga_promo: int | None = Field(default=None, ge=0, le=10_000_000)
    is_active: bool | None = None
    urutan: int | None = Field(default=None, ge=0)
    foto_url: str | None = Field(default=None, max_length=500, pattern=r"^https?://")

    @model_validator(mode="after")
    def _promo_price(self):
        if self.harga_promo is not None and self.harga is not None and self.harga_promo >= self.harga:
            raise ValueError("harga_promo harus lebih kecil dari harga normal")
        return self


class MenuItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    warkop_id: int
    nama: str
    deskripsi: str | None = None
    kategori: str | None = None
    harga: int
    harga_promo: int | None = None
    is_active: bool
    urutan: int
    foto_url: str | None = None
    created_by: int
    updated_by: int | None = None
    created_at: datetime
    updated_at: datetime


class MenuItemPage(BaseModel):
    total: int
    items: list[MenuItemOut]


class MenuPriceHistoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    menu_item_id: int
    harga_lama: int
    harga_baru: int
    harga_promo_lama: int | None = None
    harga_promo_baru: int | None = None
    changed_by: int
    changer_nama: str | None = None
    change_source: str
    catatan: str | None = None
    created_at: datetime


# ---------- Audit Logs ----------
class AdminAuditLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    user_id: int
    user_nama: str | None = None
    user_role: str
    action: str
    entity_type: str
    entity_id: int | None = None
    old_values: str | None = None
    new_values: str | None = None
    description: str
    ip_address: str | None = None
    user_agent: str | None = None
    created_at: datetime


class AdminAuditLogPage(BaseModel):
    total: int
    items: list[AdminAuditLogOut]


# ---------- Notifications ----------
class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    user_id: int
    title: str
    message: str
    type: str
    reference_type: str | None = None
    reference_id: int | None = None
    is_read: bool
    read_at: datetime | None = None
    created_at: datetime


class NotificationPage(BaseModel):
    total: int
    items: list[NotificationOut]


class NotificationMarkRead(BaseModel):
    notification_ids: list[int] = Field(min_length=1)


# Rebuild models to resolve forward references (Pydantic v2)
WarkopCreate.model_rebuild()
WarkopUpdate.model_rebuild()
WarkopOut.model_rebuild()
OwnershipClaimCreate.model_rebuild()
OwnershipClaimOut.model_rebuild()
OwnershipClaimReview.model_rebuild()
MenuItemCreate.model_rebuild()
MenuItemUpdate.model_rebuild()
MenuItemOut.model_rebuild()
AdminAuditLogOut.model_rebuild()
NotificationOut.model_rebuild()
