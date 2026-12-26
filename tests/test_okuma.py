"""Belgenin okunması. Model taklittir; okuma başarısı burada ölçülmez."""

import base64
import json
from datetime import date

import pytest
from sahte_model import BOS_KASE, VAR, YOK, SahteGemini, okuma
from test_pdf_inceleme import KASE_YERI, ekle, maddeler, resim, tara
from test_web import FORM, hazirla, karar, ortam, yukle  # noqa: F401

from ek1surec.okuma import GeminiOkuyucu, OkumaHatasi, yaniti_dogrula
from ek1surec.on_denetim import on_denetle
from ek1surec.pdf_dosyasi import PdfBulgusu


def denet(form=FORM, onay="2026-06-10", bulgu=None, **okunan):
    gun = date(2026, 6, 10)
    liste = on_denetle(form, onay, gun, gun, bulgu or PdfBulgusu(), None, yaniti_dogrula(okuma(form, **okunan)))
    assert len(liste) == 25
    return {m["madde"]: m for m in liste}


# --- Kararlar ---


def test_kayitla_ayni_belge():
    m = denet()
    assert {x["karar"] for x in m.values()} == {"doğru"}
    # Kaşe ve imzaya üye her zaman kendisi bakar
    assert {no for no, x in m.items() if not x["emin"]} == {19, 20, 22}


def test_yazim_farki_fark_sayilmaz():
    alanlar = {"firma_adi": "ÖRNEK  YAZILIM AŞ", "baslama_tarihi": "3 Ağustos 2026", "yurt_disi": "Hayır",
               "ogrenci_telefon": "0555-000-0000", "faaliyet_alani": "YAZILIM"}  # fmt: skip
    assert {no for no, x in denet(alanlar=alanlar).items() if not x["emin"]} == {19, 20, 22}


def test_belgede_degistirilen_deger():
    m = denet(alanlar={"bitis_tarihi": "04.09.2026", "ogrenci_no": "20231020304"})
    assert m[1]["karar"] == m[26]["karar"] == "yanlış" and m[12]["karar"] == "doğru"
    for no in (1, 12, 26):
        assert not m[no]["emin"] and any("farklı" in n for n in m[no]["notlar"])


def test_okunamayan_alan_kayda_gore_karar_alir():
    m = denet(alanlar={"firma_adi": None})
    assert m[5]["karar"] == "doğru" and not m[5]["emin"] and "okunamadı" in m[5]["notlar"][0]


def test_kase_istisnasi():
    form = FORM | {"firma_telefon": "", "yetkili_telefon": ""}
    assert denet(form)[7]["karar"] == denet(form)[18]["karar"] == "yanlış"
    m = denet(form, yetkili_kasesi=BOS_KASE | {"telefon": "0200 000 00 00"})
    assert m[7]["karar"] == m[18]["karar"] == "doğru"
    assert not m[7]["emin"] and m[18]["emin"]
    assert denet(form, firma_kasesi=BOS_KASE | {"telefon": "0200 000 00 00"})[7]["emin"]


@pytest.mark.parametrize(
    "sag, baslik, beklenen",
    [("EK-1", "(Yaz stajı)", "doğru"), ("EK - 1", "(YAZ STAJI)", "doğru"), ("EK-1", "(Dönem İçi)", "yanlış"),
     ("EK-1A", "(Yaz stajı)", "yanlış"), ("EK-1A", "(DÖNEM İÇİ)", "yanlış"), (None, "(Yaz stajı)", "incelenmedi")],
)  # fmt: skip
def test_belge_turu(sag, baslik, beklenen):
    assert denet(belge_turu={"sag_ust": sag, "baslik": baslik})[0]["karar"] == beklenen


@pytest.mark.parametrize(
    "tarih, no, beklenen",
    [("", "00", "doğru"), ("-", "00", "doğru"), ("01.06.2026", "01", "doğru"), ("", "01", "yanlış"),
     ("14/07/2026", "00", "yanlış"), ("karışık", "00", "yanlış"), (None, "00", "incelenmedi")],
)  # fmt: skip
def test_baslik_kutusu(tarih, no, beklenen):
    kutu = okuma(FORM)["baslik_kutusu"] | {"revizyon_tarihi": tarih, "revizyon_no": no}
    assert denet(baslik_kutusu=kutu)[25]["karar"] == beklenen


def test_kase_ve_imza():
    m = denet(kase=YOK, yetkili_imza=VAR | {"yapistirilmis": True}, ogrenci_imza=VAR | {"islak": False})
    assert [m[no]["karar"] for no in (19, 20, 22)] == ["yanlış"] * 3
    assert "görünmüyor" in m[19]["gerekce"] and "yapıştırılmış" in m[20]["gerekce"] and "ıslak" in m[22]["gerekce"]


def test_onay_tarihi_belgeden_okunur():
    m = denet(onay="2026-06-10", **{"onay_tarihi": "12.06.2026"})[21]
    assert m["karar"] == "yanlış" and "farklı" in m["notlar"][0]  # yüklemeden sonra
    assert denet(onay_tarihi="")[21]["karar"] == "yanlış"
    assert denet(onay_tarihi=None)[21]["karar"] == "doğru"


def test_bos_kutu_modelden_once_gelir():
    m = denet(bulgu=PdfBulgusu(basilmamis=True, bos_kutular=("firma_imza_kase", "ogrenci_onayi")))
    assert all(m[no]["karar"] == "yanlış" and m[no]["emin"] for no in (19, 20, 21, 22))


# --- Bağlantı ---


@pytest.fixture
def gemini():
    s = SahteGemini()
    yield s
    s.kapat()


