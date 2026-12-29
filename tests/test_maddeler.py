from dataclasses import replace
from datetime import date

import pytest
from ortak import BUGUN, Kase, belge, dogru_mu, sonuc

from ek1denetim import VARSAYILAN, Asama, Belge, Karar, denetle
from ek1denetim.kurallar import tc_kontrol_haneleri_uygun


def test_temel_belge_butun_maddelerden_gecer():
    sonuclar = denetle(belge(), bugun=BUGUN)
    assert [s.madde for s in sonuclar] == [*range(1, 9), *range(11, 19), 21, 26]
    assert all(s.karar is Karar.DOGRU for s in sonuclar)


def test_bos_belge_hata_vermez_ve_hepsi_yanlis():
    sonuclar = denetle(Belge(), bugun=BUGUN)
    assert len(sonuclar) == 18
    assert all(s.karar is Karar.YANLIS and s.gerekce for s in sonuclar)


@pytest.mark.parametrize("bos", [None, "", "  ", "-", "—", "yok", "YOK", "........"])
@pytest.mark.parametrize("madde, alan", [(5, "firma_adi"), (6, "faaliyet_alani"), (14, "ucret")])
def test_bos_sayilan_degerler(madde, alan, bos):
    assert not dogru_mu(madde, **{alan: bos})


@pytest.mark.parametrize(
    "no", ["202320203045", "2023 10203045", "20231020304A", "202710203001", "٢٠٢٣10203045"]
)
def test_ogrenci_no_yanlis(no):
    assert not dogru_mu(1, ogrenci_no=no)


def test_ogrenci_no_yili_yukleme_yilina_gore():
    assert not dogru_mu(1, ogrenci_no="202610203001", yukleme_tarihi=date(2025, 7, 1))
    assert dogru_mu(1, ogrenci_no="202610203001", yukleme_tarihi=date(2026, 7, 1))


@pytest.mark.parametrize(
    "ad, beklenen",
    [("Şule ÇAĞLAYAN", True), ("Ali", False), ("A Yılmaz", False), ("A. Yılmaz", False),
     ("Ali Yılmaz2", False), ("Ayşe Ak-Kaya", False), ("Ayşe  Nur Ak", True),
     ("S\u0327ule C\u0327akır", True)],
)  # fmt: skip
def test_ad_soyad(ad, beklenen):
    assert dogru_mu(2, ogrenci_ad_soyad=ad) is beklenen


@pytest.mark.parametrize(
    "tc, uyruk, beklenen",
    [("10000000146 / T.C.", None, True), ("10000000146 / Türk", None, True),
     ("10000000147", None, False), ("10000000156", None, False), ("1000000014", None, False),
     ("01000000146", None, False), ("100 000 001 46", None, False), ("10000000146a", None, False),
     ("99000000042", "Suriye", True), ("99000000042 / Suriye", None, True),
     ("99000000042", "-", False), ("99000000042 / -", None, False)],
)  # fmt: skip
def test_tc_kimlik_no(tc, uyruk, beklenen):
    assert dogru_mu(3, tc_kimlik_no=tc, uyruk=uyruk) is beklenen


def test_tc_onuncu_hane_eksi_toplam():
    # Tek haneler 0, çift haneler 32: -32'nin 10'a bölümünden kalan 8. Numara 0 ile
    # başladığı için kimseye ait olamaz.
    assert tc_kontrol_haneleri_uygun("08080808080")


@pytest.mark.parametrize(
    "eposta, beklenen",
    [("a@example.com", True), ("a@@example.com", False), ("@example.com", False), ("a@example", False),
     ("a b@example.com", False), ("a@example.", False), ("a@example.com, b@example.com", False)],
)  # fmt: skip
def test_eposta(eposta, beklenen):
    assert dogru_mu(4, ogrenci_eposta=eposta) is beklenen
    assert dogru_mu(8, firma_eposta=eposta) is beklenen
    assert dogru_mu(17, yetkili_eposta=eposta) is beklenen


@pytest.mark.parametrize(
    "telefon, beklenen",
    [("+90 (555) 000-00-00", True), ("905550000000", True), ("555.000.00.00", True),
     ("0200 000 00 00", False), ("555 000 00 0", False), ("444 1 234", False)],
)  # fmt: skip
def test_ogrenci_telefonu_yalnizca_cep(telefon, beklenen):
    assert dogru_mu(4, ogrenci_telefon=telefon) is beklenen


