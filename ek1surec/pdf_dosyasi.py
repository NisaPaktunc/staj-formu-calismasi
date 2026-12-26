"""Yüklenen PDF'in incelenmesi ve sayfalarının resme çevrilmesi.

Burada yapay zekâ yoktur; yalnızca dosyanın iç yapısına bakılır.
"""

import ctypes
import hashlib
import re
import zlib
from collections.abc import Callable
from dataclasses import dataclass, field
from io import BytesIO
from threading import Lock

import pypdfium2 as pdfium
import pypdfium2.raw as pdfium_c
from PIL import ImageChops

from ek1pdf import sablon_oku

EN_BUYUK_DOSYA = 10 * 1024 * 1024
EN_COK_SAYFA = 5
RESIM_GENISLIGI = 1400
EN_BUYUK_YUKSEKLIK = 4200

# Küçük bir dosya açılınca gigabaytlarca yer tutabilir. Sınırlar 600 dpi A4 taramaya yeter.
EN_COK_PIKSEL = 40_000_000
EN_BUYUK_ACILMIS = 130 * 1024 * 1024  # tek veri parçası
EN_BUYUK_TOPLAM = 400 * 1024 * 1024
EN_COK_VERI = 20_000  # sıkıştırılmış parça
_PARCA = 256 * 1024

FORM_NO = "ORN.FR.0001"
IMZA_KUTULARI = ("firma_imza_kase", "ogrenci_onayi")
TARAMA_ALANI = 0.5  # sayfanın bu kadarını resimler kaplıyorsa belge taranmıştır
EKLENEN_EN_COK = 0.4  # eklenen imza ya da kaşe resmi sayfanın en çok bu kadarıdır
KUTU_PAYI = 20  # kaşe kutudan taşabilir (punto)
EN_KUCUK_RESIM = 10  # bundan küçük resimler tarama lekesi sayılır (punto)

# Bilgisayarda çizilen ya da basılan işaretler ve e-imza alanı (Widget)
_ISARETLER = {
    pdfium_c.FPDF_ANNOT_INK, pdfium_c.FPDF_ANNOT_STAMP, pdfium_c.FPDF_ANNOT_FREETEXT,
    pdfium_c.FPDF_ANNOT_LINE, pdfium_c.FPDF_ANNOT_POLYLINE, pdfium_c.FPDF_ANNOT_WIDGET,
}  # fmt: skip

_kilit = Lock()  # PDFium aynı anda birden fazla iş parçacığında kullanılamaz

Kutu = tuple[float, float, float, float]  # PDF ölçüsünde sol, alt, sağ, üst


class UygunsuzPdf(ValueError):
    pass


@dataclass(frozen=True)
class PdfBulgusu:
    """Dosyanın iç yapısında görülenler. Kesin kanıt değildir, komisyona not olarak gider."""

    basilmamis: bool = False  # yazılar hâlâ metin: çıktı alınıp taranmamış
    bos_kutular: tuple[str, ...] = ()  # basılmamış belgede üzerine hiçbir şey eklenmemiş kutular
    farkli_hucreler: tuple[str, ...] = ()  # basılmamış belgede kayıttan farklı yazan hücreler
    # Kutunun üzerine ayrıca eklenmiş resim ya da çizimler: kutu -> görüntülerin özeti
    eklenenler: dict[str, list[str]] = field(default_factory=dict)
    sayfa_izleri: list[str] = field(default_factory=list)  # dosyanın ve taranmış sayfanın özeti


def _ozet(veri: bytes) -> str:
    return hashlib.sha256(veri).hexdigest()


def _zlib_mi(bas: bytes) -> bool:
    return len(bas) == 2 and bas[0] & 15 == 8 and int.from_bytes(bas) % 31 == 0


def _boyut_denetle(veri: bytes) -> None:
    """Sıkıştırılmış parçaları belleğe almadan açar; çok büyüyen dosya PDFium'a hiç verilmez."""
    asiri = UygunsuzPdf("PDF'in içeriği çok büyük. Belgeyi daha düşük çözünürlükte tarayın.")
    # Üst üste sıkıştırma, açılmış boyutu aşağıdaki ölçümden gizler; tarayıcılar bunu yapmaz.
    for suzgecler in re.findall(rb"/Filter\s*\[([^\]]*)\]", veri):
        if len(re.findall(rb"/(?:FlateDecode|Fl|LZWDecode|LZW)\b", suzgecler)) > 1:
            raise asiri
    icerik, toplam, sayi = memoryview(veri), 0, 0
    for es in re.finditer(rb"stream[^\r\n]*(?:\r\n|\r|\n)", veri):
        bas = es.end()
        if not _zlib_mi(veri[bas : bas + 2]):
            continue
        if (sayi := sayi + 1) > EN_COK_VERI:
            raise asiri
        acici, boyut = zlib.decompressobj(), 0
        try:
            while not acici.eof:
                if not (girdi := acici.unconsumed_tail):
                    girdi = icerik[bas : bas + _PARCA]
                    bas += len(girdi)
                acilan = len(acici.decompress(girdi, _PARCA))
                boyut, toplam = boyut + acilan, toplam + acilan
                if boyut > EN_BUYUK_ACILMIS or toplam > EN_BUYUK_TOPLAM:
                    raise asiri
                if not girdi and not acilan:
                    break  # dosya bitti
        except zlib.error:
            pass  # bozuk parça


