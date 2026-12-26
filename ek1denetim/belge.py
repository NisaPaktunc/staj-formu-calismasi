"""Kural motorunun girdisi: formdan okunan ya da ekrana yazılan ham değerler."""

from dataclasses import dataclass, field, fields
from datetime import date, datetime, timedelta, timezone

TURKIYE = timezone(timedelta(hours=3))


@dataclass(frozen=True)
class Kase:
    """Bir bölüme basılmış kaşede okunan bilgiler. Kaşe yoksa bütün alanlar None kalır."""

    ad_soyad: str | None = None
    unvan: str | None = None
    faaliyet_alani: str | None = None
    telefon: str | None = None
    eposta: str | None = None


@dataclass(frozen=True)
class Belge:
    """Değerler formda göründüğü gibi verilir, düzeltilmez ve yorumlanmaz.

    Bir alanın içine doğrudan kaşe basılmışsa kaşedeki yazı o alanın değeridir.
    Alanın dışındaki kaşeler bulundukları bölüme göre `firma_kasesi` ya da
    `yetkili_kasesi` olur.
    """

    # Öğrencinin
    ogrenci_no: str | None = None
    ogrenci_ad_soyad: str | None = None
    tc_kimlik_no: str | None = None
    uyruk: str | None = None  # numaranın yanına yazıldıysa boş bırakılabilir
    ogrenci_eposta: str | None = None
    ogrenci_telefon: str | None = None
    staj_turu_ve_gun: str | None = None
    # Staj yapılan yerin
    firma_adi: str | None = None
    faaliyet_alani: str | None = None
    firma_telefon: str | None = None
    firma_eposta: str | None = None
    calisan_sayisi: str | None = None
    muhendis_sayisi: str | None = None
    yurt_disi: str | None = None
    baslama_tarihi: str | None = None
    bitis_tarihi: str | None = None
    cumartesi: str | None = None
    ucret: str | None = None
    firma_kasesi: Kase = field(default_factory=Kase)
    # İşveren veya yetkilinin
    yetkili_ad_soyad: str | None = None
    yetkili_unvan: str | None = None
    yetkili_eposta: str | None = None
    yetkili_telefon: str | None = None
    yetkili_kasesi: Kase = field(default_factory=Kase)
    # Öğrencinin onayı
    onay_tarihi: str | None = None
    # Sistemin kaydettiği tarihler; formda yazmaz
    yukleme_tarihi: date | None = None  # bu dosyanın yüklendiği gün
    ilk_yukleme_tarihi: date | None = None  # boşsa yukleme_tarihi kullanılır

    def __post_init__(self):
        for ad in ("yukleme_tarihi", "ilk_yukleme_tarihi"):
            object.__setattr__(self, ad, _gune_cevir(getattr(self, ad)))

    @classmethod
    def sozlukten(cls, veri: dict) -> "Belge":
        """JSON'dan gelen sözlüğü çevirir. Yükleme tarihleri ISO biçimindedir."""
        bilinen = {f.name for f in fields(cls)}
        if fazla := set(veri) - bilinen:
            raise ValueError(f"Bilinmeyen alan: {', '.join(sorted(fazla))}")
        veri = dict(veri)
        for ad in ("firma_kasesi", "yetkili_kasesi"):
            veri[ad] = Kase(**(veri.get(ad) or {}))
        for ad in ("yukleme_tarihi", "ilk_yukleme_tarihi"):
            if isinstance(veri.get(ad), str):
                metin = veri[ad]
                veri[ad] = (
                    date.fromisoformat(metin) if len(metin) == 10 else datetime.fromisoformat(metin)
                )
        return cls(**veri)


def _gune_cevir(deger: date | None) -> date | None:
    """Sunucu saati UTC olabilir; yükleme günü Türkiye saatine göre belirlenir."""
    if isinstance(deger, datetime):
        if deger.tzinfo is None:
            raise ValueError("Yükleme zamanı saat dilimi içermeli")
        return deger.astimezone(TURKIYE).date()
    return deger
