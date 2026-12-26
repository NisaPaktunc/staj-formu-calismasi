"""Yüklenen PDF'in yapısı ve belgeler arası karşılaştırma. Bütün belgeler uydurmadır."""

from datetime import date, datetime
from io import BytesIO

import pytest
from PIL import Image, ImageDraw
from pypdf import PdfReader, PdfWriter
from pypdf.annotations import Rectangle
from pypdf.generic import NameObject
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas
from test_web import FORM, hazirla, karar, ortam, yukle  # noqa: F401

from ek1denetim.belge import TURKIYE
from ek1pdf import pdf_uret, sablon_oku
from ek1surec.on_denetim import formdaki_degerler
from ek1surec.ornekler import taranmis_pdf
from ek1surec.pdf_dosyasi import pdf_incele

ASIL = pdf_uret(formdaki_degerler(FORM))
KASE_YERI, IMZA_YERI = (400, 365, 100, 35), (180, 212, 80, 25)


def incele(pdf, beklenen=ASIL):
    return pdf_incele(pdf, lambda: beklenen)


def resim(renk="blue"):
    r = Image.new("RGB", (200, 70), "white")
    ImageDraw.Draw(r).ellipse((10, 10, 190, 60), outline=renk, width=6)
    return r


def ekle(pdf, *resimler, grupta=False):
    """Hazır PDF'in üstüne resim yapıştırır; `grupta` ise iç içe ve ölçekli bir grup içinde."""
    katman = BytesIO()
    t = canvas.Canvas(katman, pagesize=(595.32, 841.92))
    for r, (x, y, en, boy) in resimler:
        if grupta:
            t.beginForm("grup", 0, 0, 2000, 2000)
            t.drawImage(ImageReader(r), x * 2, y * 2, en * 2, boy * 2)
            t.endForm()
            t.scale(0.5, 0.5)
            t.doForm("grup")
        else:
            t.drawImage(ImageReader(r), x, y, en, boy)
    t.save()
    y = PdfWriter(clone_from=BytesIO(pdf))
    y.pages[0].merge_page(PdfReader(katman).pages[0])
    return yaz(y)


def yaz(yazici):
    cikti = BytesIO()
    yazici.write(cikti)
    return cikti.getvalue()


def tara(tohum=1, form=FORM):
    return taranmis_pdf(form, date(2026, 6, 10), ["ÖRNEK YAZILIM A.Ş."], tohum)


def test_imzasiz_cikti():
    b = incele(ASIL)
    assert b.basilmamis and set(b.bos_kutular) == {"firma_imza_kase", "ogrenci_onayi"}
    assert not b.eklenenler and not b.farkli_hucreler


def test_yazi_tipinin_adi_dosyada_gorunmese_de_basilmamis_anlasilir():
    """Başka programla kaydedilen dosyada yazı tipi adı sıkıştırılmış olabilir."""
    y = PdfWriter(clone_from=BytesIO(ASIL))
    for f in y.pages[0]["/Resources"]["/Font"].values():
        f.get_object()[NameObject("/BaseFont")] = NameObject("/Baska")
    y.compress_identical_objects()
    assert incele(yaz(y).replace(b"LiberationSerif", b"BaskaYaziTipi__")).basilmamis


@pytest.mark.parametrize("grupta", [False, True])
def test_yapistirilmis_resim(grupta):
    b = incele(ekle(ASIL, (resim(), KASE_YERI), grupta=grupta))
    assert set(b.eklenenler) == {"firma_imza_kase"} and b.bos_kutular == ("ogrenci_onayi",)


def test_bilgisayarda_cizilmis_isaret():
    y = PdfWriter(clone_from=BytesIO(ASIL))
    isaret = Rectangle(rect=(180, 212, 260, 237))
    isaret[NameObject("/Subtype")] = NameObject("/Stamp")
    y.add_annotation(0, isaret)
    assert incele(yaz(y)).eklenenler == {"ogrenci_onayi": []}


