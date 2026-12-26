"""Belgenin taslaktan komisyon kararına kadar izlediği yol.

Taslak → İmza bekliyor → Yüklendi → Komisyonda → Onaylandı ya da Düzeltme istendi.
Düzeltme istenen belge bilgileri değişmeden yeniden yüklenebilir; bilgi değişirse
eski çıktı geçersiz olduğundan taslağa döner.
"""

from collections.abc import Callable
from datetime import date, datetime

from ek1denetim.belge import TURKIYE
from ek1pdf import pdf_uret

from .depo import Depo
from .modeller import BelgeKaydi, Durum, KararBilgisi, Kullanici, Rol, YuklemeBilgisi
from .on_denetim import (
    FORM_ALANLARI,
    INCELENMEDI,
    MADDELER,
    formdaki_degerler,
    iso_tarih,
    on_denetle,
)
from .okuma import OKUMA_GENISLIGI, OkumaHatasi, Okuyucu, yaniti_dogrula
from .pdf_dosyasi import pdf_incele, sayfa_resmi

EN_UZUN_DEGER = 300
EN_UZUN_ACIKLAMA = 4000

DUZENLENEBILIR = (Durum.TASLAK, Durum.IMZA_BEKLIYOR, Durum.DUZELTME)
OKUNABILIR = (Durum.YUKLENDI, Durum.KOMISYONDA)
YUKLENEBILIR = (Durum.IMZA_BEKLIYOR, Durum.YUKLENDI, Durum.DUZELTME)


class SurecHatasi(Exception):
    """Kullanıcıya gösterilecek hata."""

    def __init__(self, mesaj: str, kod: int = 400):
        super().__init__(mesaj)
        self.kod = kod


