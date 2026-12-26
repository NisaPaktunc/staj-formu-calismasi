"""İmzalı belge yüklenince komisyona gösterilen 25 maddelik ön denetim.

Yapay zekâ belgeyi okuduysa kurallar belgede yazanlara uygulanır ve bunlar kayıtla
karşılaştırılır. Okumadıysa kural maddeleri öğrencinin sisteme yazdığı bilgilere göre denetlenir,
belgeye bakmayı gerektiren maddeler "incelenmedi" kalır ve komisyona bırakılır.
PDF'in iç yapısında görülenler not olarak eklenir. Tek istisna: hiç basılmamış belgede boş
duran imza kutusu kesin görüldüğü için "yanlış" denir.
"""

import re
from datetime import date

from ek1denetim import MODEL_VE_PDF_MADDELERI, VARSAYILAN, Asama, Belge, Karar, Kase, Sonuc, denetle
from ek1denetim.bicimler import bos_mu, eh_oku, kucuk, tarih_oku, tarih_yaz

from .okuma import ALANLAR, KASE_ALANLARI
from .pdf_dosyasi import PdfBulgusu

INCELENMEDI = "incelenmedi"

MADDELER = {
    0: "Belge türü", 1: "Öğrenci numarası", 2: "Öğrencinin adı soyadı", 3: "T.C. kimlik numarası",
    4: "Öğrencinin e-postası ve telefonu", 5: "Firma adı", 6: "Faaliyet alanı", 7: "Firma telefonu",
    8: "Firma e-postası", 9: "Çalışan sayısı", 10: "Mühendis sayısı ve alanı", 11: "Yurt dışı stajı",
    12: "Staj tarihleri", 13: "Cumartesi çalışma", 14: "Ücret", 15: "Yetkilinin adı soyadı",
    16: "Yetkilinin unvanı", 17: "Yetkilinin e-postası", 18: "Yetkilinin telefonu", 19: "Kaşe",
    20: "Yetkilinin imzası", 21: "Onay tarihi ve teslim", 22: "Öğrencinin imzası",
    25: "Form başlık kutusu", 26: "Staj tarihlerinin uygunluğu",
}  # fmt: skip

STAJ_TURU = "Yaz stajı, 20 gün"
TARIH_ALANLARI = ("dogum_tarihi", "baslama_tarihi", "bitis_tarihi")
KURAL_ALANLARI = (
    "ogrenci_no", "ogrenci_ad_soyad", "tc_kimlik_no", "uyruk", "ogrenci_eposta", "ogrenci_telefon",
    "firma_adi", "faaliyet_alani", "firma_telefon", "firma_eposta", "calisan_sayisi",
    "muhendis_sayisi", "yurt_disi", "baslama_tarihi", "bitis_tarihi", "cumartesi", "ucret",
    "yetkili_ad_soyad", "yetkili_unvan", "yetkili_eposta", "yetkili_telefon",
)  # fmt: skip
FORM_ALANLARI = (*KURAL_ALANLARI, "dogum_tarihi", "faks", "onceki_stajlar")

_BAKILACAK = {
    0: "Belgede EK-1 ve “Yaz stajı” yazdığını kontrol edin.",
    19: "Kaşenin var, ıslak ve yapıştırılmamış olduğunu kontrol edin.",
    20: "Yetkilinin imzasının var, ıslak ve yapıştırılmamış olduğunu kontrol edin.",
    22: "Öğrencinin imzasının var, ıslak ve yapıştırılmamış olduğunu kontrol edin.",
    25: "Başlık kutusundaki beş bilginin değiştirilmediğini kontrol edin.",
}
BASILMAMIS_NOTU = (
    "Dosya taranmış bir kâğıt değil, bilgisayar yazılarını hâlâ taşıyor. Belge hiç basılmadan,"
    " imza bilgisayarda eklenmiş olabilir."
)
EKLENMIS_NOTU = (
    "Bu kutunun üzerinde PDF'e ayrıca eklenmiş bir resim ya da çizim var; yapıştırılmış olabilir."
    " Bazı tarayıcılar da sayfayı parçalara böldüğü için belgeye bakarak karar verin."
)
FARKLI_NOTU = "Belgede yazan, sistemdeki kayıttan farklı. Eski çıktı yüklenmiş ya da belge değiştirilmiş olabilir."

