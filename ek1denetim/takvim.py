"""Akademik takvim, tatiller ve iş günü hesabı. Veriler takvim.json dosyasındadır."""

import json
from dataclasses import dataclass
from datetime import date, timedelta
from functools import lru_cache
from importlib.resources import files

from .ayarlar import VARSAYILAN, Ayarlar

BIR_GUN = timedelta(days=1)


@dataclass(frozen=True)
class StajDonemi:
    """Yaz stajı yapılabilecek ilk ve son gün."""

    ilk_gun: date
    son_gun: date | None  # None: sonraki yılın takvimi yayımlanmadı


@lru_cache(maxsize=1)
def _veri() -> dict:
    return json.loads(files(__package__).joinpath("takvim.json").read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def _dini_bayramlar() -> dict[date, str]:
    gunler = {}
    for bayram in _veri()["dini_bayramlar"]:
        gun = date.fromisoformat(bayram["ilk"])
        while gun <= date.fromisoformat(bayram["son"]):
            gunler[gun] = bayram["ad"]
            gun += BIR_GUN
    return gunler


def staj_donemi(yil: int) -> StajDonemi | None:
    """O yazın staj dönemi. Takvim verisi yoksa None."""
    kayit = _veri()["yaz_donemleri"].get(str(yil))
    if kayit is None:
        return None
    guz = kayit["sonraki_guz_baslangici"]
    return StajDonemi(
        ilk_gun=date.fromisoformat(kayit["butunleme"][1]) + BIR_GUN,
        son_gun=date.fromisoformat(guz) - BIR_GUN if guz else None,
    )


def yillar() -> list[int]:
    """Akademik takvimi bilinen yazlar."""
    return sorted(int(y) for y in _veri()["yaz_donemleri"])


def yil_tatilleri(yil: int) -> list[tuple[date, str]]:
    return aradaki_tatiller(date(yil, 1, 1), date(yil, 12, 31))


def tatil_adi(gun: date) -> str | None:
    return _dini_bayramlar().get(gun) or _veri()["sabit_tatiller"].get(f"{gun:%m-%d}")


def is_gunu_mu(gun: date, cumartesi_calisiliyor: bool = False) -> bool:
    son_is_gunu = 5 if cumartesi_calisiliyor else 4
    return gun.weekday() <= son_is_gunu and tatil_adi(gun) is None


def is_gunu_sayisi(ilk: date, son: date, cumartesi_calisiliyor: bool = False) -> int:
    """İki tarih de dahil olmak üzere aradaki iş günü sayısı."""
    return sum(
        is_gunu_mu(ilk + timedelta(days=i), cumartesi_calisiliyor)
        for i in range((son - ilk).days + 1)
    )


def aradaki_tatiller(ilk: date, son: date) -> list[tuple[date, str]]:
    gunler = (ilk + timedelta(days=i) for i in range((son - ilk).days + 1))
    return [(g, ad) for g in gunler if (ad := tatil_adi(g))]


def onerilen_bitis(
    baslama: date, cumartesi_calisiliyor: bool = False, ayar: Ayarlar = VARSAYILAN
) -> date:
    """Başlama tarihinden itibaren gereken iş günü sayısının dolduğu gün."""
    gun, kalan = baslama, ayar.staj_is_gunu
    while True:
        kalan -= is_gunu_mu(gun, cumartesi_calisiliyor)
        if kalan == 0:
            return gun
        gun += BIR_GUN


def son_yukleme_gunu(baslama: date, ayar: Ayarlar = VARSAYILAN) -> date:
    """Belgenin madde 21'e göre yüklenebileceği son gün."""
    return baslama - timedelta(days=ayar.teslim_gun_sayisi)
