"""Uydurma staj formunu ve hücrelerin yerlerini üretir. Yalnızca form değişince çalıştırılır:

    python -m ek1pdf.sablon_ciz yazi-tipi.ttf

Doldurulan değerler LiberationSerif ile yazılır; form ayırt edilsin diye başka bir yazı tipi verin
(depodaki form DejaVu Sans ile çizildi).
"""

import json
import sys
from io import BytesIO
from pathlib import Path

from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

AD = "ORN.FR.0001-00"
EN, BOY = 595.32, 841.92
SOL, SAG = 40.0, 555.0
SATIR = 18.0

# Her satır: (etiket, hücre) çiftleri. Tek çift satır boyunca uzanır.
OGRENCI = [
    [("Adı Soyadı", "ogrenci_ad_soyad"), ("Öğrenci Numarası", "ogrenci_no")],
    [("Kimlik No / Uyruk", "tc_ve_uyruk"), ("Doğum Tarihi", "dogum_tarihi")],
    [("E-posta / Telefon", "ogrenci_iletisim")],
    [("Önceki stajları", "onceki_stajlar")],
]
YER = [
    [("Adı", "firma_adi")],
    [("Faaliyet Alanı", "faaliyet_alani"), ("Başlama Tarihi", "baslama_tarihi")],
    [("Telefon", "firma_telefon"), ("Bitiş Tarihi", "bitis_tarihi")],
    [("Faks", "faks"), ("Staj Türü ve Gün Sayısı", "staj_turu_ve_gun")],
    [("E-posta", "firma_eposta"), ("Cumartesi çalışılıyor mu? (E/H)", "cumartesi")],
    [("Çalışan Sayısı", "calisan_sayisi"), ("Ücret alıyor mu? (E/H)", "ucret")],
    [("Mühendis Sayısı ve Alanı", "muhendis_sayisi"), ("Yurt dışı stajı mı? (E/H)", "yurt_disi")],
]
YETKILI = [("Görev Unvanı", "yetkili_unvan"), ("E-posta", "yetkili_eposta"), ("Telefon", "yetkili_telefon")]
BASLIK_KUTUSU = [
    ("Doküman No", "ORN.FR.0001"), ("İlk Yayın Tarihi", "01.02.2025"), ("Revizyon Tarihi", ""),
    ("Revizyon No", "00"), ("Sayfa No", "1/1"),
]  # fmt: skip


def ciz(yazi_tipi: str) -> tuple[bytes, dict]:
    pdfmetrics.registerFont(TTFont("Form", yazi_tipi))
    cikti = BytesIO()
    t = canvas.Canvas(cikti, pagesize=(EN, BOY), invariant=True)
    t.setTitle("EK-1 Staj Kabul Formu (örnek)")
    t.setLineWidth(0.6)
    hucreler: dict[str, list[float]] = {}

    def yaz(x, y, metin, punto=8.0, orta=False):
        t.setFont("Form", punto)
        (t.drawCentredString if orta else t.drawString)(x, BOY - y, metin)

    def kutu(sol, ust, sag, alt, dolu=False):
        t.setFillGray(0.92 if dolu else 1)
        t.rect(sol, BOY - alt, sag - sol, alt - ust, fill=int(dolu))
        t.setFillGray(0)

    def hucre(ad, etiket, sol, orta, sag, ust, alt):
        kutu(sol, ust, orta, alt, dolu=True)
        kutu(orta, ust, sag, alt)
        yaz(sol + 4, (ust + alt) / 2 + 2.8, etiket, 7.2)
        hucreler[ad] = [orta, ust, sag, alt]

    def tablo(baslik, satirlar, ust):
        yaz(SOL, ust - 5, baslik, 9)
        for i, satir in enumerate(satirlar):
            y = ust + i * SATIR
            if len(satir) == 1:
                hucre(satir[0][1], satir[0][0], SOL, 150, SAG, y, y + SATIR)
            else:
                hucre(satir[0][1], satir[0][0], SOL, 150, 285, y, y + SATIR)
                hucre(satir[1][1], satir[1][0], 285, 420, SAG, y, y + SATIR)

    kutu(SOL, 30, 395, 100)
    yaz((SOL + 395) / 2, 60, "STAJ KABUL FORMU (Yaz stajı)", 13, orta=True)
    yaz((SOL + 395) / 2, 78, "Örnek form. Hiçbir kuruma ait değildir.", 8, orta=True)
    for i, (etiket, deger) in enumerate(BASLIK_KUTUSU):
        kutu(395, 30 + 14 * i, 475, 44 + 14 * i, dolu=True)
        kutu(475, 30 + 14 * i, SAG, 44 + 14 * i)
        yaz(399, 40 + 14 * i, etiket, 7.2)
        yaz(479, 40 + 14 * i, deger, 7.2)
    yaz(528, 118, "EK-1", 10)
    yaz(SOL, 138, "Aşağıda bilgileri yazılı öğrencinin yaz stajını iş yerinizde yapması için onayınız rica olunur.")

    tablo("ÖĞRENCİNİN", OGRENCI, 172)
    tablo("STAJ YAPILAN YERİN", YER, 268)

    yaz(SOL, 417, "İŞVEREN VEYA YETKİLİNİN", 9)
    hucre("yetkili_ad_soyad", "Adı Soyadı", SOL, 150, SAG, 422, 440)
    for i, (etiket, ad) in enumerate(YETKILI):
        hucre(ad, etiket, SOL, 150, 380, 440 + 20 * i, 460 + 20 * i)
    kutu(380, 440, SAG, 500)
    yaz(384, 449, "İmza / Kaşe", 6.5)

    kutu(SOL, 520, 297, 634)
    kutu(297, 520, SAG, 634)
    yaz(46, 534, "ÖĞRENCİNİN ONAYI", 8.5)
    yaz(46, 552, "Formdaki bilgilerin doğru olduğunu bildiririm.", 7.2)
    yaz(46, 621, "Tarih:")
    yaz(150, 621, "İmza:")
    yaz(303, 534, "STAJ KOMİSYONUNUN ONAYI", 8.5)
    yaz(303, 621, "Tarih:")
    yaz(420, 621, "İmza:")
    yaz(SOL, 650, "Form, staj başlangıcından en az 20 gün önce teslim edilir. İmza ve kaşe kâğıt üzerinde atılır.", 7.2)
    t.showPage()
    t.save()
    bilgi = {
        "ad": "ORN.FR.0001, revizyon 00",
        "kaynak": "Bu proje için çizilmiş örnek form (ek1pdf/sablon_ciz.py)",
        "taninma": ["ORN.FR.0001", "01.02.2025", "EK-1"],
        "birim": "Hücreler [sol, üst, sağ, alt]; sayfanın sol üst köşesinden, punto olarak",
        "sayfa": [EN, BOY],
        "hucreler": hucreler,
        "bos_kalacak": {
            "firma_imza_kase": [380, 440, SAG, 500],
            "ogrenci_onayi": [SOL, 520, 297, 634],
            "komisyon_onayi": [297, 520, SAG, 634],
        },
        "diger_yerler": {
            "belge_turu": [SOL, 30, SAG, 124],
            "baslik_kutusu": [395, 30, SAG, 100],
            "ogrenci_imza_tarih": [SOL, 606, 297, 634],
        },
    }
    return cikti.getvalue(), bilgi


if __name__ == "__main__":
    klasor = Path(__file__).with_name("sablonlar")
    pdf, bilgi = ciz(sys.argv[1])
    (klasor / f"{AD}.pdf").write_bytes(pdf)
    (klasor / f"{AD}.json").write_text(json.dumps(bilgi, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