# Maddenin baktığı imza kutusu
MADDE_KUTUSU = {19: "firma_imza_kase", 20: "firma_imza_kase", 22: "ogrenci_onayi"}
_KUTU_BOS = {
    19: "İmza/Kaşe kutusu boş, kaşe yok.",
    20: "İmza/Kaşe kutusu boş, imza yok.",
    21: "Belgedeki öğrenci onayı kutusu boş, tarih yazılmamış.",
    22: "Öğrencinin Onayı kutusu boş, imza yok.",
}
# Şablonda iki bilginin birlikte yazıldığı hücreler
_HUCRE_ALANLARI = {
    "tc_ve_uyruk": {"tc_kimlik_no", "uyruk"},
    "ogrenci_iletisim": {"ogrenci_eposta", "ogrenci_telefon"},
}


def iso_tarih(deger: str | None) -> date | None:
    try:
        return date.fromisoformat(deger or "")
    except ValueError:
        return None


def formdaki_degerler(kayit: dict[str, str]) -> dict[str, str]:
    """Tarih seçicinin ISO biçimini formdaki gün.ay.yıl biçimine çevirir."""
    tarihler = {ad: tarih_yaz(t) for ad in TARIH_ALANLARI if (t := iso_tarih(kayit.get(ad)))}
    return {**kayit, **tarihler, "staj_turu_ve_gun": STAJ_TURU}


def kural_belgesi(kayit: dict[str, str], **ek) -> Belge:
    degerler = formdaki_degerler(kayit)
    alanlar = {ad: degerler.get(ad, "") for ad in (*KURAL_ALANLARI, "staj_turu_ve_gun")}
    return Belge(**alanlar, **ek)


def _ayni_mi(alan: str, okunan: str, kayit: str) -> bool:
    """Yazım biçimi farkları (boşluk, büyük harf, noktalama) fark sayılmaz."""
    if bos_mu(okunan) or bos_mu(kayit):
        return bos_mu(okunan) and bos_mu(kayit)
    for cevir in (tarih_oku, eh_oku):
        if alan in _CEVRILEN[cevir] and (deger := cevir(kayit)) is not None:
            return cevir(okunan) == deger

    def sade(metin: str) -> str:
        return re.sub(r"[^\w@]|_", "", kucuk(metin)).replace("ı", "i")

    return sade(okunan) == sade(kayit)


_CEVRILEN = {
    tarih_oku: {"baslama_tarihi", "bitis_tarihi", "onay_tarihi"},
    eh_oku: {"yurt_disi", "cumartesi", "ucret"},
}


def okuma_farklari(kayit: dict[str, str], okuma: dict) -> dict[str, str | None]:
    """Belgede kayıttan farklı okunan alanlar; okunamayan alanın değeri None."""
    degerler = formdaki_degerler(kayit)
    return {
        ad: o
        for ad in ALANLAR
        if (o := okuma["alanlar"][ad]) is None or not _ayni_mi(ad, o, degerler.get(ad, ""))
    }


def _okunan_belge(kayit: dict[str, str], okuma: dict, onay: str, **tarihler) -> Belge:
    """Belgede yazanlar. Kayıtla aynı ya da okunamayan alanda kayıttaki yazım kullanılır."""
    degerler = formdaki_degerler(kayit) | {ad: o for ad, o in okuma_farklari(kayit, okuma).items() if o is not None}
    firma, yetkili = ({ad: okuma[k][ad] or "" for ad in KASE_ALANLARI} for k in ("firma_kasesi", "yetkili_kasesi"))
    if VARSAYILAN.firma_bilgisi_imza_kutusundaki_kasede_olabilir:
        firma |= {ad: yetkili[ad] for ad in ("telefon", "eposta") if bos_mu(firma[ad])}
    return Belge(
        **{ad: degerler.get(ad, "") for ad in ALANLAR},
        firma_kasesi=Kase(**firma), yetkili_kasesi=Kase(**yetkili), onay_tarihi=onay, **tarihler,
    )  # fmt: skip


# --- Modelin okuduğuna göre karar verilen maddeler ---

_SURUMLER = (
    {"revizyon_tarihi": None, "revizyon_no": "00"},
    {"revizyon_tarihi": date(2026, 6, 1), "revizyon_no": "01"},
)


