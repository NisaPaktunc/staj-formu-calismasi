"""Kuralla karar verilen maddeler ve 9 ile 10 için girişteki ön kontrol.

Her madde (belge, asama, ayar, bugun) alır ve Sonuc döndürür.
"""

import re
from datetime import date

from . import takvim
from .ayarlar import Ayarlar
from .belge import Belge
from .bicimler import (
    bos_mu,
    cep_telefonu_uygun,
    dahili_mi,
    eh_oku,
    eposta_uygun,
    kucuk,
    tarih_oku,
    tarih_yaz,
    telefon_uygun,
    temizle,
)
from .sonuc import Asama, Karar, Sonuc


def _sonuc(madde: int, sorunlar: list[str], dogruysa: str, alanlar: tuple[str, ...], **ek) -> Sonuc:
    """Birden çok alanı olan maddeler hangisinin sorunlu olduğunu `sorunlu_alanlar` ile verir."""
    if sorunlar:
        return Sonuc(madde, Karar.YANLIS, " ".join(sorunlar), alanlar, **ek)
    return Sonuc(madde, Karar.DOGRU, dogruysa, alanlar, **ek)


# --- Öğrencinin ---


def madde_1(b: Belge, asama: Asama, ayar: Ayarlar, bugun: date) -> Sonuc:
    no = temizle(b.ogrenci_no)
    son_yil = (b.yukleme_tarihi or bugun).year
    sorunlar = []
    if bos_mu(no):
        sorunlar.append("Öğrenci numarası yazılmamış.")
    elif not re.fullmatch(r"[0-9]+", no):
        sorunlar.append("Öğrenci numarası yalnızca rakamdan oluşmalı.")
    elif len(no) != 12:
        sorunlar.append(f"Öğrenci numarası 12 hane olmalı, {len(no)} hane yazılmış.")
    else:
        if no[4:9] != "10203":
            sorunlar.append("5-9. haneler 10203 olmalı (bölüm kodu).")
        if not ayar.ilk_giris_yili <= int(no[:4]) <= son_yil:
            sorunlar.append(f"Giriş yılı {ayar.ilk_giris_yili} ile {son_yil} arasında olmalı.")
    return _sonuc(1, sorunlar, "Öğrenci numarası düzene uyuyor.", ("ogrenci_no",))


def _harf_mi(sozcuk: str, ayar: Ayarlar) -> bool:
    parcalar = sozcuk.split("-") if ayar.tireli_ad_kabul else [sozcuk]
    return all(p.isalpha() for p in parcalar)


def _ad_sorunlari(sozcukler: list[str], ayar: Ayarlar) -> list[str]:
    sorunlar = []
    if not all(_harf_mi(s, ayar) for s in sozcukler):
        sorunlar.append("Ad soyad yalnızca harf ve boşluk içermeli.")
    if len(sozcukler) < 2:
        sorunlar.append("Ad ve soyad birlikte yazılmalı.")
    if any(len(s) < 2 for s in sozcukler):
        sorunlar.append("Tek harfli sözcük var.")
    return sorunlar


def madde_2(b: Belge, asama: Asama, ayar: Ayarlar, bugun: date) -> Sonuc:
    if bos_mu(b.ogrenci_ad_soyad):
        sorunlar = ["Ad soyad yazılmamış."]
    else:
        sorunlar = _ad_sorunlari(temizle(b.ogrenci_ad_soyad).split(), ayar)
    return _sonuc(2, sorunlar, "Ad soyad uygun.", ("ogrenci_ad_soyad",))


def tc_kontrol_haneleri_uygun(no: str) -> bool:
    h = [int(k) for k in no]
    onuncu = (sum(h[0:9:2]) * 7 - sum(h[1:8:2])) % 10
    return h[9] == onuncu and h[10] == sum(h[:10]) % 10