def test_istek_ve_yanit(gemini):
    gemini.yazi = json.dumps(okuma(FORM))
    assert yaniti_dogrula(GeminiOkuyucu("gizli", adres=gemini.adres)(b"resim")) == okuma(FORM)
    basliklar, govde = gemini.istekler[0]
    assert {k.lower(): v for k, v in basliklar.items()}["x-goog-api-key"] == "gizli"
    assert govde["store"] is False and base64.b64decode(govde["input"][0]["data"]) == b"resim"
    assert "gizli" not in json.dumps(govde)


@pytest.mark.parametrize("kod, metin", [(429, "sınırı doldu"), (400, "kod 400"), (503, "kod 503")])
def test_hata_kodlari(gemini, kod, metin):
    gemini.kod = kod
    with pytest.raises(OkumaHatasi, match=metin) as hata:
        GeminiOkuyucu("gizli", adres=gemini.adres)(b"")
    assert "gizli" not in str(hata.value)


@pytest.mark.parametrize("yazi", ["", "merhaba", "[]", "{}", json.dumps(okuma(FORM) | {"kase": "var"})])
def test_bozuk_yanit(gemini, yazi):
    gemini.yazi = yazi
    with pytest.raises(OkumaHatasi):
        yaniti_dogrula(GeminiOkuyucu("gizli", adres=gemini.adres)(b""))


def test_sunucu_yoksa():
    with pytest.raises(OkumaHatasi, match="ulaşılamadı"):
        GeminiOkuyucu("gizli", adres="http://127.0.0.1:9/")(b"")


# --- Akışta ---


def model_tak(ortam, yanit):  # noqa: F811
    cagri = []

    def okuyucu(jpeg):
        assert jpeg[:2] == b"\xff\xd8"
        cagri.append(1)
        if isinstance(yanit, Exception):
            raise yanit
        return yanit

    ortam.app.extensions["ek1_surec"].okuyucu = okuyucu
    return cagri


def test_akis(ortam):  # noqa: F811
    cagri = model_tak(ortam, okuma(FORM, alanlar={"firma_adi": "Başka A.Ş."}))
    ogr, ogr2, uye = ortam.istemci("ogr"), ortam.istemci("ogr2"), ortam.istemci("uye")
    kimlik = hazirla(ogr)
    adres = f"/api/belgeler/{kimlik}/oku"
    assert ogr.post(adres).get_json()["okundu"] and not cagri  # henüz dosya yok
    yukle(ogr, kimlik, tara(), "2026-06-10")
    assert ogr2.post(adres).status_code == 404
    for c in (ogr, uye):  # ikinci kez okunmaz
        assert c.post(adres).get_json() == {"okundu": True, "neden": ""}
    assert len(cagri) == 1
    i, m = maddeler(uye, kimlik)
    assert i["yukleme"]["okundu"] and i["okuma_acik"]
    assert m[5]["okunan"] == "Başka A.Ş." and m[5]["kayit"] == FORM["firma_adi"] and not m[2]["okunan"]
    assert not any(x["karar"] == "incelenmedi" for x in m.values())


@pytest.mark.parametrize("model", [None, OkumaHatasi("Yapay zekânın ücretsiz kullanım sınırı doldu."), {}])
def test_okunamazsa_komisyona_kalir(ortam, model):  # noqa: F811
    if model is not None:
        model_tak(ortam, model)
    ogr, uye = ortam.istemci("ogr"), ortam.istemci("uye")
    kimlik = hazirla(ogr)
    yukle(ogr, kimlik, tara(), "2026-06-10")
    yanit = ogr.post(f"/api/belgeler/{kimlik}/oku")
    assert yanit.status_code == 200 and not yanit.get_json()["okundu"] and yanit.get_json()["neden"]
    i, m = maddeler(uye, kimlik)
    assert {no for no, x in m.items() if x["karar"] == "incelenmedi"} == {0, 19, 20, 22, 25}
    assert karar(uye, kimlik, i, True).status_code == 204


def test_okurken_karar_verilirse_okuma_yazilmaz(ortam):  # noqa: F811
    ogr, uye = ortam.istemci("ogr"), ortam.istemci("uye")
    kimlik = hazirla(ogr)
    yukle(ogr, kimlik, tara(), "2026-06-10")
    i, _ = maddeler(uye, kimlik)

    def okuyucu(jpeg):
        assert karar(uye, kimlik, i, True).status_code == 204
        return okuma(FORM)

    ortam.app.extensions["ek1_surec"].okuyucu = okuyucu
    uye.post(f"/api/belgeler/{kimlik}/oku")
    assert not uye.get(f"/api/belgeler/{kimlik}").get_json()["yukleme"]["okundu"]


def test_yapistirma_bulgusu_okumadan_sonra_da_kalir(ortam):  # noqa: F811
    model_tak(ortam, okuma(FORM))
    ogr, uye = ortam.istemci("ogr"), ortam.istemci("uye")
    kimlik = hazirla(ogr)
    yukle(ogr, kimlik, ekle(tara(), (resim(), KASE_YERI)), "2026-06-10")
    ogr.post(f"/api/belgeler/{kimlik}/oku")
    _, m = maddeler(uye, kimlik)
    assert any("ayrıca eklenmiş" in n for n in m[19]["notlar"]) and not m[19]["emin"]


def test_anahtar_ayari(monkeypatch, tmp_path):
    from ek1web import varsayilan_uygulama

    monkeypatch.setenv("EK1_VERI", str(tmp_path))
    for ad in ("VERCEL", "POSTGRES_URL", "EK1_MODEL"):
        monkeypatch.delenv(ad, raising=False)
    for deger, acik in (("", False), ("anahtar", True)):
        monkeypatch.setenv("GEMINI_API_KEY", deger)
        assert (varsayilan_uygulama().extensions["ek1_surec"].okuyucu is not None) is acik
