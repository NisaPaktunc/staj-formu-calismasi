"""Maddelerin temel örnekleri. Bütün değerler uydurmadır."""

import pytest
from ortak import Kase, dogru_mu, sonuc


@pytest.mark.parametrize(
    "madde, degisen, beklenen",
    [
        (1, dict(ogrenci_no="202310203045"), True),
        (1, dict(ogrenci_no="201210203045"), False),
        (1, dict(ogrenci_no="20231020304"), False),
        # 99 ile başlıyor, uyruk yok
        (3, dict(tc_kimlik_no="99000000042"), False),
        (4, dict(ogrenci_telefon=""), False),
        # Alana kaşe basılmış, okunan yazı alanın değeridir
        (5, dict(firma_adi="ÖRNEK YAZILIM A.Ş. Örnek Şehir"), True),
        (7, dict(firma_telefon="0850 000 00 00"), True),
        (7, dict(firma_telefon="+90 216 000 0000"), True),
        (7, dict(firma_telefon="444 1 234"), True),
        (7, dict(firma_telefon="600 0000"), False),
        (18, dict(firma_telefon="600 0000", yetkili_telefon="12345"), True),
        (16, dict(yetkili_unvan="", yetkili_kasesi=Kase(unvan="Daire Başkanı")), True),
        (8, dict(firma_eposta=""), False),
        (11, dict(yurt_disi="H"), True),
        (11, dict(yurt_disi="Hayır"), True),
        (11, dict(yurt_disi=""), False),
        (11, dict(yurt_disi="—"), False),
        (15, dict(yetkili_ad_soyad="Doç. Dr. Ayşe ÖRNEK"), True),
        (15, dict(yetkili_ad_soyad="A. Deneme Örnek"), True),
        (18, dict(yetkili_telefon=""), False),
        (26, dict(baslama_tarihi="03.08.2026", bitis_tarihi="28.08.2026"), True),
        (26, dict(baslama_tarihi="20.07.2026", bitis_tarihi="21.08.2026"), False),
        (26, dict(baslama_tarihi="21.09.2026", bitis_tarihi="13.10.2026"), False),
    ],
)
def test_ornek(madde, degisen, beklenen):
    assert dogru_mu(madde, **degisen) is beklenen


@pytest.mark.parametrize("yazim", ["03.08.2026", "03/08/2026", "03-08-2026", "3 Ağustos 2026"])
def test_tarih_yazimlari(yazim):
    assert dogru_mu(12, baslama_tarihi=yazim)


def test_is_gunu_sayisi_gerekcede():
    s = sonuc(26, baslama_tarihi="20.07.2026", bitis_tarihi="21.08.2026")
    assert "25 iş günü" in s.gerekce


def test_guz_yariyiliyla_cakisiyor():
    s = sonuc(26, baslama_tarihi="21.09.2026", bitis_tarihi="13.10.2026")
    assert "20.09.2026" in s.gerekce


@pytest.mark.parametrize("no, beklenen", [("9", True), ("10", True)])
def test_on_kontrol_dogru_ornekler(no, beklenen):
    from ek1denetim import Asama

    assert dogru_mu(int(no), asama=Asama.GIRIS) is beklenen


@pytest.mark.parametrize(
    "deger, beklenen",
    [("2 (Bilgisayar Mühendisi)", True), ("10 Elektronik, 20 Makine", True), ("18", False),
     ("18 mühendis", False), ("0 Bilgisayar", False), ("Bilgisayar", False), ("iki bilgisayar", True)],
)  # fmt: skip
def test_muhendis_sayisi(deger, beklenen):
    from ek1denetim import Asama

    assert dogru_mu(10, asama=Asama.GIRIS, muhendis_sayisi=deger) is beklenen


@pytest.mark.parametrize(
    "deger, beklenen",
    [("elli", True), ("50", True), ("onbeş", True), ("ELLİ", True), ("0", False), ("", False),
     ("çok", False), ("-", False)],
)  # fmt: skip
def test_calisan_sayisi(deger, beklenen):
    from ek1denetim import Asama

    assert dogru_mu(9, asama=Asama.GIRIS, calisan_sayisi=deger) is beklenen