def madde_3(b: Belge, asama: Asama, ayar: Ayarlar, bugun: date) -> Sonuc:
    # Numaranın yanına uyruk yazılabilir: "10000000146 / T.C."
    m = re.fullmatch(r"([0-9]+)(?:(?:\s*[/,(|–-]\s*|\s+)([^0-9]*))?", temizle(b.tc_kimlik_no))
    sorunlar = []
    if bos_mu(b.tc_kimlik_no):
        sorunlar.append("Kimlik numarası yazılmamış.")
    elif m is None:
        sorunlar.append("Kimlik numarası yalnızca rakamdan oluşmalı.")
    elif len(m[1]) != 11:
        sorunlar.append(f"Kimlik numarası 11 hane olmalı, {len(m[1])} hane yazılmış.")
    else:
        if m[1][0] == "0":
            sorunlar.append("Kimlik numarası 0 ile başlayamaz.")
        if not tc_kontrol_haneleri_uygun(m[1]):
            sorunlar.append("Kimlik numarasının kontrol haneleri tutmuyor.")
        if m[1].startswith("99") and bos_mu(b.uyruk) and bos_mu(m[2]):
            sorunlar.append("Numara 99 ile başlıyor (yabancı kimlik numarası), uyruk yazılmamış.")
    return _sonuc(3, sorunlar, "Kimlik numarası geçerli.", ("tc_kimlik_no", "uyruk"))


def madde_4(b: Belge, asama: Asama, ayar: Ayarlar, bugun: date) -> Sonuc:
    sorunlar = {}
    if bos_mu(b.ogrenci_eposta):
        sorunlar["ogrenci_eposta"] = "E-posta yazılmamış."
    elif not eposta_uygun(b.ogrenci_eposta):
        sorunlar["ogrenci_eposta"] = "E-posta adresi biçime uymuyor."
    if bos_mu(b.ogrenci_telefon):
        sorunlar["ogrenci_telefon"] = "Telefon yazılmamış."
    elif not cep_telefonu_uygun(b.ogrenci_telefon, ayar):
        sorunlar["ogrenci_telefon"] = "Telefon, 5 ile başlayan 10 haneli tek bir cep numarası olmalı."
    return _sonuc(
        4, list(sorunlar.values()), "E-posta ve cep telefonu uygun.",
        ("ogrenci_eposta", "ogrenci_telefon"), sorunlu_alanlar=tuple(sorunlar),
    )  # fmt: skip


# --- Staj yapılan yerin ---


def _dolu_mu(madde: int, ad: str, alan: str, deger: str | None, kasede: str | None = None) -> Sonuc:
    if not bos_mu(deger):
        return Sonuc(madde, Karar.DOGRU, f"{ad} yazılmış.", (alan,))
    if not bos_mu(kasede):
        return Sonuc(madde, Karar.DOGRU, f"{ad} kaşede yazıyor.", (alan,))
    return Sonuc(madde, Karar.YANLIS, f"{ad} yazılmamış.", (alan,))


def madde_5(b: Belge, asama: Asama, ayar: Ayarlar, bugun: date) -> Sonuc:
    # Kaşe yalnızca doğrudan bu alana basılmışsa geçerli; o zaman değer zaten alandadır.
    return _dolu_mu(5, "Firma adı", "firma_adi", b.firma_adi)


def madde_6(b: Belge, asama: Asama, ayar: Ayarlar, bugun: date) -> Sonuc:
    return _dolu_mu(
        6, "Faaliyet alanı", "faaliyet_alani", b.faaliyet_alani, b.firma_kasesi.faaliyet_alani
    )