def _madde_0(okuma: dict) -> Sonuc | None:
    sag, baslik = okuma["belge_turu"]["sag_ust"], okuma["belge_turu"]["baslik"]
    if not sag or not baslik:
        return None
    ibare = re.sub(r"[\W_]", "", kucuk(sag))
    baslik = kucuk(baslik)
    ek1, ek1a = ibare == "ek1", ibare == "ek1a"
    yaz, donem = "yaz staj" in baslik, bool(re.search(r"dönem\s*içi", baslik))
    if ek1 and yaz and not donem:
        return Sonuc(0, Karar.DOGRU, "Belgede EK-1 ve “Yaz stajı” yazıyor.", ())
    if ek1a and donem:
        gerekce = "Belge dönem içi stajı formu (EK-1A), yaz stajı için kullanılamaz."
    elif (ek1 and donem) or (ek1a and yaz):
        gerekce = "Sağ üstteki ibare ile başlıktaki staj türü çelişiyor."
    else:
        gerekce = "Belgede EK-1 ve “Yaz stajı” ibareleri birlikte okunmadı."
    return Sonuc(0, Karar.YANLIS, gerekce, (), emin=False)


def _madde_25(okuma: dict) -> Sonuc | None:
    k = okuma["baslik_kutusu"]
    if None in k.values():
        return None
    revizyon = None if bos_mu(k["revizyon_tarihi"]) else tarih_oku(k["revizyon_tarihi"]) or "geçersiz"
    ortak = (
        re.sub(r"\s", "", k["dokuman_no"]).upper() == "ORN.FR.0001"
        and tarih_oku(k["ilk_yayin_tarihi"]) == date(2025, 2, 1)
        and re.sub(r"\s", "", k["sayfa_no"]) == "1/1"
    )
    if ortak and {"revizyon_tarihi": revizyon, "revizyon_no": k["revizyon_no"].strip()} in _SURUMLER:
        return Sonuc(25, Karar.DOGRU, "Başlık kutusu formun geçerli bir sürümüyle aynı.", ())
    return Sonuc(25, Karar.YANLIS, "Başlık kutusu formun iki geçerli sürümünden biriyle aynı değil.", (), emin=False)


_ISARETLER = {19: ("kase", "Kaşe"), 20: ("yetkili_imza", "Yetkilinin imzası"), 22: ("ogrenci_imza", "Öğrencinin imzası")}


def _isaret(no: int, okuma: dict) -> Sonuc:
    """Kaşe ve imzada modelin başarısı ölçülmedi; üye her zaman kendisi bakar."""
    anahtar, ad = _ISARETLER[no]
    i = okuma[anahtar]
    if not i["var"]:
        sorun = f"{ad} görünmüyor."
    elif i["yapistirilmis"]:
        sorun = f"{ad} resim olarak yapıştırılmış görünüyor."
    elif not i["islak"]:
        sorun = f"{ad} ıslak görünmüyor."
    else:
        sorun = ""
    gerekce = f"{sorun or f'{ad} var ve ıslak görünüyor.'} {i['gerekce']}".strip()
    return Sonuc(no, Karar.YANLIS if sorun else Karar.DOGRU, gerekce, (), emin=False)


def _model_maddeleri(okuma: dict) -> dict[int, Sonuc]:
    sonuclar = {0: _madde_0(okuma), 25: _madde_25(okuma), **{no: _isaret(no, okuma) for no in _ISARETLER}}
    for no, alan in ((9, "calisan_sayisi"), (10, "muhendis_sayisi")):
        o = okuma[alan]
        varsayilan = "Yazılan değer uygun." if o["uygun"] else "Yazılan değer uygun değil."
        sonuclar[no] = Sonuc(no, Karar.DOGRU if o["uygun"] else Karar.YANLIS, o["gerekce"] or varsayilan, (alan,))
    return {no: s for no, s in sonuclar.items() if s is not None}


OKUNAN_FARKLI_NOTU = "Belgede okunan değer sistemdeki kayıttan farklı. Belge değiştirilmiş ya da yanlış okunmuş olabilir."
OKUNAMADI_NOTU = "Belgedeki yazı okunamadı, sistemdeki kayda göre karar verildi."


