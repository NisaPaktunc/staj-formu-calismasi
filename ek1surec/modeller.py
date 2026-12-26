"""Sürecin kayıtları. Depo bunları saklar, ekranlar bunlardan beslenir."""

import hashlib
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum


class Rol(str, Enum):
    OGRENCI = "ogrenci"
    KOMISYON = "komisyon"


class Durum(str, Enum):
    TASLAK = "taslak"
    IMZA_BEKLIYOR = "imza_bekliyor"
    YUKLENDI = "yuklendi"
    KOMISYONDA = "komisyonda"
    ONAYLANDI = "onaylandi"
    DUZELTME = "duzeltme"


@dataclass(frozen=True)
class Kullanici:
    id: str
    ad: str
    gorunen_ad: str
    rol: Rol
    sifre_izi: str = ""  # şifre değişince değişir; açık oturumlar bununla kapanır


def sifre_izi(ozet: str | None) -> str:
    return hashlib.sha256((ozet or "").encode()).hexdigest()[:16]


@dataclass(frozen=True)
class Yukleme:
    id: str
    belge_id: str
    zaman: datetime
    onay_tarihi: str  # öğrencinin belgeye yazdığını bildirdiği tarih, ISO
    degerler: dict[str, str]  # yükleme anındaki kayıt; sonradan değişmez
    on_denetim: list[dict]
    # Dosyanın karşılaştırmada kullanılan izleri: "sayfa" ve imza kutularının adları altında
    # görüntü özetleri, "cikti_gunu" altında PDF'in bu bilgilerle hazırlandığı gün
    izler: dict = field(default_factory=dict)
    okuma: dict | None = None  # yapay zekânın belgede okudukları; okunmadıysa None


@dataclass(frozen=True)
class KomisyonKarari:
    id: str
    belge_id: str
    yukleme_id: str
    uye_id: str
    uye_adi: str
    onaylandi: bool
    maddeler: dict[int, bool]  # True: doğru
    isyeri_uygun: bool
    aciklama: str
    zaman: datetime


@dataclass(frozen=True)
class BelgeKaydi:
    id: str
    sahip_id: str
    durum: Durum
    degerler: dict[str, str]
    guncelleme: datetime
    yuklemeler: tuple[Yukleme, ...] = ()  # eskiden yeniye
    kararlar: tuple[KomisyonKarari, ...] = ()  # eskiden yeniye

    @property
    def son_yukleme(self) -> Yukleme | None:
        return self.yuklemeler[-1] if self.yuklemeler else None

    @property
    def son_karar(self) -> KomisyonKarari | None:
        return self.kararlar[-1] if self.kararlar else None


@dataclass(frozen=True)
class YuklemeBilgisi:
    """Henüz kaydedilmemiş yükleme."""

    pdf: bytes
    zaman: datetime
    onay_tarihi: str
    degerler: dict[str, str]
    on_denetim: list[dict]
    izler: dict = field(default_factory=dict)


@dataclass(frozen=True)
class KararBilgisi:
    """Henüz kaydedilmemiş komisyon kararı."""

    yukleme_id: str
    uye_id: str
    onaylandi: bool
    maddeler: dict[int, bool]
    isyeri_uygun: bool
    aciklama: str
    zaman: datetime