def _kase_istisnali(
    madde: int, ad: str, alan: str, kase_alani: str, deger, kasede, uygun, asama: Asama, ayar: Ayarlar
) -> Sonuc:
    """Alan doluysa kurala uymalı; boşsa ilgili bölümdeki kaşede bilgi bulunmalı."""
    if not bos_mu(deger):
        return _sonuc(madde, [] if uygun(deger) else [f"{ad} biçime uymuyor."], f"{ad} uygun.", (alan,))
    alanlar = (alan, kase_alani)
    if asama is Asama.GIRIS:
        return Sonuc(
            madde,
            Karar.BEKLIYOR,
            f"{ad} boş. Boş kalırsa ilgili bölüme basılacak kaşede yazmalı.",
            alanlar,
        )
    if bos_mu(kasede):
        return Sonuc(madde, Karar.YANLIS, f"{ad} yazılmamış, kaşede de yok.", alanlar)
    if uygun(kasede):
        return Sonuc(madde, Karar.DOGRU, f"{ad} kaşede yazıyor.", alanlar)
    if ayar.kasedeki_deger_bicime_uymali:
        return Sonuc(madde, Karar.YANLIS, f"{ad} yalnızca kaşede var ve biçime uymuyor.", alanlar)
    return Sonuc(
        madde,
        Karar.DOGRU,
        f"{ad} kaşede yazıyor.",
        alanlar,
        notlar=("Kaşedeki değer biçime uymuyor; kural yalnızca yazılı olmasını istiyor.",),
        emin=False,
    )


def madde_7(b: Belge, asama: Asama, ayar: Ayarlar, bugun: date) -> Sonuc:
    return _kase_istisnali(
        7, "Firma telefonu", "firma_telefon", "firma_kasesi", b.firma_telefon,
        b.firma_kasesi.telefon, lambda d: telefon_uygun(d, ayar), asama, ayar,
    )  # fmt: skip


def madde_8(b: Belge, asama: Asama, ayar: Ayarlar, bugun: date) -> Sonuc:
    return _kase_istisnali(
        8, "Firma e-postası", "firma_eposta", "firma_kasesi", b.firma_eposta,
        b.firma_kasesi.eposta, eposta_uygun, asama, ayar,
    )  # fmt: skip


def _eh(madde: int, ad: str, alan: str, deger: str | None, ayar: Ayarlar) -> Sonuc:
    if bos_mu(deger):
        return Sonuc(madde, Karar.YANLIS, f"{ad} boş bırakılmış.", (alan,))
    if eh_oku(deger, ayar) is None:
        # işaretleme (X, daire) komisyona sorulacak
        return Sonuc(madde, Karar.YANLIS, f"{ad} E, H, Evet ya da Hayır olmalı.", (alan,), emin=False)
    return Sonuc(madde, Karar.DOGRU, f"{ad} doğru biçimde yazılmış.", (alan,))


def madde_11(b: Belge, asama: Asama, ayar: Ayarlar, bugun: date) -> Sonuc:
    return _eh(11, "Yurt dışı stajı bilgisi", "yurt_disi", b.yurt_disi, ayar)


def madde_12(b: Belge, asama: Asama, ayar: Ayarlar, bugun: date) -> Sonuc:
    alanlar = ("baslama_tarihi", "bitis_tarihi")
    sorunlar, tarihler, sorunlu = [], [], []
    for ad, alan in zip(("Başlama", "Bitiş"), alanlar):
        deger = getattr(b, alan)
        tarih = tarih_oku(deger, ayar)
        tarihler.append(tarih)
        if tarih is None:
            sorunlu.append(alan)
        if bos_mu(deger):
            sorunlar.append(f"{ad} tarihi yazılmamış.")
        elif tarih is None:
            sorunlar.append(f"{ad} tarihi gün, ay, yıl biçimine uymuyor ya da takvimde yok.")
    baslama, bitis = tarihler
    if baslama and bitis and baslama >= bitis:
        sorunlar.append("Başlama tarihi bitiş tarihinden önce olmalı.")
        sorunlu.extend(alanlar)
    return _sonuc(
        12, sorunlar, "Staj tarihleri uygun yazılmış.", alanlar, sorunlu_alanlar=tuple(sorunlu)
    )


def madde_13(b: Belge, asama: Asama, ayar: Ayarlar, bugun: date) -> Sonuc:
    return _eh(13, "Cumartesi çalışma bilgisi", "cumartesi", b.cumartesi, ayar)


def madde_14(b: Belge, asama: Asama, ayar: Ayarlar, bugun: date) -> Sonuc:
    return _eh(14, "Ücret bilgisi", "ucret", b.ucret, ayar)


# --- İşveren veya yetkilinin ---