class Surec:
    def __init__(self, depo: Depo, simdi: Callable[[], datetime] | None = None, okuyucu: Okuyucu | None = None):
        self.depo = depo
        self.okuyucu = okuyucu  # None: belgeler okunmaz, ilgili maddeler komisyona kalır
        self.simdi = simdi or (lambda: datetime.now(TURKIYE))

    # --- Ortak ---

    def belge(self, belge_id: str, kullanici: Kullanici) -> BelgeKaydi:
        if (belge := self.depo.belge(belge_id, kullanici)) is None:
            raise SurecHatasi("Belge bulunamadı.", 404)
        return belge

    def _rol(self, kullanici: Kullanici, rol: Rol) -> None:
        if kullanici.rol is not rol:
            raise SurecHatasi("Bu işlem için yetkiniz yok.", 403)

    @staticmethod
    def _tamamlandi(oldu: bool) -> None:
        if not oldu:
            raise SurecHatasi("Belgenin durumu bu arada değişti. Sayfayı yenileyin.", 409)

    # --- Öğrenci ---

    def olustur(self, ogrenci: Kullanici) -> str:
        self._rol(ogrenci, Rol.OGRENCI)
        return self.depo.belge_olustur(ogrenci.id, {}, self.simdi())

    def kaydet(self, belge_id: str, ogrenci: Kullanici, degerler: dict[str, str]) -> Durum:
        self._rol(ogrenci, Rol.OGRENCI)
        belge = self.belge(belge_id, ogrenci)
        if set(degerler) - set(FORM_ALANLARI):
            raise SurecHatasi("Tanınmayan alan var.")
        degerler = {ad: d for ad, d in degerler.items() if d}
        if belge.durum not in DUZENLENEBILIR:
            raise SurecHatasi("Yüklenmiş belgenin bilgileri değiştirilemez.", 409)
        if degerler == belge.degerler:
            return belge.durum
        self._tamamlandi(
            self.depo.degerleri_yaz(belge_id, DUZENLENEBILIR, Durum.TASLAK, degerler, self.simdi())
        )
        return Durum.TASLAK

    def pdf(self, belge_id: str, ogrenci: Kullanici) -> bytes:
        """Doldurulmuş formu üretir; taslak ise imza bekleyen duruma geçirir."""
        self._rol(ogrenci, Rol.OGRENCI)
        belge = self.belge(belge_id, ogrenci)
        pdf = pdf_uret(formdaki_degerler(belge.degerler))
        if belge.durum is Durum.TASLAK:
            self._tamamlandi(
                self.depo.durum_yaz(belge_id, [Durum.TASLAK], Durum.IMZA_BEKLIYOR, self.simdi())
            )
        return pdf

    def _yuklenebilir(self, belge_id: str, ogrenci: Kullanici) -> BelgeKaydi:
        self._rol(ogrenci, Rol.OGRENCI)
        belge = self.belge(belge_id, ogrenci)
        if belge.durum not in YUKLENEBILIR:
            raise SurecHatasi("Bu belge şu an yüklenemez. Önce PDF'i indirip imzalatın.", 409)
        return belge

    def yukleme_adresi(self, belge_id: str, ogrenci: Kullanici) -> tuple[str, str] | None:
        """Dosyanın doğrudan gönderileceği yer; None ise dosya uygulamaya gönderilir."""
        return self.depo.yukleme_adresi(self._yuklenebilir(belge_id, ogrenci).id)

    def dogrudan_yuklenen(self, belge_id: str, ogrenci: Kullanici, dosya_id: str) -> bytes:
        belge = self._yuklenebilir(belge_id, ogrenci)
        if (pdf := self.depo.gecici_pdf(belge.id, dosya_id)) is None:
            raise SurecHatasi("Yüklenen dosya bulunamadı. Yeniden deneyin.")
        return pdf

    def yukle(self, belge_id: str, ogrenci: Kullanici, pdf: bytes, onay_tarihi: str) -> None:
        belge = self._yuklenebilir(belge_id, ogrenci)
        if onay_tarihi and iso_tarih(onay_tarihi) is None:
            raise SurecHatasi("Onay tarihi geçerli değil.")
        bulgu = pdf_incele(pdf, lambda: pdf_uret(formdaki_degerler(belge.degerler)))
        self._eski_dosya_mi(belge, bulgu.sayfa_izleri, onay_tarihi)
        simdi = self.simdi()
        bugun = simdi.astimezone(TURKIYE).date()
        ilk = belge.yuklemeler[0].zaman.astimezone(TURKIYE).date() if belge.yuklemeler else bugun
        cikti_gunu = self._cikti_gunu(belge)
        yukleme = YuklemeBilgisi(
            pdf=pdf,
            zaman=simdi,
            onay_tarihi=onay_tarihi,
            degerler=belge.degerler,
            on_denetim=on_denetle(belge.degerler, onay_tarihi, bugun, ilk, bulgu, cikti_gunu),
            izler={
                **bulgu.eklenenler,
                "sayfa": bulgu.sayfa_izleri,
                "cikti_gunu": cikti_gunu.isoformat() if cikti_gunu else "",
            },
        )
        self._tamamlandi(self.depo.yukleme_ekle(belge_id, YUKLENEBILIR, Durum.YUKLENDI, yukleme))

    def oku(self, belge_id: str, kullanici: Kullanici) -> None:
        """Son yüklenen belgeyi yapay zekâya okutur ve ön denetimi yeniler.

        Yüklemeden ayrı çalışır: okuma başarısız olursa OkumaHatasi verir, belge olduğu gibi kalır.
        """
        belge = self.belge(belge_id, kullanici)
        y = belge.son_yukleme
        if y is None or belge.durum not in OKUNABILIR or y.okuma is not None:
            return
        if self.okuyucu is None:
            raise OkumaHatasi("Yapay zekâ bu sitede henüz açılmadı.")
        pdf = self.depo.yuklenen_pdf(y.id, kullanici)
        okuma = yaniti_dogrula(self.okuyucu(sayfa_resmi(pdf, 1, OKUMA_GENISLIGI)))
        bulgu = pdf_incele(pdf, lambda: pdf_uret(formdaki_degerler(y.degerler)))
        gun, ilk = (z.zaman.astimezone(TURKIYE).date() for z in (y, belge.yuklemeler[0]))
        cikti_gunu = iso_tarih(y.izler.get("cikti_gunu"))
        on_denetim = on_denetle(y.degerler, y.onay_tarihi, gun, ilk, bulgu, cikti_gunu, okuma)
        # Bu arada karar verildiyse ya da yeni dosya yüklendiyse okuma yazılmaz.
        self.depo.okuma_yaz(belge_id, y.id, OKUNABILIR, okuma, on_denetim)

    @staticmethod
    def _eski_dosya_mi(belge: BelgeKaydi, izler: list[str], onay_tarihi: str) -> None:
        """Daha önce yüklenmiş dosya, düzeltme yapılmış gibi yeniden gönderilemez."""
        for eski in reversed(belge.yuklemeler):
            if not set(izler) & set(eski.izler.get("sayfa", ())):
                continue
            if eski.degerler != belge.degerler:
                raise SurecHatasi(
                    "Bu dosya, formdaki bilgiler değişmeden önceki çıktı. "
                    "Yeni PDF'i indirip imzalatın ve onun taranmış halini yükleyin."
                )
            # Yalnızca onay tarihi yanlış bildirilmişse aynı dosya yeniden gönderilebilir.
            if belge.durum is Durum.DUZELTME and eski.onay_tarihi == onay_tarihi:
                raise SurecHatasi("Bu, komisyonun düzeltme istediği dosyanın aynısı. Düzeltilmiş belgeyi yükleyin.")

    @staticmethod
    def _cikti_gunu(belge: BelgeKaydi) -> date | None:
        """PDF'in şu anki bilgilerle hazırlandığı gün."""
        if belge.durum is Durum.IMZA_BEKLIYOR:  # bu duruma PDF indirilince geçilir
            return belge.guncelleme.astimezone(TURKIYE).date()
        son = belge.son_yukleme
        return iso_tarih(son.izler.get("cikti_gunu")) if son and son.degerler == belge.degerler else None

    def sil(self, belge_id: str, ogrenci: Kullanici) -> None:
        self._rol(ogrenci, Rol.OGRENCI)
        self.belge(belge_id, ogrenci)
        if not self.depo.belge_sil(belge_id, [Durum.TASLAK, Durum.IMZA_BEKLIYOR]):
            raise SurecHatasi("Komisyona gönderilmiş belge silinemez.", 409)

    # --- Komisyon ---

    def incelemeye_al(self, belge_id: str, uye: Kullanici) -> BelgeKaydi:
        """Üye belgeyi açınca öğrenci artık dosyayı değiştiremez."""
        self._rol(uye, Rol.KOMISYON)
        self.belge(belge_id, uye)
        self.depo.durum_yaz(belge_id, [Durum.YUKLENDI], Durum.KOMISYONDA, self.simdi())
        return self.belge(belge_id, uye)

    def karar_ver(
        self,
        belge_id: str,
        uye: Kullanici,
        *,
        yukleme_id: str,
        onaylandi: bool,
        maddeler: dict[int, bool],
        isyeri_uygun: bool,
        aciklama: str,
    ) -> None:
        self._rol(uye, Rol.KOMISYON)
        belge = self.belge(belge_id, uye)
        if belge.durum is not Durum.KOMISYONDA or belge.son_yukleme.id != yukleme_id:
            raise SurecHatasi("Bu belge için karar verilmiş ya da belge değişmiş. Sayfayı yenileyin.", 409)
        if set(maddeler) - set(MADDELER):
            raise SurecHatasi("Tanınmayan madde var.")
        aciklama = aciklama.strip()
        if onaylandi:
            if eksik := [no for no in MADDELER if no not in maddeler]:
                raise SurecHatasi(f"Karar verilmemiş maddeler var: {', '.join(map(str, eksik))}.")
            if not all(maddeler.values()):
                raise SurecHatasi("“Yanlış” denen madde varken belge onaylanamaz.")
            if not isyeri_uygun:
                raise SurecHatasi("Belge onaylanmadan önce işyerinin uygunluğu işaretlenmeli.")
        elif not aciklama:
            raise SurecHatasi("Düzeltme istemek için öğrenciye bir açıklama yazın.")
        karar = KararBilgisi(
            yukleme_id=yukleme_id,
            uye_id=uye.id,
            onaylandi=onaylandi,
            maddeler=maddeler,
            isyeri_uygun=isyeri_uygun,
            aciklama=aciklama,
            zaman=self.simdi(),
        )
        durum = Durum.ONAYLANDI if onaylandi else Durum.DUZELTME
        self._tamamlandi(self.depo.karar_ekle(belge_id, [Durum.KOMISYONDA], durum, karar))


__all__ = ["INCELENMEDI", "MADDELER", "Surec", "SurecHatasi"]