def _resim_boyutlarini_denetle(pdf: pdfium.PdfDocument) -> None:
    for sayfa in pdf:
        for _, resim in _resimler(sayfa):
            en, boy = resim.get_px_size()
            if en * boy > EN_COK_PIKSEL:
                raise UygunsuzPdf("PDF'teki resim çok büyük. Belgeyi daha düşük çözünürlükte tarayın.")


def _alan(k: Kutu) -> float:
    return max(0.0, k[2] - k[0]) * max(0.0, k[3] - k[1])


def _kutular(boy: float) -> dict[str, Kutu]:
    """İmza kutuları; şablondaki ölçüler sayfanın üstünden, PDF'inkiler altından başlar."""
    yerler = sablon_oku().bos_kalacak
    return {ad: (s, boy - alt, sag, boy - ust) for ad in IMZA_KUTULARI for s, ust, sag, alt in [yerler[ad]]}


def _icinde(k: Kutu, kutu: Kutu) -> bool:
    x, y = (k[0] + k[2]) / 2, (k[1] + k[3]) / 2
    return kutu[0] - KUTU_PAYI <= x <= kutu[2] + KUTU_PAYI and kutu[1] - KUTU_PAYI <= y <= kutu[3] + KUTU_PAYI


def _resimler(sayfa: pdfium.PdfPage) -> list[tuple[Kutu, pdfium.PdfImage]]:
    """Sayfadaki resimler ve sayfa üzerindeki yerleri."""
    liste = []
    for nesne in sayfa.get_objects(filter=[pdfium_c.FPDF_PAGEOBJ_IMAGE], max_depth=5):
        # Resim 1x1'lik bir karedir; iç içe grupların dönüşümleri sırayla uygulanır.
        matris, ust = nesne.get_matrix(), nesne.container
        while ust is not None:
            matris, ust = matris.multiply(ust.get_matrix()), ust.container
        noktalar = [matris.on_point(x, y) for x in (0, 1) for y in (0, 1)]
        xler, yler = zip(*noktalar)
        liste.append(((min(xler), min(yler), max(xler), max(yler)), nesne))
    return liste


def _isaretler(sayfa: pdfium.PdfPage) -> list[Kutu]:
    liste = []
    for i in range(pdfium_c.FPDFPage_GetAnnotCount(sayfa)):
        isaret = pdfium_c.FPDFPage_GetAnnot(sayfa, i)
        try:
            r = pdfium_c.FS_RECTF()
            if pdfium_c.FPDFAnnot_GetSubtype(isaret) in _ISARETLER and pdfium_c.FPDFAnnot_GetRect(
                isaret, ctypes.byref(r)
            ):
                liste.append((r.left, min(r.bottom, r.top), r.right, max(r.bottom, r.top)))
        finally:
            pdfium_c.FPDFPage_CloseAnnot(isaret)
    return liste


def _eklenenler(resimler, isaretler: list[Kutu], sayfa_alani: float, kutular: dict[str, Kutu]) -> dict:
    sonuc: dict[str, list[str]] = {}
    for yer, resim in resimler:
        if _alan(yer) > EKLENEN_EN_COK * sayfa_alani or min(yer[2] - yer[0], yer[3] - yer[1]) < EN_KUCUK_RESIM:
            continue
        for ad, kutu in kutular.items():
            if _icinde(yer, kutu):
                sonuc.setdefault(ad, []).append(_ozet(bytes(resim.get_data(decode_simple=True))))
    for yer in isaretler:
        for ad, kutu in kutular.items():
            if _icinde(yer, kutu):
                sonuc.setdefault(ad, [])  # çizimin karşılaştırılacak görüntüsü yok
    return sonuc


def _kutu_ayni(a: pdfium.PdfPage, b: pdfium.PdfPage, kutu: Kutu) -> bool:
    en, boy = a.get_size()
    kirp = (kutu[0], kutu[1], en - kutu[2], boy - kutu[3])
    x, y = (s.render(scale=2, crop=kirp).to_pil().convert("L") for s in (a, b))
    if x.size != y.size:
        return False
    fark = ImageChops.difference(x, y).histogram()
    return sum(fark[60:]) < 15  # yazı kenarlarındaki küçük farklar sayılmaz


