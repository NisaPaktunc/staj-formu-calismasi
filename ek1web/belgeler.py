"""Giriş, belgeler, yükleme ve komisyon uçları."""

import hashlib
import hmac
import os
from functools import wraps

from flask import Blueprint, Response, current_app, g, jsonify, redirect, request, session

from ek1denetim.belge import TURKIYE
from ek1pdf import sablon_oku
from ek1surec import INCELENMEDI, Surec, SurecHatasi
from ek1surec.istatistik import karar_ozeti
from ek1surec.modeller import BelgeKaydi, Durum, KomisyonKarari, Kullanici, Rol
from ek1surec.okuma import OkumaHatasi
from ek1surec.on_denetim import BASILMAMIS_NOTU, MADDELER, formdaki_degerler, okuma_farklari
from ek1surec.ornekler import ornekleri_kur
from ek1surec.pdf_dosyasi import EN_BUYUK_DOSYA, sayfa_resmi, sayfa_sayisi
from ek1surec.rapor import rapor_uret
from ek1surec.uyarilar import belge_uyarilari, tekrar_notlari

from .denetim import basvuru_donemi, bugun, degerleri_oku, duz_yazi_mi, pdf_yaniti, varsayilan_yil

uclar = Blueprint("belgeler", __name__, url_prefix="/api")

# Maddenin belgedeki yeri: şablondaki hücre adları
MADDE_YERLERI = {
    0: ["belge_turu"], 1: ["ogrenci_no"], 2: ["ogrenci_ad_soyad"], 3: ["tc_ve_uyruk"],
    4: ["ogrenci_iletisim"], 5: ["firma_adi"], 6: ["faaliyet_alani"], 7: ["firma_telefon"],
    8: ["firma_eposta"], 9: ["calisan_sayisi"], 10: ["muhendis_sayisi"], 11: ["yurt_disi"],
    12: ["baslama_tarihi", "bitis_tarihi"], 13: ["cumartesi"], 14: ["ucret"],
    15: ["yetkili_ad_soyad"], 16: ["yetkili_unvan"], 17: ["yetkili_eposta"], 18: ["yetkili_telefon"],
    19: ["firma_imza_kase"], 20: ["firma_imza_kase"], 21: ["ogrenci_imza_tarih"],
    22: ["ogrenci_imza_tarih"], 25: ["baslik_kutusu"],
    26: ["baslama_tarihi", "bitis_tarihi", "staj_turu_ve_gun"],
}  # fmt: skip
_MADDE_DEGERLERI = {
    3: ("tc_kimlik_no", "uyruk"), 4: ("ogrenci_eposta", "ogrenci_telefon"),
    12: ("baslama_tarihi", "bitis_tarihi"), 21: (), 26: ("staj_turu_ve_gun",),
}  # fmt: skip


def surec() -> Surec:
    if (s := current_app.extensions.get("ek1_surec")) is None:
        raise SurecHatasi("Bu yayında hesap ve kayıt özelliği henüz açık değil.", 503)
    return s


def oturumdaki() -> Kullanici | None:
    depo = surec().depo
    kimlik = session.get("kullanici")
    kullanici = depo.kullanici(kimlik) if kimlik else None
    # Şifre değiştiyse eski şifreyle açılmış oturum geçersizdir.
    return kullanici if kullanici and session.get("iz") == kullanici.sifre_izi else None


def girisli(islev):
    @wraps(islev)
    def sarmal(*a, **k):
        g.kullanici = oturumdaki()
        if g.kullanici is None:
            raise SurecHatasi("Oturum kapalı. Yeniden giriş yapın.", 401)
        return islev(*a, **k)

    return sarmal


# --- Oturum ---


def _kisi(k: Kullanici) -> dict:
    return {"ad": k.gorunen_ad, "rol": k.rol.value}


def _kaynak() -> str:
    """İsteğin geldiği adresin özeti; adresin kendisi saklanmaz.

    X-Real-Ip başlığına yalnızca onu kendisi yazan Vercel'de güvenilir.
    """
    adres = request.headers.get("X-Real-Ip") if os.environ.get("VERCEL") else None
    anahtar = current_app.config["SECRET_KEY"].encode()
    return hmac.new(anahtar, (adres or request.remote_addr or "").encode(), hashlib.sha256).hexdigest()[:16]


@uclar.post("/giris")
def giris():
    veri = request.get_json()
    ad, sifre = (veri.get("ad"), veri.get("sifre")) if isinstance(veri, dict) else (None, None)
    if not duz_yazi_mi(ad) or not duz_yazi_mi(sifre):
        raise SurecHatasi("Kullanıcı adı ve şifre yazılmalı.")
    if (kullanici := surec().depo.giris_dogrula(ad.strip(), sifre, _kaynak())) is None:
        raise SurecHatasi("Kullanıcı adı ya da şifre yanlış.", 401)
    session.clear()
    session["kullanici"] = kullanici.id
    session["iz"] = kullanici.sifre_izi
    return jsonify(_kisi(kullanici))


@uclar.post("/cikis")
def cikis():
    session.clear()
    return "", 204