def test_taranmis_belge_temizdir():
    b = incele(tara())
    assert not (b.basilmamis or b.eklenenler or b.bos_kutular or b.farkli_hucreler)


def test_metin_katmani_eklenmis_tarama_basilmamis_sayilmaz():
    katman = BytesIO()
    t = canvas.Canvas(katman, pagesize=(595.32, 841.92))
    yazi = t.beginText(50, 700)
    yazi.setTextRenderMode(3)  # görünmez: tarama uygulamasının okuduğu yazı
    yazi.textLine("ORN.FR.0001 " + FORM["ogrenci_no"])
    t.drawText(yazi)
    t.save()
    y = PdfWriter(clone_from=BytesIO(tara()))
    y.pages[0].merge_page(PdfReader(katman).pages[0])
    assert not incele(yaz(y)).basilmamis


def test_taramanin_ustune_yapistirilmis_resim():
    b = incele(ekle(tara(), (resim(), IMZA_YERI)))
    assert set(b.eklenenler) == {"ogrenci_onayi"} and not b.basilmamis


def test_seritlere_bolunmus_tarama_yapistirma_sayilmaz():
    serit = Image.new("RGB", (600, 20), "white")
    katman = BytesIO()
    t = canvas.Canvas(katman, pagesize=(595.32, 841.92))
    for i in range(42):
        t.drawImage(ImageReader(serit), 0, i * 20, 595, 20)
    t.save()
    assert incele(katman.getvalue()).eklenenler == {}


def test_eski_cikti_hucreleri():
    assert incele(ASIL, pdf_uret(formdaki_degerler(FORM | {"firma_adi": "Başka A.Ş."}))).farkli_hucreler == ("firma_adi",)


def test_sablon_kutulari_bos():
    assert set(sablon_oku().bos_kalacak) >= {"firma_imza_kase", "ogrenci_onayi"}


# --- Akışta ---


def maddeler(uye, kimlik):
    i = uye.post(f"/api/belgeler/{kimlik}/incele").get_json()
    return i, {m["madde"]: m for m in i["maddeler"]}


def test_bos_imza_kutusu_yanlistir(ortam):  # noqa: F811
    ogr, uye = ortam.istemci("ogr"), ortam.istemci("uye")
    kimlik = hazirla(ogr)
    assert yukle(ogr, kimlik, ASIL, "2026-06-10").status_code == 204
    # Öğrenci, komisyon açmadan sorunu görür
    assert len(ogr.get(f"/api/belgeler/{kimlik}").get_json()["yukleme"]["eksikler"]) == 4
    _, m = maddeler(uye, kimlik)
    assert {no for no, x in m.items() if x["karar"] == "yanlış"} == {19, 20, 21, 22}


def test_ayni_kase_baska_belgede(ortam):  # noqa: F811
    ogr, ogr2, uye = ortam.istemci("ogr"), ortam.istemci("ogr2"), ortam.istemci("uye")
    ilk, ikinci = hazirla(ogr), hazirla(ogr2)
    yukle(ogr, ilk, ekle(tara(1), (resim(), KASE_YERI)))
    _, m = maddeler(uye, ilk)
    assert not any("birebir" in n for n in m[19]["notlar"]) and any("ayrıca eklenmiş" in n for n in m[19]["notlar"])
    yukle(ogr2, ikinci, ekle(tara(2), (resim(), KASE_YERI), (resim("red"), IMZA_YERI)))
    for kimlik in (ilk, ikinci):  # önce yüklenen belgede de görünür
        i, m = maddeler(uye, kimlik)
        assert [no for no in (19, 20, 22) if any("birebir" in n for n in m[no]["notlar"])] == [19, 20]
        assert i["uyarilar"] == []


