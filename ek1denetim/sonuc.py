from dataclasses import dataclass
from enum import Enum


class Karar(str, Enum):
    DOGRU = "doğru"
    YANLIS = "yanlış"
    BEKLIYOR = "bekliyor"  # yalnızca girişte: karar imzalı belgede verilir


class Asama(str, Enum):
    GIRIS = "giriş"  # öğrenci formu doldururken
    BELGE = "belge"  # imzalı belge yüklenince


@dataclass(frozen=True)
class Sonuc:
    """Gerekçede kişisel bilgi (ad, numara, adres) geçmez."""

    madde: int
    karar: Karar
    gerekce: str
    alanlar: tuple[str, ...]  # kararın dayandığı Belge alanları
    notlar: tuple[str, ...] = ()
    sorunlu_alanlar: tuple[str, ...] = ()  # ekranda işaretlenecek alanlar
    emin: bool = True  # False: ikili karar verildi ama komisyon özellikle bakmalı

    def sozluge(self) -> dict:
        return {
            "madde": self.madde,
            "karar": self.karar.value,
            "gerekce": self.gerekce,
            "alanlar": list(self.alanlar),
            "sorunlu_alanlar": list(self.sorunlu_alanlar),
            "notlar": list(self.notlar),
            "emin": self.emin,
        }