@pytest.mark.parametrize(
    "telefon, beklenen",
    [("0200.000.00.00", True), ("(0200) 000 00 00", True), ("Tel: 0200 000 00 00", True),
     ("600 0000 / 0200 000 00 00", True), ("0200 000 00 00 - 0200 000 00 01", True),
     ("0200 - 000 00 00", True), ("0200 000 00 00 dahili 123", True), ("600 0000 / 12345", False),
     ("12345", False), ("0166 000 00 00", False), ("+49 30 0000000", False), ("telefon", False)],
)  # fmt: skip
def test_firma_telefonu(telefon, beklenen):
    assert dogru_mu(7, firma_telefon=telefon) is beklenen


@pytest.mark.parametrize(
    "madde, alan, kase, bilgi, deger",
    [(7, "firma_telefon", "firma_kasesi", "telefon", "0200 000 00 00"),
     (8, "firma_eposta", "firma_kasesi", "eposta", "a@example.com"),
     (17, "yetkili_eposta", "yetkili_kasesi", "eposta", "a@example.com"),
     (18, "yetkili_telefon", "yetkili_kasesi", "telefon", "0200 000 00 00")],
)  # fmt: skip
def test_kase_istisnasi(madde, alan, kase, bilgi, deger):
    kasede = {kase: Kase(**{bilgi: deger})}
    diger = {"firma_kasesi": "yetkili_kasesi", "yetkili_kasesi": "firma_kasesi"}[kase]
    assert dogru_mu(madde, **{alan: ""}, **kasede)
    assert not dogru_mu(madde, **{alan: "hatalı"}, **kasede)  # dolu alan kurala uymalı
    assert not dogru_mu(madde, **{alan: "", diger: Kase(**{bilgi: deger})})  # başka bölümün kaşesi
    assert sonuc(madde, asama=Asama.GIRIS, **{alan: ""}).karar is Karar.BEKLIYOR


def test_kasedeki_deger_bicime_uymuyorsa_isaretlenir():
    degisen = dict(firma_telefon="", firma_kasesi=Kase(telefon="600 0000"))
    s = sonuc(7, **degisen)
    assert s.karar is Karar.DOGRU and not s.emin and s.notlar
    siki = replace(VARSAYILAN, kasedeki_deger_bicime_uymali=True)
    assert not dogru_mu(7, ayar=siki, **degisen)


@pytest.mark.parametrize("deger", ["E", "h", "EVET", "hayır", "HAYIR", " Evet "])
def test_eh_dogru(deger):
    assert all(dogru_mu(m, **{a: deger}) for m, a in [(11, "yurt_disi"), (13, "cumartesi"), (14, "ucret")])


def test_eh_isaretleme_komisyona_isaretlenir():
    s = sonuc(14, ucret="X")
    assert s.karar is Karar.YANLIS and not s.emin


@pytest.mark.parametrize(
    "tarih",
    ["", "31.06.2026", "2026.08.03", "08.13.2026", "03.08.26", "03082026", "3 Augustus 2026", "00.08.2026"],
)
def test_tarih_yanlis(tarih):
    assert not dogru_mu(12, baslama_tarihi=tarih)


def test_tarih_sirasi_ve_sifirsiz_gun():
    assert dogru_mu(12, baslama_tarihi="3.8.2026", bitis_tarihi="28 AĞUSTOS 2026")
    assert not dogru_mu(12, baslama_tarihi="28.08.2026", bitis_tarihi="28.08.2026")


@pytest.mark.parametrize(
    "ad, beklenen",
    [("Prof.Dr. Ayşe Yılmaz", True), ("Dr. Öğr. Üyesi Ali Kaya", True), ("Ali B. Kaya", True),
     ("H. Yılmaz", True), ("Dr. Yılmaz", False), ("A Deneme Örnek", False), ("H. Y.", False),
     ("Ali Kaya 2", False), ("Müh. Ali Kaya", True), ("Ali", False)],
)  # fmt: skip
def test_yetkili_adi(ad, beklenen):
    assert dogru_mu(15, yetkili_ad_soyad=ad) is beklenen
    assert dogru_mu(15, yetkili_ad_soyad="", yetkili_kasesi=Kase(ad_soyad=ad)) is beklenen


def test_dahili_numara():
    assert not dogru_mu(18, yetkili_telefon="12345", firma_telefon="")
    assert dogru_mu(18, yetkili_telefon="Dahili: 123", firma_telefon="", firma_kasesi=Kase(telefon="444 1 234"))
    assert not dogru_mu(18, yetkili_telefon="12")
    siki = replace(VARSAYILAN, dahili_icin_firma_numarasi_gecerli_olmali=True)
    assert not dogru_mu(18, ayar=siki, yetkili_telefon="12345", firma_telefon="600 0000")
    s = sonuc(18, asama=Asama.GIRIS, yetkili_telefon="12345", firma_telefon="")
    assert s.karar is Karar.BEKLIYOR