def test_ayni_dosya_baska_belgede(ortam):  # noqa: F811
    ogr, ogr2, uye = ortam.istemci("ogr"), ortam.istemci("ogr2"), ortam.istemci("uye")
    ilk, ikinci = hazirla(ogr), hazirla(ogr2)
    yukle(ogr, ilk, tara())
    yukle(ogr2, ikinci, tara())
    i, _ = maddeler(uye, ilk)
    assert [u["belge"] for u in i["uyarilar"]] == [ikinci]


def test_duzeltilmemis_ya_da_eski_dosya_geri_cevrilir(ortam):  # noqa: F811
    ogr, uye = ortam.istemci("ogr"), ortam.istemci("uye")
    kimlik = hazirla(ogr)
    yukle(ogr, kimlik, tara(), "2026-06-10")
    i, _ = maddeler(uye, kimlik)
    karar(uye, kimlik, i, False, "Düzeltin.")
    assert "aynısı" in yukle(ogr, kimlik, tara(), "2026-06-10").get_json()["hata"]
    ogr.put(f"/api/belgeler/{kimlik}/degerler", json=FORM | {"firma_adi": "Yeni A.Ş."})
    ogr.post(f"/api/belgeler/{kimlik}/pdf")
    assert "önceki çıktı" in yukle(ogr, kimlik, tara(), "2026-06-09").get_json()["hata"]
    assert yukle(ogr, kimlik, tara(3), "2026-06-10").status_code == 204


def test_yanlis_bildirilen_onay_tarihi_icin_ayni_dosya_yuklenir(ortam):  # noqa: F811
    ogr, uye = ortam.istemci("ogr"), ortam.istemci("uye")
    kimlik = hazirla(ogr)
    yukle(ogr, kimlik, tara(), "2026-06-01")
    i, m = maddeler(uye, kimlik)
    assert not m[21]["emin"] and "hazırlandığı günden" in m[21]["notlar"][0]
    karar(uye, kimlik, i, False, "Onay tarihi yanlış.")
    assert yukle(ogr, kimlik, tara(), "2026-06-10").status_code == 204
    _, m = maddeler(uye, kimlik)
    assert m[21]["emin"] and not m[21]["notlar"]


def test_cakisan_stajlar_ve_gec_basvuru(ortam):  # noqa: F811
    ogr, ogr2, uye = ortam.istemci("ogr"), ortam.istemci("ogr2"), ortam.istemci("uye")
    ilk, ikinci, baskasi = hazirla(ogr), hazirla(ogr, FORM | {"firma_adi": "İkinci A.Ş."}), hazirla(ogr2)
    yukle(ogr, ilk, tara(1))
    yukle(ogr2, baskasi, tara(2))
    assert maddeler(uye, ilk)[0]["uyarilar"] == []
    ortam.simdi = datetime(2026, 7, 21, 12, tzinfo=TURKIYE)
    yukle(ogr, ikinci, tara(3))
    i, _ = maddeler(uye, ilk)
    assert [u["belge"] for u in i["uyarilar"]] == [ikinci] and "İkinci A.Ş." in i["uyarilar"][0]["metin"]
    i, _ = maddeler(uye, ikinci)
    assert [u["belge"] for u in i["uyarilar"]] == [ilk, None] and "20.07.2026" in i["uyarilar"][1]["metin"]


def test_eski_yerel_kayit_dosyasi_acilir(tmp_path):
    import sqlite3

    from ek1surec import yerel_depo

    vt = sqlite3.connect(tmp_path / "ek1.sqlite3")
    vt.executescript(yerel_depo.SEMA.replace(",\n  izler text not null default '{}', okuma text", ""))
    vt.close()
    for _ in range(2):
        yerel_depo.YerelDepo(tmp_path)
    sutunlar = sqlite3.connect(tmp_path / "ek1.sqlite3").execute("pragma table_info(yukleme)").fetchall()
    assert {"izler", "okuma"} <= {s[1] for s in sutunlar}
