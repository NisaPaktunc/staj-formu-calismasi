"""Kötü niyetli dosya, bozuk metin ve oturumun kapanması."""

import json
import time
import zlib
from datetime import timedelta

import pytest
from test_web import FORM, hazirla, ortam  # noqa: F401

from ek1pdf import pdf_uret
from ek1surec import pdf_dosyasi
from ek1surec.pdf_dosyasi import UygunsuzPdf, pdf_incele


def _sifirlar(boyut: int) -> bytes:
    s = zlib.compressobj(9)
    parca = bytes(1 << 20)
    return b"".join(s.compress(parca) for _ in range(boyut >> 20)) + s.flush()


def _resimli_pdf(en: int, boy: int, veri: bytes, suzgec: bytes = b"/FlateDecode", ayrac: bytes = b"\n") -> bytes:
    cizim = b"q 595 0 0 842 0 0 cm /I Do Q"
    nesneler = [
        b"<</Type/Catalog/Pages 2 0 R>>",
        b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
        b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 595 842]/Contents 4 0 R/Resources<</XObject<</I 5 0 R>>>>>>",
        b"<</Length %d>>stream\n%s\nendstream" % (len(cizim), cizim),
        b"<</Type/XObject/Subtype/Image/Width %d/Height %d/ColorSpace/DeviceGray/BitsPerComponent 8"
        b"/Filter%s/Length %d>>stream%s%s\nendstream" % (en, boy, suzgec, len(veri), ayrac, veri),
    ]
    pdf, yerler = b"%PDF-1.4\n", []
    for no, nesne in enumerate(nesneler, 1):
        yerler.append(len(pdf))
        pdf += b"%d 0 obj%s\nendobj\n" % (no, nesne)
    tablo = b"".join(b"%010d 00000 n \n" % y for y in yerler)
    return pdf + b"xref\n0 6\n0000000000 65535 f \n%strailer<</Size 6/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF" % (tablo, len(pdf))


@pytest.mark.parametrize("ayrac", [b"\n", b"\r\n", b"  \n"])
def test_acilinca_buyuyen_pdf_reddedilir(ayrac):
    pdf = _resimli_pdf(1, 1, _sifirlar(200 << 20), ayrac=ayrac)
    assert len(pdf) < 1 << 20
    with pytest.raises(UygunsuzPdf, match="çok büyük"):
        pdf_incele(pdf, lambda: b"")


def test_dev_resim_ve_ic_ice_sikistirma_reddedilir():
    for pdf in (
        _resimli_pdf(10_000, 10_000, _sifirlar(1 << 20)),
        _resimli_pdf(1, 1, zlib.compress(_sifirlar(1 << 20)), b"[/FlateDecode /FlateDecode]"),
    ):
        with pytest.raises(UygunsuzPdf, match="çok büyük"):
            pdf_incele(pdf, lambda: b"")


def test_600_dpi_tarama_kabul_edilir():
    pdf_incele(_resimli_pdf(4960, 7016, _sifirlar(4960 * 7016 + (1 << 20))), lambda: b"")
    pdf_incele(pdf_uret({}), lambda: pdf_uret({}))


def test_olcum_kendisi_yavaslatilamaz():
    basla = time.perf_counter()
    for dolgu in (b"stream\n", b"stream\nx\x9c"):
        with pytest.raises(UygunsuzPdf):
            pdf_incele((b"%PDF-" + dolgu * (pdf_dosyasi.EN_BUYUK_DOSYA // len(dolgu)))[: pdf_dosyasi.EN_BUYUK_DOSYA], lambda: b"")
    assert time.perf_counter() - basla < 10


@pytest.mark.parametrize("bozuk", ["a\0b", "\ud800"])
def test_saklanamayan_karakter_reddedilir(ortam, bozuk):  # noqa: F811
    c = ortam.istemci("ogr")
    kimlik = hazirla(c)

    def gonder(yontem, yol, veri):
        return c.open(yol, method=yontem, data=json.dumps(veri), content_type="application/json").status_code

    form = FORM | {"firma_adi": bozuk}
    assert gonder("PUT", f"/api/belgeler/{kimlik}/degerler", form) == 400
    assert gonder("POST", "/api/denetle", form) == gonder("POST", "/api/pdf", form) == 400
    assert gonder("POST", "/api/giris", {"ad": bozuk, "sifre": "x"}) == 400
    assert gonder("POST", "/api/giris", {"ad": "ogr", "sifre": bozuk}) == 400


def test_sifre_degisince_oturum_kapanir(ortam):  # noqa: F811
    c, kimlik = ortam.istemci("ogr"), ortam.depo.kullanici_adla("ogr").id
    ortam.depo.sifre_yaz(kimlik, "sifre-ogr")
    assert c.get("/api/ben").status_code == 200  # aynı şifre
    ortam.depo.sifre_yaz(kimlik, "baska-sifre")
    assert c.get("/api/ben").status_code == 401


def test_oturum_suresi(ortam, monkeypatch):  # noqa: F811
    c, simdi = ortam.istemci("ogr"), time.time()
    for saat, kod in ((11, 200), (13, 401)):
        monkeypatch.setattr(time, "time", lambda s=saat: simdi + timedelta(hours=s).total_seconds())
        assert c.get("/api/ben").status_code == kod