def test_teslim_tam_20_gun_sinirinda():  # başlama 03.08.2026, son gün 14.07.2026
    assert dogru_mu(21, yukleme_tarihi=date(2026, 7, 14))
    s = sonuc(21, yukleme_tarihi=date(2026, 7, 15))
    assert s.karar is Karar.YANLIS and "14.07.2026" in s.gerekce


def test_onay_yuklemeden_sonra_olamaz():
    assert dogru_mu(21, onay_tarihi="02.07.2026")
    assert not dogru_mu(21, onay_tarihi="03.07.2026")


def test_yeniden_yuklemede_ilk_tarih_gecerli():
    yeniden = dict(
        ilk_yukleme_tarihi=date(2026, 7, 2), yukleme_tarihi=date(2026, 7, 20), onay_tarihi="18.07.2026"
    )
    assert dogru_mu(21, **yeniden)
    assert not dogru_mu(21, ayar=replace(VARSAYILAN, teslimde_ilk_yukleme_gecerli=False), **yeniden)


def test_bagli_maddeler_asil_nedeni_yazar():
    for madde in (21, 26):
        s = sonuc(madde, baslama_tarihi="")
        assert s.karar is Karar.YANLIS and "madde 12" in s.gerekce


def test_cumartesi_is_gunu_sayilir():
    # 03.08-25.08.2026: hafta içi 17 gün + 3 cumartesi
    tarihler = dict(baslama_tarihi="03.08.2026", bitis_tarihi="25.08.2026")
    assert dogru_mu(26, cumartesi="Evet", **tarihler)
    assert not dogru_mu(26, cumartesi="H", **tarihler)
    assert sonuc(26, cumartesi="").notlar


@pytest.mark.parametrize(
    "deger, beklenen",
    [("20", True), ("20 iş günü", True), ("2. staj - 20 gün", True), ("20 (yirmi) gün", True),
     ("Yaz stajı yirmi gün", True), ("25 gün", False), ("Yaz stajı", False), ("", False),
     ("yirmi beş gün", False), ("20 gün / 25 gün", False)],
)  # fmt: skip
def test_gun_sayisi(deger, beklenen):
    assert dogru_mu(26, staj_turu_ve_gun=deger) is beklenen


@pytest.mark.parametrize(
    "ilk, son, beklenen",
    [("15.07.2026", "12.08.2026", True),  # 15 Temmuz tatil, 16.07-12.08 arası 20 gün
     ("10.07.2026", "07.08.2026", False),  # bütünlemenin son günü
     ("17.08.2026", "11.09.2026", True), ("25.08.2026", "21.09.2026", False),
     ("05.07.2027", "02.08.2027", True), ("25.06.2027", "23.07.2027", False),
     ("03.07.2028", "28.07.2028", False)],
)  # fmt: skip
def test_staj_donemi_sinirlari(ilk, son, beklenen):
    assert dogru_mu(26, baslama_tarihi=ilk, bitis_tarihi=son) is beklenen


def test_bitis_siniri_bilinmeyen_yil_not_duser():
    s = sonuc(26, baslama_tarihi="05.07.2027", bitis_tarihi="02.08.2027")
    assert any("yayımlanmadığı" in n for n in s.notlar)
    assert not sonuc(26, baslama_tarihi="03.07.2028", bitis_tarihi="28.07.2028").emin


def test_giriste_onay_maddesi_yok_ve_gerekcede_kisisel_bilgi_yok():
    maddeler = [s.madde for s in denetle(belge(), Asama.GIRIS, bugun=BUGUN)]
    assert maddeler == [*range(1, 19), 26]
    b = belge(tc_kimlik_no="12345678901", ogrenci_ad_soyad="Gizli1", ogrenci_eposta="gizli")
    metin = " ".join(s.gerekce for s in denetle(b, bugun=BUGUN)).lower()
    assert "12345678901" not in metin and "gizli" not in metin


def test_sorunlu_alanlar():
    assert sonuc(4, ogrenci_telefon="").sorunlu_alanlar == ("ogrenci_telefon",)
    assert sonuc(12, bitis_tarihi="").sorunlu_alanlar == ("bitis_tarihi",)
    assert sonuc(4).sorunlu_alanlar == ()


def test_uc_tarihler_hata_vermez():
    assert not dogru_mu(21, baslama_tarihi="01.01.0001")
    assert not dogru_mu(26, bitis_tarihi="31.12.9999")
