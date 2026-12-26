"""Gösterim için deneme hesapları ve uydurma belgeler.

Kişi, firma, imza ve kaşelerin hepsi uydurmadır. Kimlik numarası yaygın test numarasıdır.
"""

import math
import random
import secrets
from datetime import date, datetime, timedelta
from functools import lru_cache
from importlib.resources import files
from io import BytesIO

import pypdfium2 as pdfium
from PIL import Image, ImageDraw, ImageFont

from ek1denetim import takvim
from ek1denetim.belge import TURKIYE
from ek1denetim.bicimler import tarih_yaz
from ek1pdf import pdf_uret, sablon_oku

from . import Surec
from .depo import Depo
from .modeller import Kullanici, Rol
from .on_denetim import INCELENMEDI, MADDELER, formdaki_degerler
from .pdf_dosyasi import _kilit

HESAPLAR = (
    ("ogrenci", "Deneme Öğrenci", Rol.OGRENCI),
    ("komisyon1", "Birinci Üye", Rol.KOMISYON),
    ("komisyon2", "İkinci Üye", Rol.KOMISYON),
)
# Listede görünen, girişi kapalı diğer uydurma öğrenciler
DIGER_OGRENCILER = (("ornek-a", "Elif Örnek"), ("ornek-b", "Mert Deneme"), ("ornek-c", "Zeynep Örnek"), ("ornek-d", "Can Deneme"))

MUREKKEP = (28, 40, 140)
KASE_RENGI = (70, 50, 150)


def hesaplari_sifrele(depo: Depo, sifreler: dict[str, str]) -> None:
    """Deneme hesaplarını verilen şifrelerle açar; hesap varsa şifresini değiştirir."""
    for ad, gorunen, rol in HESAPLAR:
        if (k := depo.kullanici_adla(ad)) is None:
            depo.kullanici_ekle(ad, gorunen, rol, sifreler[ad])
        else:
            depo.sifre_yaz(k.id, sifreler[ad])


def hesaplari_kur(depo: Depo) -> dict[str, str]:
    """Olmayan deneme hesaplarını açar, yeni şifreleri döndürür. Şifre başka yerde yazmaz."""
    sifreler = {}
    for ad, gorunen, rol in HESAPLAR:
        if depo.kullanici_adla(ad) is None:
            sifreler[ad] = secrets.token_urlsafe(9)
            depo.kullanici_ekle(ad, gorunen, rol, sifreler[ad])
    return sifreler


@lru_cache
def _yazi(boy: int) -> ImageFont.FreeTypeFont:
    veri = (files("ek1pdf") / "yazi" / "LiberationSerif-Regular.ttf").read_bytes()
    return ImageFont.truetype(BytesIO(veri), boy)


def _imza(cizim: ImageDraw.ImageDraw, x: float, y: float, en: float, rasgele: random.Random) -> None:
    faz, hiz = rasgele.uniform(0, 6), rasgele.uniform(4.5, 7)
    onceki = None
    for i in range(140):
        t = i / 139
        nokta = (
            x + en * (t + 0.09 * math.sin(hiz * 2 * math.pi * t + faz)),
            y + en * 0.16 * math.sin(hiz * 2 * math.pi * t) * (1 - 0.6 * t) + en * 0.05 * math.sin(9 * t),
        )
        if onceki:
            cizim.line([onceki, nokta], fill=MUREKKEP, width=round(3 + 2 * abs(math.sin(5 * t + faz))))
        onceki = nokta


def _kase(resim: Image.Image, x: int, y: int, satirlar: list[str]) -> None:
    kase = Image.new("RGBA", (400, 40 + 34 * len(satirlar)), (0, 0, 0, 0))
    cizim = ImageDraw.Draw(kase)
    cizim.rectangle([4, 4, kase.width - 5, kase.height - 5], outline=(*KASE_RENGI, 215), width=4)
    for i, satir in enumerate(satirlar):
        cizim.text((kase.width / 2, 36 + 34 * i), satir, font=_yazi(27), fill=(*KASE_RENGI, 215), anchor="mm")
    kase = kase.rotate(3, expand=True, resample=Image.Resampling.BICUBIC)
    resim.paste(kase, (x, y), kase)


def taranmis_pdf(degerler: dict[str, str], onay_tarihi: date, kase: list[str] | None, tohum: int) -> bytes:
    """Çıktısı alınmış, imzalanmış ve taranmış gibi görünen uydurma belge."""
    rasgele = random.Random(tohum)
    with _kilit:
        pdf = pdfium.PdfDocument(pdf_uret(formdaki_degerler(degerler)))
        try:
            resim = pdf[0].render(scale=200 / 72).to_pil().convert("RGB")
        finally:
            pdf.close()
    o = 200 / 72
    yerler = sablon_oku().bos_kalacak
    cizim = ImageDraw.Draw(resim)
    sol, ust, _, alt = yerler["ogrenci_onayi"]
    cizim.text(((sol + 38) * o, (alt - 13) * o), tarih_yaz(onay_tarihi), font=_yazi(28), fill=MUREKKEP)
    _imza(cizim, (sol + 145) * o, (alt - 11) * o, 200, rasgele)
    sol, ust, _, _ = yerler["firma_imza_kase"]
    if kase:
        _kase(resim, round((sol + 27) * o), round((ust - 4) * o), kase)
    _imza(cizim, (sol + 95) * o, (ust + 30) * o, 190, rasgele)
    resim = resim.rotate(rasgele.uniform(-0.5, 0.5), fillcolor="white", resample=Image.Resampling.BICUBIC)
    cikti = BytesIO()
    resim.save(cikti, "PDF", resolution=200, quality=80)
    return cikti.getvalue()