def _hucre_yazisi(metin: pdfium.PdfTextPage, boy: float, hucre: list[float]) -> str:
    sol, ust, sag, alt = hucre
    return "".join(metin.get_text_bounded(sol, boy - alt, sag, boy - ust).split())


def _beklenenle_karsilastir(sayfa: pdfium.PdfPage, kutular: dict[str, Kutu], beklenen: bytes) -> tuple:
    """Basılmamış dosyayı, kayıtlı bilgilerle üretilen boş imzalı çıktıyla karşılaştırır."""
    pdf = pdfium.PdfDocument(beklenen)
    try:
        asil = pdf[0]
        boy = asil.get_height()
        if any(abs(x - y) > 1 for x, y in zip(asil.get_size(), sayfa.get_size())):
            return (), ()
        bos = tuple(ad for ad, kutu in kutular.items() if _kutu_ayni(sayfa, asil, kutu))
        m1, m2 = sayfa.get_textpage(), asil.get_textpage()
        farkli = tuple(
            ad for ad, h in sablon_oku().hucreler.items() if _hucre_yazisi(m1, boy, h) != _hucre_yazisi(m2, boy, h)
        )
        return bos, farkli
    finally:
        pdf.close()


def pdf_incele(veri: bytes, beklenen: Callable[[], bytes]) -> PdfBulgusu:
    """Dosya açılamıyorsa UygunsuzPdf verir.

    `beklenen`, kayıtlı bilgilerle üretilen PDF'i verir; yalnızca belge basılmamışsa çağrılır.
    Belge taranmışsa (sayfayı resim kaplıyorsa) üzerindeki yazı metin sayılmaz, çünkü
    tarama uygulamaları da metin katmanı ekler.
    """
    if len(veri) > EN_BUYUK_DOSYA:
        raise UygunsuzPdf("Dosya 10 MB'tan büyük olamaz.")
    if not veri.startswith(b"%PDF-"):
        raise UygunsuzPdf("Dosya PDF değil. Belgeyi PDF olarak tarayıp yükleyin.")
    _boyut_denetle(veri)
    with _kilit:
        try:
            pdf = pdfium.PdfDocument(veri)
        except pdfium.PdfiumError:
            raise UygunsuzPdf("PDF açılamadı. Dosya bozuk ya da şifreli olabilir.") from None
        try:
            if not 1 <= len(pdf) <= EN_COK_SAYFA:
                raise UygunsuzPdf(f"PDF en az 1, en çok {EN_COK_SAYFA} sayfa olmalı.")
            _resim_boyutlarini_denetle(pdf)
            sayfa = pdf[0]
            en, boy = sayfa.get_size()
            kutular = _kutular(boy)
            resimler = _resimler(sayfa)
            taranmis = sum(_alan(yer) for yer, _ in resimler) >= TARAMA_ALANI * en * boy
            basilmamis = not taranmis and FORM_NO in sayfa.get_textpage().get_text_bounded()
            izler = [_ozet(veri)]
            tam_sayfa = [r for yer, r in resimler if _alan(yer) >= TARAMA_ALANI * en * boy]
            izler += [_ozet(bytes(r.get_data(decode_simple=True))) for r in tam_sayfa]
            # Bazı tarayıcılar sayfayı şeritlere böler; altında tam sayfa resim yoksa
            # küçük resimler "eklenmiş" sayılmaz.
            ustte = resimler if basilmamis or tam_sayfa else []
            eklenenler = _eklenenler(ustte, _isaretler(sayfa), en * boy, kutular)
            bos, farkli = _beklenenle_karsilastir(sayfa, kutular, beklenen()) if basilmamis else ((), ())
            return PdfBulgusu(basilmamis, bos, farkli, eklenenler, izler)
        except pdfium.PdfiumError:
            raise UygunsuzPdf("PDF'in ilk sayfası okunamadı.") from None
        finally:
            pdf.close()


def sayfa_sayisi(veri: bytes) -> int:
    with _kilit:
        pdf = pdfium.PdfDocument(veri)
        try:
            return len(pdf)
        finally:
            pdf.close()


def sayfa_resmi(veri: bytes, no: int, genislik: int = RESIM_GENISLIGI) -> bytes | None:
    """Sayfanın JPEG resmi; sayfa yoksa None. `no` 1'den başlar."""
    with _kilit:
        pdf = pdfium.PdfDocument(veri)
        try:
            if not 1 <= no <= len(pdf):
                return None
            sayfa = pdf[no - 1]
            en, boy = sayfa.get_size()
            olcek = min(genislik / en, EN_BUYUK_YUKSEKLIK / boy)
            resim = sayfa.render(scale=olcek).to_pil().convert("RGB")
        finally:
            pdf.close()
    cikti = BytesIO()
    resim.save(cikti, "JPEG", quality=85)
    return cikti.getvalue()
