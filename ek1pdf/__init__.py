"""Boş EK-1 şablonunu doldurur. İmza, kaşe ve onay yerleri boş kalır.

Şablon değişirse `sablonlar/` klasörüne yeni PDF ve aynı adlı JSON eklenir,
`ETKIN_SABLON` değiştirilir. Kod aynı kalır.
"""

import json
from dataclasses import dataclass
from functools import lru_cache
from importlib.resources import files
from io import BytesIO

from pypdf import PdfReader, PdfWriter
from pypdf.generic import ArrayObject, NameObject
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

ETKIN_SABLON = "ORN.FR.0001-00"

YAZI = "LiberationSerif"
EN_BUYUK_PUNTO = 10.0
EN_KUCUK_PUNTO = 5.5
SATIR_ARALIGI = 1.08
BOSLUK = 3.0  # hücrenin sağında ve solunda

# Şablonda iki bilginin birlikte yazıldığı hücreler
BIRLESIK = {
    "tc_ve_uyruk": ("tc_kimlik_no", "uyruk"),
    "ogrenci_iletisim": ("ogrenci_eposta", "ogrenci_telefon"),
}

_KAYNAK = files(__package__)


class YazilamayanAlan(ValueError):
    """Değer hücreye sığmıyor ya da yazı tipinde olmayan bir karakter içeriyor."""

    def __init__(self, alanlar: tuple[str, ...], neden: str):
        super().__init__(neden)
        self.alanlar = alanlar


@dataclass(frozen=True)
class Sablon:
    pdf: bytes
    hucreler: dict[str, list[float]]
    bos_kalacak: dict[str, list[float]]
    taninma: list[str]
    sayfa: list[float]  # en, boy
    diger_yerler: dict[str, list[float]]  # yalnızca inceleme ekranında gösterilir


@lru_cache
def sablon_oku(ad: str = ETKIN_SABLON) -> Sablon:
    klasor = _KAYNAK / "sablonlar"
    bilgi = json.loads((klasor / f"{ad}.json").read_text(encoding="utf-8"))
    return Sablon(
        pdf=(klasor / f"{ad}.pdf").read_bytes(),
        hucreler=bilgi["hucreler"],
        bos_kalacak=bilgi["bos_kalacak"],
        taninma=bilgi["taninma"],
        sayfa=bilgi["sayfa"],
        diger_yerler=bilgi["diger_yerler"],
    )


@lru_cache(maxsize=1)
def _yazi_tipi() -> TTFont:
    yazi = TTFont(YAZI, BytesIO((_KAYNAK / "yazi" / "LiberationSerif-Regular.ttf").read_bytes()))
    pdfmetrics.registerFont(yazi)
    return yazi


def _satirlara_bol(metin: str, punto: float, genislik: float, bolerek: bool) -> list[str] | None:
    def en(s: str) -> float:
        return pdfmetrics.stringWidth(s, YAZI, punto)

    satirlar = [""]
    for sozcuk in metin.split():
        aday = f"{satirlar[-1]} {sozcuk}".strip()
        if en(aday) <= genislik:
            satirlar[-1] = aday
            continue
        if satirlar[-1]:
            satirlar.append("")
        if en(sozcuk) <= genislik:
            satirlar[-1] = sozcuk
            continue
        if not bolerek:
            return None
        for harf in sozcuk:
            if en(satirlar[-1] + harf) > genislik:
                satirlar.append("")
            satirlar[-1] += harf
    return satirlar


def _yerlestir(metin: str, genislik: float, yukseklik: float) -> tuple[float, list[str]] | None:
    """Metnin sığdığı en büyük punto ve satırları.

    Sözcükler (ör. e-posta adresi) yalnızca en küçük puntoda bile sığmıyorsa bölünür.
    """
    for bolerek in (False, True):
        punto = EN_BUYUK_PUNTO
        while punto >= EN_KUCUK_PUNTO:
            satirlar = _satirlara_bol(metin, punto, genislik, bolerek)
            if satirlar and len(satirlar) * punto * SATIR_ARALIGI <= yukseklik:
                return punto, satirlar
            punto -= 0.25
    return None