def _unvansiz_sozcukler(metin: str, ayar: Ayarlar) -> list[str]:
    """Baştaki unvanları ve nerede olursa olsun noktalı unvanları atar."""
    sozcukler = re.sub(r"\.(?=\S)", ". ", metin).split()

    def unvan(s: str) -> bool:
        return kucuk(s.rstrip(".")) in ayar.unvanlar

    while sozcukler and unvan(sozcukler[0]):
        sozcukler.pop(0)
    return [s for s in sozcukler if not (s.endswith(".") and unvan(s))]


def madde_15(b: Belge, asama: Asama, ayar: Ayarlar, bugun: date) -> Sonuc:
    alanlar = ("yetkili_ad_soyad", "yetkili_kasesi")
    deger = b.yetkili_kasesi.ad_soyad if bos_mu(b.yetkili_ad_soyad) else b.yetkili_ad_soyad
    if bos_mu(deger):
        return Sonuc(15, Karar.YANLIS, "Yetkilinin adı soyadı yazılmamış.", alanlar)
    sozcukler = _unvansiz_sozcukler(temizle(deger), ayar)
    tam = [s for s in sozcukler if not re.fullmatch(r"[^\W\d_]\.", s)]
    kisaltma_sayisi = len(sozcukler) - len(tam)
    sorunlar = _ad_sorunlari(tam, ayar)
    if tam and kisaltma_sayisi:  # "H. Yılmaz": kısaltma ad yerine geçer
        sorunlar = [s for s in sorunlar if s != "Ad ve soyad birlikte yazılmalı."]
    return _sonuc(15, sorunlar, "Yetkilinin adı soyadı uygun.", alanlar)


def madde_16(b: Belge, asama: Asama, ayar: Ayarlar, bugun: date) -> Sonuc:
    return _dolu_mu(16, "Görev unvanı", "yetkili_unvan", b.yetkili_unvan, b.yetkili_kasesi.unvan)


def madde_17(b: Belge, asama: Asama, ayar: Ayarlar, bugun: date) -> Sonuc:
    return _kase_istisnali(
        17, "Yetkili e-postası", "yetkili_eposta", "yetkili_kasesi", b.yetkili_eposta,
        b.yetkili_kasesi.eposta, eposta_uygun, asama, ayar,
    )  # fmt: skip


def madde_18(b: Belge, asama: Asama, ayar: Ayarlar, bugun: date) -> Sonuc:
    def uygun(d):
        return telefon_uygun(d, ayar)

    if dahili_mi(b.yetkili_telefon, ayar):
        alanlar = ("yetkili_telefon", "firma_telefon", "firma_kasesi", "yetkili_kasesi")
        firma_numaralari = [
            n
            for n in (b.firma_telefon, b.firma_kasesi.telefon, b.yetkili_kasesi.telefon)
            if not bos_mu(n)
        ]
        yeterli = (
            any(map(uygun, firma_numaralari))
            if ayar.dahili_icin_firma_numarasi_gecerli_olmali
            else bool(firma_numaralari)
        )
        if yeterli:
            return Sonuc(18, Karar.DOGRU, "Dahili numara, firmanın numarası da yazılı.", alanlar)
        if asama is Asama.GIRIS and bos_mu(b.firma_telefon):
            return Sonuc(
                18, Karar.BEKLIYOR, "Dahili numara yazılmış; firmanın numarası kaşede yazmalı.", alanlar
            )
        return Sonuc(
            18, Karar.YANLIS, "Dahili numara yazılmış ama firmanın uygun bir numarası yok.", alanlar
        )
    return _kase_istisnali(
        18, "Yetkili telefonu", "yetkili_telefon", "yetkili_kasesi", b.yetkili_telefon,
        b.yetkili_kasesi.telefon, uygun, asama, ayar,
    )  # fmt: skip


# --- Öğrencinin onayı ---


