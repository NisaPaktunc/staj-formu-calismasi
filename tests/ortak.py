from datetime import date

from ek1denetim import Asama, Belge, Karar, Kase, denetle

BUGUN = date(2026, 12, 25)

# Bütün bilgiler uydurmadır. 10000000146 yaygın test numarasıdır.
TEMEL = dict(
    ogrenci_no="202310203045",
    ogrenci_ad_soyad="Deneme Öğrenci",
    tc_kimlik_no="10000000146",
    ogrenci_eposta="ogrenci@example.com",
    ogrenci_telefon="0555 000 00 00",
    staj_turu_ve_gun="Yaz stajı, 20 gün",
    firma_adi="Örnek Yazılım A.Ş.",
    faaliyet_alani="Yazılım",
    firma_telefon="0200 000 00 00",
    firma_eposta="bilgi@example.com",
    calisan_sayisi="25",
    muhendis_sayisi="2 (Bilgisayar Mühendisi)",
    yurt_disi="H",
    baslama_tarihi="03.08.2026",
    bitis_tarihi="28.08.2026",
    cumartesi="H",
    ucret="E",
    yetkili_ad_soyad="Örnek Yetkili",
    yetkili_unvan="Müdür",
    yetkili_eposta="yetkili@example.com",
    yetkili_telefon="0555 000 00 01",
    onay_tarihi="01.07.2026",
    yukleme_tarihi=date(2026, 7, 2),
)


def belge(**degisen) -> Belge:
    return Belge(**{**TEMEL, **degisen})


def sonuc(madde, asama=Asama.BELGE, ayar=None, **degisen):
    ek = {"ayar": ayar} if ayar else {}
    return {s.madde: s for s in denetle(belge(**degisen), asama, bugun=BUGUN, **ek)}[madde]


def dogru_mu(madde, **degisen) -> bool:
    return sonuc(madde, **degisen).karar is Karar.DOGRU


__all__ = ["BUGUN", "TEMEL", "Kase", "belge", "dogru_mu", "sonuc"]