@uclar.get("/ben")
@girisli
def ben():
    return jsonify(_kisi(g.kullanici))


# --- Belgeler ---


def _karar(k: KomisyonKarari) -> dict:
    return {
        "onaylandi": k.onaylandi,
        "uye": k.uye_adi,
        "zaman": k.zaman.isoformat(),
        "aciklama": k.aciklama,
        "isyeri_uygun": k.isyeri_uygun,
        "yukleme_id": k.yukleme_id,
        "maddeler": k.maddeler,
        "yanlislar": [MADDELER[no] for no, dogru in sorted(k.maddeler.items()) if not dogru],
    }


def _ozet(b: BelgeKaydi) -> dict:
    """Listede görünen bilgiler. Komisyon, öğrencinin yüklenmemiş değişikliklerini görmez."""
    komisyon_mu = g.kullanici.rol is Rol.KOMISYON
    y = b.son_yukleme
    d = y.degerler if komisyon_mu else b.degerler
    durum = b.durum
    if komisyon_mu and durum in (Durum.TASLAK, Durum.IMZA_BEKLIYOR):
        durum = Durum.DUZELTME
    return {
        "id": b.id,
        "durum": durum.value,
        "okuma_acik": surec().okuyucu is not None,
        "guncelleme": b.guncelleme.isoformat(),
        "ogrenci": d.get("ogrenci_ad_soyad", ""),
        "ogrenci_no": d.get("ogrenci_no", ""),
        "firma": d.get("firma_adi", ""),
        "baslama": d.get("baslama_tarihi", ""),
        "bitis": d.get("bitis_tarihi", ""),
        "yukleme": y and {
            "id": y.id,
            "zaman": y.zaman.isoformat(),
            "sira": len(b.yuklemeler),
            "okundu": y.okuma is not None,
            "yanlis": sum(m["karar"] == "yanlış" for m in y.on_denetim),
            "basilmamis": any(BASILMAMIS_NOTU in m["notlar"] for m in y.on_denetim),
            # Öğrenci, komisyon belgeyi açmadan bunları düzeltebilir
            "eksikler": [m["gerekce"] for m in y.on_denetim if m["madde"] in (19, 20, 21, 22) and m["karar"] == "yanlış"],
            "incelenmedi": sum(m["karar"] == INCELENMEDI for m in y.on_denetim),
        },
        "karar": b.son_karar and _karar(b.son_karar),
    }  # fmt: skip


@uclar.get("/belgeler")
@girisli
def belgeler():
    return jsonify([_ozet(b) for b in surec().depo.belgeler(g.kullanici)])


@uclar.post("/belgeler")
@girisli
def belge_ekle():
    return jsonify(id=surec().olustur(g.kullanici)), 201


@uclar.get("/belgeler/<belge_id>")
@girisli
def belge_oku(belge_id: str):
    b = surec().belge(belge_id, g.kullanici)
    if g.kullanici.rol is Rol.KOMISYON:
        return jsonify(_ozet(b))
    return jsonify(_ozet(b) | {"degerler": b.degerler})


@uclar.delete("/belgeler/<belge_id>")
@girisli
def belge_sil(belge_id: str):
    surec().sil(belge_id, g.kullanici)
    return "", 204


@uclar.put("/belgeler/<belge_id>/degerler")
@girisli
def degerleri_kaydet(belge_id: str):
    return jsonify(durum=surec().kaydet(belge_id, g.kullanici, degerleri_oku()).value)


@uclar.post("/belgeler/<belge_id>/pdf")
@girisli
def belge_pdf(belge_id: str):
    return pdf_yaniti(surec().pdf(belge_id, g.kullanici))


@uclar.post("/belgeler/<belge_id>/yukleme-adresi")
@girisli
def yukleme_adresi(belge_id: str):
    """Vercel büyük dosyayı kabul etmez; varsa dosyanın doğrudan gönderileceği adresi verir."""
    dosya, adres = surec().yukleme_adresi(belge_id, g.kullanici) or (None, None)
    return jsonify(dosya=dosya, adres=adres)


@uclar.put("/belgeler/<belge_id>/yukleme")
@girisli
def yukle(belge_id: str):
    if dosya := request.args.get("dosya"):
        pdf = surec().dogrudan_yuklenen(belge_id, g.kullanici, dosya)
    else:
        request.max_content_length = EN_BUYUK_DOSYA
        pdf = request.get_data()
    surec().yukle(belge_id, g.kullanici, pdf, request.args.get("onay_tarihi", ""))
    return "", 204


@uclar.post("/belgeler/<belge_id>/oku")
@girisli
def oku(belge_id: str):
    """Okuma olmazsa da hata sayılmaz: belge komisyona ön kararsız maddelerle gider."""
    try:
        surec().oku(belge_id, g.kullanici)
    except OkumaHatasi as hata:
        return jsonify(okundu=False, neden=str(hata))
    return jsonify(okundu=True, neden="")


# --- Yüklenen dosyalar ---


def _yuklenen(yukleme_id: str) -> bytes:
    if (pdf := surec().depo.yuklenen_pdf(yukleme_id, g.kullanici)) is None:
        raise SurecHatasi("Dosya bulunamadı.", 404)
    return pdf


