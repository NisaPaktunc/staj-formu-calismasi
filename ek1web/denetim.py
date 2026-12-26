"""Giriş gerektirmeyen, hiçbir şey saklamayan uçlar: denetim, takvim ve deneme PDF'i."""

from datetime import date, timedelta

from flask import Blueprint, Response, current_app, jsonify, request

from ek1denetim import VARSAYILAN, Asama, denetle, takvim
from ek1denetim.belge import TURKIYE
from ek1denetim.bicimler import eh_oku
from ek1pdf import pdf_uret
from ek1surec import EN_UZUN_DEGER, SurecHatasi
from ek1surec.on_denetim import FORM_ALANLARI, formdaki_degerler, iso_tarih, kural_belgesi

uclar = Blueprint("denetim", __name__)


def bugun() -> date:
    return current_app.config["SIMDI"]().astimezone(TURKIYE).date()


def duz_yazi_mi(deger) -> bool:
    """Veritabanının saklayamadığı karakterler (NUL, yarım Unicode çifti) kabul edilmez."""
    return isinstance(deger, str) and not any(k == "\0" or "\ud800" <= k <= "\udfff" for k in deger)


def degerleri_oku() -> dict[str, str]:
    veri = request.get_json()
    if not isinstance(veri, dict) or not all(
        duz_yazi_mi(d) and len(d) <= EN_UZUN_DEGER for d in veri.values()
    ):
        raise SurecHatasi(f"Değerler en çok {EN_UZUN_DEGER} karakterlik yazı olmalı.")
    if set(veri) - set(FORM_ALANLARI):
        raise SurecHatasi("Tanınmayan alan var.")
    return veri


def pdf_yaniti(pdf: bytes, ad: str = "ek1-staj-formu.pdf", indir: bool = True) -> Response:
    tur = "attachment" if indir else "inline"
    return Response(
        pdf,
        mimetype="application/pdf",
        headers={"Content-Disposition": f'{tur}; filename="{ad}"'},
    )


def basvuru_donemi(yil: int) -> tuple[date, date]:
    return date(yil, *VARSAYILAN.basvuru_ilk_gun), date(yil, *VARSAYILAN.basvuru_son_gun)


def varsayilan_yil(gun: date) -> int:
    """Başvurusu henüz bitmemiş ilk yaz; yoksa takvimi bilinen son yaz."""
    yillar = takvim.yillar()
    return next((y for y in yillar if gun <= basvuru_donemi(y)[1]), yillar[-1])


def _takvim_ozeti(baslama: date | None, bitis: date | None, cumartesi: bool, gun: date) -> dict | None:
    if baslama is None or (donem := takvim.staj_donemi(baslama.year)) is None:
        return None
    onerilen = takvim.onerilen_bitis(baslama, cumartesi)
    basvuru_ilk, basvuru_son = basvuru_donemi(baslama.year)
    kural_son_gun = takvim.son_yukleme_gunu(baslama)
    son_gun = min(kural_son_gun, basvuru_son)
    ozet = {
        "onerilen_bitis": onerilen.isoformat(),
        "donem_icinde": baslama >= donem.ilk_gun
        and (donem.son_gun is None or onerilen <= donem.son_gun),
        "basvuru_ilk_gun": basvuru_ilk.isoformat(),
        "son_yukleme_gunu": son_gun.isoformat(),
        "son_gun_basvurudan": son_gun < kural_son_gun,
        "son_gun_gecti": gun > son_gun,
        "is_gunleri": [],
        "tatiller": [],
    }
    if bitis and timedelta(0) <= bitis - baslama <= timedelta(days=366):
        aralik = (baslama + timedelta(days=i) for i in range((bitis - baslama).days + 1))
        ozet["is_gunleri"] = [g.isoformat() for g in aralik if takvim.is_gunu_mu(g, cumartesi)]
        ozet["tatiller"] = [
            {"tarih": g.isoformat(), "ad": ad} for g, ad in takvim.aradaki_tatiller(baslama, bitis)
        ]
    return ozet


@uclar.get("/api/takvim")
def takvim_bilgisi():
    """Takvim ekranının ihtiyaç duyduğu staj dönemi ve tatiller."""
    gun = bugun()
    secilen = varsayilan_yil(gun)
    return jsonify(
        varsayilan_yil=secilen,
        yillar={
            yil: {
                "ilk_gun": donem.ilk_gun.isoformat(),
                "son_gun": donem.son_gun and donem.son_gun.isoformat(),
                "basvuru_ilk_gun": basvuru_donemi(yil)[0].isoformat(),
                "basvuru_son_gun": basvuru_donemi(yil)[1].isoformat(),
                "tatiller": {g.isoformat(): ad for g, ad in takvim.yil_tatilleri(yil)},
            }
            for yil in takvim.yillar()
            if yil >= min(gun.year, secilen) and (donem := takvim.staj_donemi(yil))
        },
    )


@uclar.post("/api/denetle")
def denetle_istegi():
    """Ekrandaki değerleri denetler. Tarihler ISO biçiminde gelir."""
    veri = degerleri_oku()
    gun = bugun()
    belge = kural_belgesi(veri)
    return jsonify(
        sonuclar=[s.sozluge() for s in denetle(belge, Asama.GIRIS, bugun=gun)],
        takvim=_takvim_ozeti(
            iso_tarih(veri.get("baslama_tarihi")),
            iso_tarih(veri.get("bitis_tarihi")),
            bool(eh_oku(belge.cumartesi)),
            gun,
        ),
    )


@uclar.post("/api/pdf")
def deneme_pdf():
    """Giriş yapmadan denenen formun PDF'i."""
    return pdf_yaniti(pdf_uret(formdaki_degerler(degerleri_oku())))
