"""Verilmiş bir kararın PDF raporu: sonuç, açıklama ve 25 maddenin ön kararı ile son kararı.

Kimlik numarası, telefon ve e-posta rapora yazılmaz.
"""

from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.platypus import Paragraph, SimpleDocTemplate, Table, TableStyle

from ek1denetim.belge import TURKIYE
from ek1denetim.bicimler import tarih_yaz
from ek1pdf import YAZI, yazi_tipi

from .modeller import BelgeKaydi, KomisyonKarari
from .on_denetim import INCELENMEDI, MADDELER, iso_tarih

ALT_YAZI = "Ön kararı sistem hazırlar, son karar komisyonundur. Ders projesi, deneme sürümü. Resmî işlemde kullanılamaz."
GRI, CIZGI, KIRMIZI = "#555555", "#bbbbbb", "#a3352b"

_METIN = ParagraphStyle("metin", fontName=YAZI, fontSize=10, leading=13)
_KUCUK = ParagraphStyle("kucuk", parent=_METIN, fontSize=8.5, leading=10.5)
_BASLIK = ParagraphStyle("baslik", parent=_METIN, fontSize=17, leading=22, spaceAfter=6)
_ARA = ParagraphStyle("ara", parent=_METIN, fontSize=12.5, leading=16, spaceBefore=10, spaceAfter=4)


def _yazi(metin: str, bicim: ParagraphStyle = _METIN, renk: str = "black") -> Paragraph:
    harfler = yazi_tipi().face.charToGlyph
    satirlar = ("".join(h if ord(h) in harfler else "?" for h in s) for s in metin.splitlines())
    return Paragraph(f'<font color="{renk}">{"<br/>".join(map(escape, satirlar))}</font>', bicim)


def _tarih(iso: str) -> str:
    return tarih_yaz(gun) if (gun := iso_tarih(iso)) else ""


def _alt_yazi(tuval, belge) -> None:
    tuval.setFont(YAZI, 8.5)
    tuval.setFillColor(GRI)
    tuval.drawString(18 * mm, 10 * mm, ALT_YAZI)
    tuval.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Sayfa {belge.page}")


def _madde_satiri(no: int, on_karar: dict, karar: KomisyonKarari) -> list[Paragraph]:
    son = {True: "doğru", False: "yanlış"}.get(karar.maddeler.get(no), "karar verilmedi")
    on = "yok" if on_karar["karar"] == INCELENMEDI else on_karar["karar"]
    return [
        _yazi(str(no), _KUCUK),
        _yazi(MADDELER[no], _KUCUK),
        _yazi(on, _KUCUK, KIRMIZI if on == "yanlış" else "black"),
        _yazi(son, _KUCUK, KIRMIZI if son == "yanlış" else "black"),
        _yazi("Sistem karar vermedi, komisyona bıraktı." if on == "yok" else on_karar["gerekce"], _KUCUK),
    ]


def rapor_uret(belge: BelgeKaydi, karar: KomisyonKarari) -> bytes:
    """Rapor, kararın verildiği yüklemeye göredir; öğrencinin sonraki değişiklikleri görünmez."""
    pdfmetrics.registerFont(yazi_tipi())
    sira, y = next((i, y) for i, y in enumerate(belge.yuklemeler, 1) if y.id == karar.yukleme_id)
    d = y.degerler
    zaman = karar.zaman.astimezone(TURKIYE)
    bilgiler = {
        "Öğrenci": f"{d.get('ogrenci_ad_soyad', '')}, {d.get('ogrenci_no', '')}",
        "Firma": d.get("firma_adi", ""),
        "Staj tarihleri": f"{_tarih(d.get('baslama_tarihi', ''))} - {_tarih(d.get('bitis_tarihi', ''))}",
        "Yükleme": f"{sira}. yükleme, {tarih_yaz(y.zaman.astimezone(TURKIYE).date())}",
        "Karar veren": f"{karar.uye_adi}, {tarih_yaz(zaman.date())} {zaman:%H:%M}",
        "İşyeri": "Staja uygun bulundu" if karar.isyeri_uygun else "Staja uygun bulunmadı",
        "Belgeyi okuma": "Yapay zekâ belgeyi okudu" if y.okuma else "Ön kararlar, öğrencinin yazdığı bilgilere göre",
    }
    cizgi = ("LINEBELOW", (0, 0), (-1, -1), 0.5, CIZGI)
    ust = ("VALIGN", (0, 0), (-1, -1), "TOP")
    maddeler = {m["madde"]: m for m in y.on_denetim}
    baslik = [_yazi(s, _KUCUK, GRI) for s in ("No", "Madde", "Ön karar", "Komisyon", "Ön kararın gerekçesi")]
    icerik = [
        _yazi("EK-1 staj kabul formu denetim raporu", _BASLIK),
        _yazi("Sonuç: Belge onaylandı" if karar.onaylandi else "Sonuç: Düzeltme istendi", _ARA),
        Table(
            [[_yazi(ad, _METIN, GRI), _yazi(deger)] for ad, deger in bilgiler.items()],
            colWidths=[34 * mm, 140 * mm], style=TableStyle([cizgi, ust]),
        ),
        *([_yazi("Komisyonun açıklaması", _ARA), _yazi(karar.aciklama)] if karar.aciklama else []),
        _yazi("Maddeler", _ARA),
        Table(
            [baslik, *(_madde_satiri(no, maddeler[no], karar) for no in MADDELER)],
            colWidths=[10 * mm, 46 * mm, 17 * mm, 21 * mm, 80 * mm], repeatRows=1, style=TableStyle([cizgi, ust]),
        ),
    ]  # fmt: skip
    cikti = BytesIO()
    SimpleDocTemplate(
        cikti, pagesize=A4, title="EK-1 denetim raporu",
        leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=18 * mm,
    ).build(icerik, onFirstPage=_alt_yazi, onLaterPages=_alt_yazi)  # fmt: skip
    return cikti.getvalue()
