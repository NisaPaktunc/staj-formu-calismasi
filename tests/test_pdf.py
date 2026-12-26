import re
from io import BytesIO

import pytest
from ortak import TEMEL
from pypdf import PdfReader

from ek1pdf import BIRLESIK, YazilamayanAlan, pdf_uret, sablon_oku

DEGERLER = {k: v for k, v in TEMEL.items() if isinstance(v, str)} | {
    "uyruk": "T.C.", "dogum_tarihi": "01.01.2005", "faks": "0200 000 00 09",
    "onceki_stajlar": "20 gün, yaz stajı",
}  # fmt: skip


def metin(pdf: bytes) -> str:
    return re.sub(r"\s+", " ", PdfReader(BytesIO(pdf)).pages[0].extract_text())


def yazilanlar(pdf: bytes, sablon):
    """Şablona eklenen yazı tipiyle yazılmış parçalar: (x, üstten y, metin)"""
    bulunan = []

    def ziyaret(yazi, cm, tm, font, _):
        if yazi.strip() and font and "LiberationSerif" in str(font.get("/BaseFont")):
            x = tm[4] * cm[0] + cm[4]
            y = tm[5] * cm[3] + cm[5]
            bulunan.append((x, 841.92 - y, yazi.strip()))

    PdfReader(BytesIO(pdf)).pages[0].extract_text(visitor_text=ziyaret)
    return bulunan


def test_sablon_beklenen_form():
    s = sablon_oku()
    sayfalar = PdfReader(BytesIO(s.pdf)).pages
    assert len(sayfalar) == 1
    for isaret in s.taninma:
        assert isaret in sayfalar[0].extract_text()


def test_her_deger_kendi_hucresinde_ve_imza_yerleri_bos():
    s = sablon_oku()
    parcalar = yazilanlar(pdf_uret(DEGERLER, ornek=False), s)
    for hucre, (sol, ust, sag, alt) in s.hucreler.items():
        beklenen = " / ".join(DEGERLER[a] for a in BIRLESIK.get(hucre, (hucre,)))
        icinde = " ".join(m for x, y, m in parcalar if sol <= x < sag and ust < y < alt)
        assert icinde.replace(" ", "") == beklenen.replace(" ", ""), hucre
    for sol, ust, sag, alt in s.bos_kalacak.values():
        assert not [m for x, y, m in parcalar if sol <= x < sag and ust < y < alt]


def test_ornek_isareti():
    assert "ÖRNEK BELGE" in metin(pdf_uret({}))
    assert "ÖRNEK BELGE" not in metin(pdf_uret({}, ornek=False))


def test_turkce_harfler():
    assert "ĞÜŞİÖÇ ğüşıöç" in metin(pdf_uret({"yetkili_ad_soyad": "ĞÜŞİÖÇ ğüşıöç"}))


def test_doldurma_kutulari_kalmaz():
    sayfa = PdfReader(BytesIO(pdf_uret({}))).pages[0]
    assert all(a.get_object()["/Subtype"] != "/Widget" for a in sayfa.get("/Annots", []))


@pytest.mark.parametrize("deger", ["a" * 400, "名前", "😀"])
def test_yazilamayan_deger_kirpilmaz(deger):
    with pytest.raises(YazilamayanAlan) as hata:
        pdf_uret({"firma_adi": deger})
    assert hata.value.alanlar == ("firma_adi",)