def _hucreye_yaz(tuval: canvas.Canvas, sayfa_boyu: float, kutu: list[float], metin: str) -> bool:
    sol, ust, sag, alt = kutu
    if (yer := _yerlestir(metin, sag - sol - 2 * BOSLUK, alt - ust - 1)) is None:
        return False
    punto, satirlar = yer
    aralik = punto * SATIR_ARALIGI
    # Büyük harf yüksekliği puntonun yaklaşık üçte ikisidir; blok hücrede dikey ortalanır.
    ilk_taban = (ust + alt) / 2 - (len(satirlar) - 1) * aralik / 2 + punto * 0.33
    tuval.setFont(YAZI, punto)
    for i, satir in enumerate(satirlar):
        tuval.drawString(sol + BOSLUK, sayfa_boyu - ilk_taban - i * aralik, satir)
    return True


def _ornek_yazisi(tuval: canvas.Canvas, en: float, boy: float) -> None:
    tuval.saveState()
    tuval.setFont(YAZI, 120)
    tuval.setFillGray(0.5, alpha=0.16)
    # İmza ve kaşe kutularının üstünde kalır, mürekkep incelemesini bozmaz.
    tuval.drawCentredString(en / 2, boy - 390, "ÖRNEK")
    tuval.restoreState()
    # Soluk yazı taramada kaybolabilir; alttaki boşlukta okunur biçimde de yazar.
    tuval.setFont(YAZI, 11)
    tuval.drawCentredString(en / 2, 70, "ÖRNEK BELGE. Gösterim içindir, resmî işlemde kullanılamaz.")


def pdf_uret(degerler: dict[str, str], ornek: bool = True, sablon: Sablon | None = None) -> bytes:
    """Değerleri şablona yazar. Tarihler formda görüneceği gibi verilir.

    Boş değerin hücresi boş kalır. Yazılamayan değer kırpılmaz, YazilamayanAlan verir.
    """
    sablon = sablon or sablon_oku()
    karakterler = _yazi_tipi().face.charToGlyph
    yazici = PdfWriter(clone_from=PdfReader(BytesIO(sablon.pdf)))
    sayfa = yazici.pages[0]
    en, boy = float(sayfa.mediabox.width), float(sayfa.mediabox.height)

    katman = BytesIO()
    tuval = canvas.Canvas(katman, pagesize=(en, boy))
    if ornek:
        _ornek_yazisi(tuval, en, boy)
    for hucre, kutu in sablon.hucreler.items():
        alanlar = BIRLESIK.get(hucre, (hucre,))
        metin = " / ".join(d for a in alanlar if (d := " ".join((degerler.get(a) or "").split())))
        if not metin:
            continue
        if any(ord(k) not in karakterler for k in metin):
            raise YazilamayanAlan(alanlar, "Formda yazılamayan bir karakter var.")
        if not _hucreye_yaz(tuval, boy, kutu, metin):
            raise YazilamayanAlan(alanlar, "Formdaki yerine sığmıyor, kısaltın.")
    tuval.showPage()  # hiçbir şey yazılmadıysa da sayfa oluşsun
    tuval.save()
    sayfa.merge_page(PdfReader(katman).pages[0])

    # Şablonda kalan, forma bağlı olmayan doldurma kutuları bazı programlarda üstte görünür.
    if "/Annots" in sayfa:
        sayfa[NameObject("/Annots")] = ArrayObject(
            a for a in sayfa["/Annots"] if a.get_object().get("/Subtype") != "/Widget"
        )
    yazici.add_metadata({"/Title": "EK-1 Staj Kabul Formu"})
    cikti = BytesIO()
    yazici.write(cikti)
    return cikti.getvalue()
