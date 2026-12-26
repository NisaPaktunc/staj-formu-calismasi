"""Maddelerin ortak tanımları: boş değer, E/H, tarih, e-posta, telefon."""

import re
import unicodedata
from datetime import date

from .ayarlar import VARSAYILAN, Ayarlar

AYLAR = {
    ad: no
    for no, ad in enumerate(
        "ocak şubat mart nisan mayıs haziran temmuz ağustos eylül ekim kasım aralık".split(), 1
    )
}

# Yalnızca çizgi ya da şablonun noktalı satırı
_BOS = re.compile(r"[\s\-‐‑–—−_.…]*")
_SAYISAL_TARIH = re.compile(r"([0-9]{1,2})\s*([./-])\s*([0-9]{1,2})\s*\2\s*([0-9]{4}|[0-9]{2})")
_YAZILI_TARIH = re.compile(r"([0-9]{1,2})[\s./-]+([^\W\d_]+)[\s./-]+([0-9]{4}|[0-9]{2})")
_TELEFON = re.compile(r"(?:\+?90)?0?(?:[2-5][0-9]{9}|850[0-9]{7}|444[0-9]{4})")
_CEP = re.compile(r"(?:\+?90)?0?5[0-9]{9}")
_TELEFON_ETIKETI = re.compile(
    r"^\s*(?:telefon|tel|gsm|cep|dahili|faks|fax)(?:\s*(?:no|numarası))?\s*[.:]*\s*"
)
_NUMARA_AYIRICI = re.compile(r"[/,;|\n]|\bveya\b|\bve\b|(?=\bdahili\b)")


def temizle(deger: str | None) -> str:
    """Baştaki ve sondaki boşlukları atar, harfleri tek bir Unicode biçimine getirir."""
    return unicodedata.normalize("NFC", deger or "").strip()


def kucuk(metin: str) -> str:
    """Türkçe küçük harf: I -> ı, İ -> i."""
    return temizle(metin).replace("İ", "i").replace("I", "ı").lower()


def bos_mu(deger: str | None) -> bool:
    metin = temizle(deger)
    return kucuk(metin) == "yok" or _BOS.fullmatch(metin) is not None


def eh_oku(deger: str | None, ayar: Ayarlar = VARSAYILAN) -> bool | None:
    """Evet için True, Hayır için False, tanınmayan değer için None."""
    metin = temizle(deger)
    if not ayar.eh_kucuk_harf_kabul and metin not in {"E", "H", "Evet", "Hayır", "EVET", "HAYIR"}:
        return None
    return {"e": True, "evet": True, "h": False, "hayır": False}.get(kucuk(metin))


def tarih_oku(deger: str | None, ayar: Ayarlar = VARSAYILAN) -> date | None:
    """Tarih biçimine uyan ve takvimde var olan tarihi döndürür, uymuyorsa None."""
    metin = kucuk(deger or "")
    if m := _SAYISAL_TARIH.fullmatch(metin):
        gun, ay, yil = m[1], m[3], m[4]
        if not ayar.sifirsiz_gun_ay_kabul and (len(gun) < 2 or len(ay) < 2):
            return None
        ay_no = int(ay)
    elif m := _YAZILI_TARIH.fullmatch(metin):
        gun, yil = m[1], m[3]
        ay_no = AYLAR.get(m[2], 0)
    else:
        return None
    if len(yil) == 2:
        if not ayar.iki_haneli_yil_kabul:
            return None
        yil = "20" + yil
    if int(yil) < 1900:  # yazım hatası; 0026 gibi yıllar takvim hesabını da bozar
        return None
    try:
        return date(int(yil), ay_no, int(gun))
    except ValueError:
        return None


def tarih_yaz(tarih: date) -> str:
    return f"{tarih.day:02}.{tarih.month:02}.{tarih.year:04}"


def eposta_uygun(deger: str | None) -> bool:
    metin = temizle(deger)
    if re.search(r"\s", metin) or metin.count("@") != 1:
        return False
    yerel, alan = metin.split("@")
    parcalar = alan.split(".")
    return bool(yerel) and len(parcalar) >= 2 and all(parcalar)


def _sadelestir(numara: str, ayar: Ayarlar) -> str:
    metin = _TELEFON_ETIKETI.sub("", kucuk(numara))
    return "".join(k for k in metin if not k.isspace() and k not in ayar.telefonda_atilan_isaretler)


def _numaralar(deger: str | None, ayar: Ayarlar) -> list[str]:
    """Alandaki numaraları ayırır. ' - ' hem ayırıcı hem numaranın parçası olabildiği
    için iki okuma da denenir."""
    adaylar = []
    for parca in _NUMARA_AYIRICI.split(kucuk(deger or "")):
        adaylar.append(parca)
        adaylar.extend(re.split(r"\s+[-–]\s+", parca))
    return [_sadelestir(a, ayar) for a in adaylar]


def telefon_uygun(deger: str | None, ayar: Ayarlar = VARSAYILAN) -> bool:
    """Alandaki numaralardan en az biri telefon biçimine uyuyor mu?"""
    return any(_TELEFON.fullmatch(n) for n in _numaralar(deger, ayar))


def cep_telefonu_uygun(deger: str | None, ayar: Ayarlar = VARSAYILAN) -> bool:
    """Alanda tek bir numara var ve cep telefonu mu?"""
    return _CEP.fullmatch(_sadelestir(deger or "", ayar)) is not None


def dahili_mi(deger: str | None, ayar: Ayarlar = VARSAYILAN) -> bool:
    n = _sadelestir(deger or "", ayar)
    return (
        re.fullmatch(r"[0-9]+", n) is not None
        and ayar.dahili_en_az_hane <= len(n) <= ayar.dahili_en_cok_hane
    )
