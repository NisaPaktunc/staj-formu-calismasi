"""Denetim raporu, karar özeti, kurallar sayfası ve hata sayfaları."""

import re
from datetime import datetime
from io import BytesIO
from pathlib import Path

import pytest
from pypdf import PdfReader
from test_web import FORM, Ortam, hazirla, karar, yukle

from ek1denetim import VARSAYILAN
from ek1denetim.belge import TURKIYE
from ek1pdf import ETKIN_SABLON
from ek1surec.modeller import BelgeKaydi, Durum, KomisyonKarari, Yukleme
from ek1surec.on_denetim import MADDELER
from ek1surec.ornekler import taranmis_pdf
from ek1surec.rapor import rapor_uret
from ek1surec.yerel_depo import YerelDepo

KOK = Path(__file__).parent.parent


@pytest.fixture
def ortam(tmp_path):
    return Ortam(YerelDepo(tmp_path / "veri"))


def metin(pdf: bytes) -> str:
    return " ".join(" ".join(s.extract_text() for s in PdfReader(BytesIO(pdf)).pages).split())


def test_rapor(ortam):
    ogr, ogr2, uye = (ortam.istemci(ad) for ad in ("ogr", "ogr2", "uye"))
    kimlik = hazirla(ogr)
    pdf = taranmis_pdf(FORM, datetime(2026, 6, 9).date(), None, 1)
    assert yukle(ogr, kimlik, pdf).status_code == 204
    adres = f"/api/belgeler/{kimlik}/rapor"
    assert ogr.get(adres).status_code == 404  # karar yok
    inceleme = uye.post(f"/api/belgeler/{kimlik}/incele").get_json()
    assert karar(uye, kimlik, inceleme, False, "Kaşe <yok> & silik.", **{"19": False}).status_code == 204

    # Öğrenci sonradan bilgisini değiştirse de rapor, karar verilen yüklemeyi anlatır
    ogr.put(f"/api/belgeler/{kimlik}/degerler", json=FORM | {"firma_adi": "Sonraki Firma"})
    for c in (ogr, uye):
        yazi = metin(c.get(adres).data)
        assert "Düzeltme istendi" in yazi and "Kaşe <yok> & silik." in yazi and "UYE" in yazi
        assert FORM["firma_adi"] in yazi and "Sonraki Firma" not in yazi
        assert all(ad in yazi for ad in MADDELER.values())
        for gizli in ("tc_kimlik_no", "ogrenci_telefon", "ogrenci_eposta", "yetkili_eposta"):
            assert FORM[gizli] not in yazi
    assert ogr2.get(adres).status_code == 404


def test_raporda_uzun_ve_yazilamayan_aciklama():
    zaman = datetime(2026, 6, 10, tzinfo=TURKIYE)
    on = [{"madde": no, "karar": "incelenmedi", "gerekce": "Bakın."} for no in MADDELER]
    y = Yukleme("y", "b", zaman, "", {}, on)
    k = KomisyonKarari("k", "b", "y", "u", "Üye", False, {}, False, "😀 ışığı\n" + "a" * 3900, zaman)
    yazi = metin(rapor_uret(BelgeKaydi("b", "s", Durum.DUZELTME, {}, zaman, (y,), (k,)), k))
    assert "? ışığı" in yazi and "karar verilmedi" in yazi and "uygun bulunmadı" in yazi


def test_istatistik(ortam):
    ogr, uye = ortam.istemci("ogr"), ortam.istemci("uye")
    assert ogr.get("/api/istatistik").status_code == 403
    bos = uye.get("/api/istatistik").get_json()
    assert bos["onay"] == bos["duzeltme"] == 0 and len(bos["maddeler"]) == 25

    kimlik = hazirla(ogr)
    yukle(ogr, kimlik, taranmis_pdf(FORM, datetime(2026, 6, 9).date(), None, 1))
    inceleme = uye.post(f"/api/belgeler/{kimlik}/incele").get_json()
    # 5: ön karar doğru, üye yanlış der. 19: ön karar yok.
    karar(uye, kimlik, inceleme, False, "Düzeltin.", **{"5": False, "19": False})
    ozet = uye.get("/api/istatistik").get_json()
    m = {m["madde"]: m for m in ozet["maddeler"]}
    assert (ozet["onay"], ozet["duzeltme"]) == (0, 1)
    assert (m[5]["yanlis"], m[5]["karsilastirilan"], m[5]["uyusan"]) == (1, 1, 0)
    assert (m[1]["yanlis"], m[1]["karsilastirilan"], m[1]["uyusan"]) == (0, 1, 1)
    assert (m[19]["yanlis"], m[19]["karsilastirilan"]) == (1, 0)


def test_hata_mesajlari_turkce(ortam):
    @ortam.app.get("/api/bozuk")
    def bozuk():
        raise RuntimeError

    c = ortam.istemci()
    assert c.get("/api/yok").get_json() == {"hata": "Aranan bulunamadı."}
    yanit = c.get("/olmayan-sayfa")
    assert yanit.status_code == 404 and "Bu sayfa açılamadı" in yanit.get_data(as_text=True)

    yanit = c.get("/api/bozuk")
    assert yanit.status_code == 500 and "Sunucuda beklenmeyen" in yanit.get_json()["hata"]


def test_kurallar_sayfasi_kodla_uyumlu():
    sayfa = (KOK / "ek1web" / "static" / "kurallar.html").read_text(encoding="utf-8")
    basliklar = {int(no): ad for no, ad in re.findall(r'<details id="m(\d+)"><summary>\1\. (.*?)</summary>', sayfa)}
    assert basliklar == MADDELER

    def madde(no):
        return re.search(rf'<details id="m{no}">(.*?)</details>', sayfa)[1]

    ayar = VARSAYILAN
    assert f"en erken {ayar.ilk_giris_yili}" in madde(1) and FORM["ogrenci_no"][4:9] in madde(1)
    assert f"en az {ayar.teslim_gun_sayisi} gün önce" in madde(21)
    assert f"tam {ayar.staj_is_gunu} iş günü" in madde(26)
    assert ETKIN_SABLON.rsplit("-", 1)[0] in madde(25)