def madde_21(b: Belge, asama: Asama, ayar: Ayarlar, bugun: date) -> Sonuc:
    alanlar = ("onay_tarihi", "yukleme_tarihi", "ilk_yukleme_tarihi", "baslama_tarihi")
    onay = tarih_oku(b.onay_tarihi, ayar)
    baslama = tarih_oku(b.baslama_tarihi, ayar)
    # Onay, yüklenen dosyanın kendi tarihiyle karşılaştırılır: düzeltmeden sonra
    # yeniden imzalanan belgenin onayı ilk yüklemeden sonra olabilir.
    teslim = b.yukleme_tarihi
    if ayar.teslimde_ilk_yukleme_gecerli:
        teslim = b.ilk_yukleme_tarihi or teslim

    sorunlar = []
    if bos_mu(b.onay_tarihi):
        sorunlar.append("Onay tarihi yazılmamış.")
    elif onay is None:
        sorunlar.append("Onay tarihi gün, ay, yıl biçimine uymuyor ya da takvimde yok.")
    elif b.yukleme_tarihi and onay > b.yukleme_tarihi:
        sorunlar.append(
            f"Onay tarihi ({tarih_yaz(onay)}) yükleme tarihinden ({tarih_yaz(b.yukleme_tarihi)}) sonra."
        )
    if b.yukleme_tarihi is None:
        sorunlar.append("Belgenin yükleme tarihi bilinmiyor.")
    if baslama is None:
        sorunlar.append("Staj başlama tarihi okunamadığı için teslim süresi hesaplanamadı (madde 12).")
    elif teslim and (kalan := (baslama - teslim).days) < ayar.teslim_gun_sayisi:
        sure = f"{kalan} gün önce" if kalan > 0 else "başlangıç günü" if kalan == 0 else "başladıktan sonra"
        sorunlar.append(
            f"Belge staj başlangıcından en az {ayar.teslim_gun_sayisi} gün önce yüklenmeliydi, "
            f"{sure} yüklenmiş. Son gün {tarih_yaz(takvim.son_yukleme_gunu(baslama, ayar))} idi."
        )
    return _sonuc(
        21, sorunlar, "Onay tarihi uygun, belge zamanında yüklenmiş.", alanlar,
        emin=b.yukleme_tarihi is not None,
    )  # fmt: skip


# --- Staj tarihlerinin uygunluğu ---


def gun_sayisi_oku(deger: str | None) -> int | None:
    """ "Staj Türü ve Gün Sayısı" alanındaki gün sayısı. Tek bir sayıya varılamıyorsa None."""
    metin = kucuk(deger or "")
    # "2. staj, 20 gün" gibi yazımlarda gün sözcüğünün önündeki sayı esas alınır.
    sayilar = re.findall(r"([0-9]+)\s*(?:iş\s*)?gün", metin) or re.findall(r"[0-9]+", metin)
    if not sayilar and re.search(r"\byirmi(?:\s*(?:iş\s*)?gün|\W*$)", metin):
        return 20
    farkli = {int(s) for s in sayilar}
    return farkli.pop() if len(farkli) == 1 else None