def on_denetle(
    kayit: dict[str, str],
    onay_tarihi: str,
    yukleme: date,
    ilk_yukleme: date,
    bulgu: PdfBulgusu,
    cikti_gunu: date | None = None,
    okuma: dict | None = None,
) -> list[dict]:
    """`cikti_gunu`: PDF'in bu bilgilerle hazırlandığı gün, bilinmiyorsa None."""
    onay = iso_tarih(onay_tarihi)
    onay_yazisi = tarih_yaz(onay) if onay else ""
    tarihler = {"yukleme_tarihi": yukleme, "ilk_yukleme_tarihi": ilk_yukleme}
    ek_notlar: dict[int, list[str]] = {}  # not düşülen maddeye üye kendisi bakar

    def not_dus(no: int, metin: str) -> None:
        if metin not in ek_notlar.setdefault(no, []):
            ek_notlar[no].append(metin)

    if okuma is None:
        belge = kural_belgesi(kayit, onay_tarihi=onay_yazisi, **tarihler)
        # Girişteki denetim, kaşede yazabilecek bilgileri "yanlış" değil "bekliyor" sayar.
        # Kaşe okunmadığı için burada da o ayrım gerekir; 21 ise yalnızca belge aşamasında vardır.
        sonuclar = {s.madde: s for s in denetle(belge, Asama.GIRIS, bugun=yukleme)}
        sonuclar |= {s.madde: s for s in denetle(belge, Asama.BELGE, bugun=yukleme) if s.madde == 21}
    else:
        okunan_onay = okuma["onay_tarihi"]
        if okunan_onay is None:
            not_dus(21, "Belgedeki onay tarihi okunamadı, öğrencinin bildirdiği tarihe göre karar verildi.")
        elif not _ayni_mi("onay_tarihi", okunan_onay, onay_yazisi):
            not_dus(21, "Belgede okunan onay tarihi, öğrencinin bildirdiğinden farklı.")
            onay_yazisi, onay = okunan_onay, tarih_oku(okunan_onay)
        belge = _okunan_belge(kayit, okuma, onay_yazisi, **tarihler)
        sonuclar = {s.madde: s for s in denetle(belge, Asama.BELGE, bugun=yukleme)} | _model_maddeleri(okuma)
        farklar = okuma_farklari(kayit, okuma)
        for s in sonuclar.values():
            for ad in set(s.alanlar) & set(farklar):
                not_dus(s.madde, OKUNAMADI_NOTU if farklar[ad] is None else OKUNAN_FARKLI_NOTU)
        for no, alan, bilgi in ((7, belge.firma_telefon, "telefon"), (8, belge.firma_eposta, "eposta")):
            if bos_mu(alan) and bos_mu(okuma["firma_kasesi"][bilgi]) and not bos_mu(okuma["yetkili_kasesi"][bilgi]):
                not_dus(no, "Bilgi, firma bölümünde değil İmza/Kaşe kutusundaki kaşede yazıyor.")

    for s in sonuclar.values():
        if {a for h in bulgu.farkli_hucreler for a in _HUCRE_ALANLARI.get(h, {h})} & set(s.alanlar):
            not_dus(s.madde, FARKLI_NOTU)
    if onay and cikti_gunu and onay < cikti_gunu:
        not_dus(21, f"Onay tarihi, PDF'in bu bilgilerle hazırlandığı günden ({tarih_yaz(cikti_gunu)}) önce."
                    " Eski bir çıktı imzalanmış olabilir.")  # fmt: skip

    liste = []
    for no, baslik in MADDELER.items():
        s = sonuclar.get(no)
        emin = s.emin if s else True
        if s is None:
            karar, gerekce, notlar, alanlar = INCELENMEDI, _BAKILACAK[no], [], []
        elif s.karar is Karar.BEKLIYOR:
            karar, gerekce = INCELENMEDI, f"{baslik} alanı boş ya da eksik. Kaşede yazdığını kontrol edin."
            notlar, alanlar = list(s.notlar), list(s.alanlar)
        else:
            karar, gerekce = s.karar.value, s.gerekce
            notlar, alanlar = list(s.notlar), list(s.alanlar)
        if no in _KUTU_BOS and MADDE_KUTUSU.get(no, "ogrenci_onayi") in bulgu.bos_kutular:
            gerekce = f"{gerekce} {_KUTU_BOS[no]}" if no == 21 and karar == Karar.YANLIS.value else _KUTU_BOS[no]
            karar, emin = Karar.YANLIS.value, True
        if no in MODEL_VE_PDF_MADDELERI:
            if bulgu.basilmamis:
                notlar.append(BASILMAMIS_NOTU)
            if MADDE_KUTUSU[no] in bulgu.eklenenler:
                notlar.append(EKLENMIS_NOTU)
        if no in ek_notlar:
            notlar += ek_notlar[no]
            emin = False
        liste.append(
            {"madde": no, "baslik": baslik, "karar": karar, "gerekce": gerekce,
             "notlar": notlar, "alanlar": alanlar, "emin": emin}
        )  # fmt: skip
    return liste