@uclar.get("/yuklemeler/<yukleme_id>/pdf")
@girisli
def yuklenen_pdf(yukleme_id: str):
    ad = "imzali-ek1.pdf"
    if adres := surec().depo.indirme_adresi(yukleme_id, g.kullanici, ad):
        return redirect(adres)
    return pdf_yaniti(_yuklenen(yukleme_id), ad)


@uclar.get("/yuklemeler/<yukleme_id>/sayfa/<int:no>")
@girisli
def yuklenen_sayfa(yukleme_id: str, no: int):
    if (resim := sayfa_resmi(_yuklenen(yukleme_id), no)) is None:
        raise SurecHatasi("Sayfa bulunamadı.", 404)
    return Response(resim, mimetype="image/jpeg")


@uclar.get("/belgeler/<belge_id>/rapor")
@girisli
def rapor(belge_id: str):
    """Son kararın raporu; öğrenci kendi belgesininkini indirebilir."""
    b = surec().belge(belge_id, g.kullanici)
    if b.son_karar is None:
        raise SurecHatasi("Bu belge için henüz karar verilmedi.", 404)
    return pdf_yaniti(rapor_uret(b, b.son_karar), "ek1-denetim-raporu.pdf")


# --- Komisyon ---


@uclar.get("/istatistik")
@girisli
def istatistik():
    if g.kullanici.rol is not Rol.KOMISYON:
        raise SurecHatasi("Bu işlem için yetkiniz yok.", 403)
    return jsonify(karar_ozeti(surec().depo.belgeler(g.kullanici)))


def _yer(no: int) -> list[list[float]]:
    """Maddenin sayfadaki kutuları, sayfa boyunun yüzdesi olarak [sol, üst, en, boy]."""
    s = sablon_oku()
    en, boy = s.sayfa
    kutular = {**s.hucreler, **s.bos_kalacak, **s.diger_yerler}
    return [
        [round(100 * v, 2) for v in (x0 / en, y0 / boy, (x1 - x0) / en, (y1 - y0) / boy)]
        for x0, y0, x1, y1 in (kutular[ad] for ad in MADDE_YERLERI[no])
    ]


@uclar.post("/belgeler/<belge_id>/incele")
@girisli
def incele(belge_id: str):
    b = surec().incelemeye_al(belge_id, g.kullanici)
    y = b.son_yukleme
    kayit = formdaki_degerler(y.degerler)
    digerleri = [d for d in surec().depo.belgeler(g.kullanici) if d.id != b.id]
    tekrarlar = tekrar_notlari(y, digerleri)
    farklar = okuma_farklari(y.degerler, y.okuma) if y.okuma else {}
    maddeler = [
        {
            **m,
            "okunan": " / ".join(
                farklar[a] or "boş" for a in m["alanlar"] if a in farklar and farklar[a] is not None
            ),
            "kayit": " / ".join(
                kayit[a] for a in _MADDE_DEGERLERI.get(m["madde"], MADDE_YERLERI[m["madde"]]) if kayit.get(a)
            ),
            "notlar": m["notlar"] + tekrarlar.get(m["madde"], []),
            "yerler": _yer(m["madde"]),
        }
        for m in y.on_denetim
    ]
    return jsonify(
        _ozet(b)
        | {
            "maddeler": maddeler,
            "uyarilar": belge_uyarilari(b, digerleri, basvuru_donemi),
            "sayfa_sayisi": sayfa_sayisi(_yuklenen(y.id)),
            "onay_tarihi": y.onay_tarihi,
            "gecmis": [_karar(k) for k in reversed(b.kararlar)],
        }
    )


@uclar.post("/belgeler/<belge_id>/karar")
@girisli
def karar(belge_id: str):
    v = request.get_json()
    try:
        maddeler = {int(no): d for no, d in v["maddeler"].items()}
        bilgiler = dict(
            yukleme_id=v["yukleme_id"], onaylandi=v["onaylandi"], maddeler=maddeler,
            isyeri_uygun=v["isyeri_uygun"], aciklama=v["aciklama"],
        )  # fmt: skip
        mantiksal = [v["onaylandi"], v["isyeri_uygun"], *maddeler.values()]
        gecerli = all(isinstance(d, bool) for d in mantiksal) and all(
            duz_yazi_mi(v[a]) and len(v[a]) <= 4000 for a in ("yukleme_id", "aciklama")
        )
    except (KeyError, TypeError, ValueError, AttributeError):
        gecerli = False
    if not gecerli:
        raise SurecHatasi("Karar bilgileri eksik ya da geçersiz.")
    surec().karar_ver(belge_id, g.kullanici, **bilgiler)
    return "", 204


@uclar.post("/ornekler/sifirla")
@girisli
def ornekleri_sifirla():
    if g.kullanici.rol is not Rol.KOMISYON:
        raise SurecHatasi("Bu işlem için yetkiniz yok.", 403)
    simdi = current_app.config["SIMDI"]().astimezone(TURKIYE)
    ornekleri_kur(surec().depo, simdi, varsayilan_yil(bugun()))
    return "", 204