def madde_26(b: Belge, asama: Asama, ayar: Ayarlar, bugun: date) -> Sonuc:
    alanlar = ("staj_turu_ve_gun", "baslama_tarihi", "bitis_tarihi", "cumartesi")
    sorunlar, notlar, emin = [], [], True

    if gun_sayisi_oku(b.staj_turu_ve_gun) != ayar.staj_is_gunu:
        sorunlar.append(f"Gün sayısı alanında {ayar.staj_is_gunu} gün yazmalı.")

    baslama, bitis = tarih_oku(b.baslama_tarihi, ayar), tarih_oku(b.bitis_tarihi, ayar)
    if baslama is None or bitis is None or baslama >= bitis:
        sorunlar.append("Staj tarihleri uygun olmadığı için iş günü hesaplanamadı (madde 12).")
        return _sonuc(26, sorunlar, "", alanlar)

    donem = takvim.staj_donemi(baslama.year)
    if donem is None:
        sorunlar.append(f"{baslama.year} yazı için akademik takvim verisi yok, tarihler denetlenemedi.")
        return _sonuc(26, sorunlar, "", alanlar, emin=False)

    if (bitis - baslama).days > 366:
        sorunlar.append("Başlama ve bitiş tarihleri arasında bir yıldan uzun süre var.")
        return _sonuc(26, sorunlar, "", alanlar)

    cumartesi = eh_oku(b.cumartesi, ayar)
    if cumartesi is None:
        notlar.append("Cumartesi bilgisi okunamadı, cumartesiler iş günü sayılmadı.")
    sayi = takvim.is_gunu_sayisi(baslama, bitis, bool(cumartesi))
    if sayi != ayar.staj_is_gunu:
        sorunlar.append(f"Tarihler arasında {sayi} iş günü var, {ayar.staj_is_gunu} olmalı.")
    if tatiller := takvim.aradaki_tatiller(baslama, bitis):
        liste = ", ".join(f"{tarih_yaz(g)} {ad}" for g, ad in tatiller)
        notlar.append(f"Aradaki tatiller: {liste}.")

    for ad, gun in (("Başlama", baslama), ("Bitiş", bitis)):
        if not takvim.is_gunu_mu(gun, bool(cumartesi)):
            notlar.append(f"{ad} tarihi ({tarih_yaz(gun)}) iş günü değil, tatile ya da hafta sonuna denk geliyor.")

    if baslama < donem.ilk_gun:
        sorunlar.append(
            f"Staj, bütünleme sınavları bittikten sonra, en erken {tarih_yaz(donem.ilk_gun)} günü başlayabilir."
        )
    if donem.son_gun is None:
        notlar.append("Sonraki güz yarıyılının takvimi yayımlanmadığı için bitiş sınırı denetlenmedi.")
    elif bitis > donem.son_gun:
        sorunlar.append(
            f"Staj güz yarıyılı başlamadan, en geç {tarih_yaz(donem.son_gun)} günü bitmeli."
        )
    return _sonuc(
        26, sorunlar, f"{sayi} iş günü, izin verilen dönemin içinde.", alanlar, notlar=tuple(notlar)
    )


# --- 9 ve 10: yalnızca girişte ön kontrol, karar modelin ---

_SAYI_SOZCUGU = (
    "bir|iki|üç|dört|beş|altı|yedi|sekiz|dokuz|on|yirmi|otuz|kırk|elli|altmış|yetmiş|seksen|doksan|yüz|bin"
)
_SAYI = re.compile(rf"(?:{_SAYI_SOZCUGU})+")
_ALAN_DEGIL = re.compile(rf"mühendis\w*|müh|kişi|adet|tane|toplam|yaklaşık|ve|(?:{_SAYI_SOZCUGU})+")


def _sayi_var(deger: str | None) -> bool:
    metin = kucuk(deger or "")
    if rakamlar := re.findall(r"[0-9]+", metin):
        return any(int(r) > 0 for r in rakamlar)
    return any(_SAYI.fullmatch(s) for s in re.findall(r"[^\W\d_]+", metin))


def on_kontrol_9(b: Belge, asama: Asama, ayar: Ayarlar, bugun: date) -> Sonuc:
    sorunlar = [] if _sayi_var(b.calisan_sayisi) else ["Çalışan sayısı sıfırdan büyük bir sayı olmalı."]
    return _sonuc(9, sorunlar, "Çalışan sayısı yazılmış.", ("calisan_sayisi",))


def on_kontrol_10(b: Belge, asama: Asama, ayar: Ayarlar, bugun: date) -> Sonuc:
    sorunlar = []
    if not _sayi_var(b.muhendis_sayisi):
        sorunlar.append("Mühendis sayısı sıfırdan büyük bir sayı olmalı.")
    sozcukler = re.findall(r"[^\W\d_]+", kucuk(b.muhendis_sayisi or ""))
    if all(_ALAN_DEGIL.fullmatch(s) for s in sozcukler):
        sorunlar.append("Mühendislerin alanı da yazılmalı, örneğin: 2 (Bilgisayar).")
    return _sonuc(10, sorunlar, "Mühendis sayısı ve alanı yazılmış.", ("muhendis_sayisi",))
