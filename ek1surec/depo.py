"""Kayıtların saklandığı yerin arayüzü.

Yerelde `YerelDepo` (SQLite ve klasör), Vercel'de `SupabaseDepo` kullanılır.

Görme yetkisi burada uygulanır: öğrenci yalnızca kendi belgelerini, komisyon en az bir
kez yüklenmiş bütün belgeleri görür. Supabase'de bu ayrım veritabanının satır güvenliği kuralıdır.
"""

from collections.abc import Collection
from datetime import datetime
from typing import Protocol

from .modeller import BelgeKaydi, Durum, KararBilgisi, Kullanici, Rol, YuklemeBilgisi


class CokDeneme(Exception):
    """Kısa sürede çok fazla yanlış şifre denendi."""


class Depo(Protocol):
    # Tarayıcının doğrudan dosya gönderdiği sunucu; None ise dosyalar uygulamadan geçer
    dosya_sunucusu: str | None

    # Kullanıcılar
    def kullanici_ekle(self, ad: str, gorunen_ad: str, rol: Rol, sifre: str | None) -> Kullanici: ...
    def sifre_yaz(self, kullanici_id: str, sifre: str) -> None: ...  # şifre aynıysa bir şey değişmez
    def kullanici_adla(self, ad: str) -> Kullanici | None: ...
    def kullanici(self, kullanici_id: str) -> Kullanici | None: ...
    # `kaynak`: isteğin geldiği yerin özeti; deneme sınırı buna göre sayılır
    def giris_dogrula(self, ad: str, sifre: str, kaynak: str = "") -> Kullanici | None: ...

    # Okuma: yetkisi olmayan kullanıcıya None ya da boş liste döner
    def belgeler(self, kullanici: Kullanici) -> list[BelgeKaydi]: ...
    def belge(self, belge_id: str, kullanici: Kullanici) -> BelgeKaydi | None: ...
    def yuklenen_pdf(self, yukleme_id: str, kullanici: Kullanici) -> bytes | None: ...

    # Tarayıcı ile dosya sunucusu arasında doğrudan aktarım. Yetkiyi `Surec` denetler,
    # indirme adresi ise yetkisi olmayana verilmez. Doğrudan aktarım yoksa None döner.
    def yukleme_adresi(self, belge_id: str) -> tuple[str, str] | None: ...  # dosya kimliği, adres
    def gecici_pdf(self, belge_id: str, dosya_id: str) -> bytes | None: ...  # bir kez okunur
    def indirme_adresi(self, yukleme_id: str, kullanici: Kullanici, ad: str) -> str | None: ...

    # Yazma: belge `beklenen` durumlardan birinde değilse hiçbir şey değişmez, False döner.
    # Böylece aynı anda gelen iki istek birbirinin üzerine yazamaz.
    def belge_olustur(self, sahip_id: str, degerler: dict[str, str], zaman: datetime) -> str: ...
    def degerleri_yaz(
        self, belge_id: str, beklenen: Collection[Durum], durum: Durum, degerler: dict[str, str], zaman: datetime
    ) -> bool: ...
    def durum_yaz(
        self, belge_id: str, beklenen: Collection[Durum], durum: Durum, zaman: datetime
    ) -> bool: ...
    def yukleme_ekle(
        self, belge_id: str, beklenen: Collection[Durum], durum: Durum, yukleme: YuklemeBilgisi
    ) -> bool: ...
    # Yalnızca belgenin son yüklemesine ve daha önce okunmadıysa yazar
    def okuma_yaz(
        self, belge_id: str, yukleme_id: str, beklenen: Collection[Durum], okuma: dict, on_denetim: list[dict]
    ) -> bool: ...
    def karar_ekle(
        self, belge_id: str, beklenen: Collection[Durum], durum: Durum, karar: KararBilgisi
    ) -> bool: ...
    def belge_sil(self, belge_id: str, beklenen: Collection[Durum]) -> bool: ...
    def belgeleri_sil(self) -> None: ...