def _temel(ad: str, no: str, firma: str, baslama: date, **degisen: str) -> dict[str, str]:
    return {
        "ogrenci_no": no, "ogrenci_ad_soyad": ad, "tc_kimlik_no": "10000000146",
        "dogum_tarihi": "2005-01-01", "ogrenci_eposta": "ogrenci@example.com",
        "ogrenci_telefon": "0555 000 00 00", "firma_adi": firma,
        "faaliyet_alani": "Yazılım geliştirme", "firma_telefon": "0200 000 00 00",
        "firma_eposta": "bilgi@example.com", "calisan_sayisi": "25",
        "muhendis_sayisi": "4 (Bilgisayar)", "yurt_disi": "H", "cumartesi": "H", "ucret": "E",
        "baslama_tarihi": baslama.isoformat(),
        "bitis_tarihi": takvim.onerilen_bitis(baslama).isoformat(),
        "yetkili_ad_soyad": "Örnek Yetkili", "yetkili_unvan": "Yazılım Müdürü",
        "yetkili_eposta": "yetkili@example.com", "yetkili_telefon": "0555 000 00 01",
        **degisen,
    }  # fmt: skip


def ornekleri_kur(depo: Depo, simdi: datetime, yil: int) -> None:
    """Bütün belgeleri siler, her durumdan bir örnek kurar."""
    depo.belgeleri_sil()
    ogrenci = depo.kullanici_adla("ogrenci")
    uye = depo.kullanici_adla("komisyon1")
    a, b, c, e = (
        depo.kullanici_adla(ad) or depo.kullanici_ekle(ad, gorunen, Rol.OGRENCI, None)
        for ad, gorunen in DIGER_OGRENCILER
    )
    ilk = takvim.staj_donemi(yil).ilk_gun
    pazartesi = ilk + timedelta(days=(-ilk.weekday()) % 7)
    hafta = timedelta(weeks=1)

    def kur(sahip: Kullanici, gun_once: int, degerler: dict, pdf_yap=None):
        zaman = simdi - timedelta(days=gun_once)
        surec = Surec(depo, lambda: zaman)
        belge_id = surec.olustur(sahip)
        surec.kaydet(belge_id, sahip, degerler)
        if pdf_yap:
            surec.pdf(belge_id, sahip)
            onay = zaman.astimezone(TURKIYE).date()  # PDF'in hazırlandığı gün imzalanmış
            surec.yukle(belge_id, sahip, pdf_yap(degerler, onay), onay.isoformat())
        return belge_id, surec

    def tara(tohum: int, kase: list[str] | None):
        return lambda degerler, onay: taranmis_pdf(degerler, onay, kase, tohum)

    # Sorunsuz, kaşesi firma bilgilerini taşıyan belge
    kur(a, 2, _temel("Elif Örnek", "202310203012", "Örnek Yazılım A.Ş.", pazartesi),
        tara(1, ["ÖRNEK YAZILIM A.Ş.", "Tel: 0200 000 00 00"]))  # fmt: skip

    # Firma telefonu boş (kaşede var), mühendis alanı yok, bitiş tarihi bir hafta uzun
    d = _temel("Mert Deneme", "202210203034", "Deneme Bilişim Ltd. Şti.", pazartesi + hafta,
               firma_telefon="", muhendis_sayisi="6")  # fmt: skip
    d["bitis_tarihi"] = (date.fromisoformat(d["bitis_tarihi"]) + hafta).isoformat()
    kur(b, 1, d, tara(2, ["DENEME BİLİŞİM LTD. ŞTİ.", "Tel: 0200 000 00 02"]))

    # Hiç basılmadan yüklenmiş belge: sistemin ürettiği PDF'in kendisi, imza ve kaşe yok
    kur(c, 0, _temel("Zeynep Örnek", "202310203078", "Örnek Donanım A.Ş.", pazartesi + 2 * hafta),
        lambda degerler, _: pdf_uret(formdaki_degerler(degerler)))  # fmt: skip

    # Onaylanmış belge
    kimlik, surec = kur(e, 9, _temel("Can Deneme", "202210203056", "Test Yazılım A.Ş.", pazartesi + hafta),
                        tara(4, ["TEST YAZILIM A.Ş.", "Örnek Şehir"]))  # fmt: skip
    belge = surec.incelemeye_al(kimlik, uye)
    surec.karar_ver(kimlik, uye, yukleme_id=belge.son_yukleme.id, onaylandi=True,
                    maddeler=dict.fromkeys(MADDELER, True), isyeri_uygun=True, aciklama="")  # fmt: skip

    # Deneme öğrencisinin düzeltme istenen belgesi: kaşe yok
    kimlik, surec = kur(ogrenci, 4, _temel("Deneme Öğrenci", "202310203045", "Örnek Yazılım A.Ş.",
                                           pazartesi + hafta), tara(5, None))  # fmt: skip
    belge = surec.incelemeye_al(kimlik, uye)
    kararlar = {m["madde"]: m["karar"] in ("doğru", INCELENMEDI) for m in belge.son_yukleme.on_denetim}
    surec.karar_ver(kimlik, uye, yukleme_id=belge.son_yukleme.id, onaylandi=False,
                    maddeler=kararlar | {19: False}, isyeri_uygun=True,
                    aciklama="Kaşe: İmza/Kaşe kutusunda firma kaşesi yok. Kaşeletip yeniden yükleyin.")  # fmt: skip

    # Deneme öğrencisinin yarım kalmış taslağı
    kur(ogrenci, 0, {"ogrenci_no": "202310203045", "ogrenci_ad_soyad": "Deneme Öğrenci",
                     "firma_adi": "Deneme Bilişim Ltd. Şti."})  # fmt: skip
