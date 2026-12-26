"""Ekranlar ve ekranları kural motoruna, PDF'e ve sürece bağlayan servis.

Kişisel bilgiler günlüğe yazılmaz.
"""

import hashlib
import hmac
import logging
import os
import secrets
from datetime import datetime, timedelta
from pathlib import Path

import click
from flask import Flask, jsonify, redirect, request
from werkzeug.exceptions import HTTPException

from ek1denetim.belge import TURKIYE
from ek1pdf import YazilamayanAlan
from ek1surec import Surec, SurecHatasi
from ek1surec.depo import CokDeneme, Depo
from ek1surec.modeller import Rol
from ek1surec.okuma import VARSAYILAN_MODEL, GeminiOkuyucu, Okuyucu
from ek1surec.ornekler import HESAPLAR, hesaplari_kur, hesaplari_sifrele, ornekleri_kur
from ek1surec.pdf_dosyasi import UygunsuzPdf
from ek1surec.supabase_dosya import DosyaAlani, DosyaHatasi
from ek1surec.yerel_depo import YerelDepo

from . import belgeler, denetim

SUPABASE_AYARLARI = ("POSTGRES_URL", "SUPABASE_URL", "SUPABASE_SECRET_KEY")
EN_KISA_SIFRE = 10
OTURUM_SURESI = timedelta(hours=12)
HTTP_MESAJLARI = {
    404: "Aranan bulunamadı.",
    413: "Dosya çok büyük.",
    500: "Sunucuda beklenmeyen bir hata oldu. Biraz sonra yeniden deneyin.",
}


def _gizli_anahtar(klasor: Path) -> str:
    """Oturum çerezini imzalayan anahtar; ilk çalışmada üretilir."""
    yol = klasor / "gizli_anahtar"
    try:
        with open(os.open(yol, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as dosya:
            dosya.write(secrets.token_hex(32))
    except FileExistsError:
        pass
    return yol.read_text()


def _okuyucu() -> Okuyucu | None:
    """Anahtar yoksa belgeler okunmaz; site aynı şekilde çalışır."""
    anahtar = os.environ.get("GEMINI_API_KEY", "").strip()
    return GeminiOkuyucu(anahtar, os.environ.get("EK1_MODEL", "").strip() or VARSAYILAN_MODEL) if anahtar else None


def varsayilan_uygulama() -> Flask:
    """Supabase ayarları varsa onu, yoksa yerelde `veri/` klasörünü kullanır.

    Vercel'de dosyalar kalıcı değildir. Supabase bağlanana kadar orada yalnızca giriş
    gerektirmeyen form denemesi açılır.
    """
    ayarlar = [os.environ.get(ad, "").strip() for ad in SUPABASE_AYARLARI]
    if all(ayarlar):
        from ek1surec.supabase_depo import SupabaseDepo

        veritabani, adres, anahtar = ayarlar
        # Oturum anahtarı ayrı bir ayar istemesin diye Supabase anahtarından türetilir.
        oturum = hmac.new(anahtar.encode(), b"ek1-oturum", hashlib.sha256).hexdigest()
        return uygulama_kur(
            SupabaseDepo(veritabani, DosyaAlani(adres, anahtar)), oturum, guvenli_cerez=True, okuyucu=_okuyucu()
        )
    if os.environ.get("VERCEL"):
        return uygulama_kur(None, secrets.token_hex(32), guvenli_cerez=True)
    klasor = Path(os.environ.get("EK1_VERI", "veri"))
    return uygulama_kur(YerelDepo(klasor), _gizli_anahtar(klasor), okuyucu=_okuyucu())


def uygulama_kur(depo: Depo | None, gizli_anahtar: str, simdi=None, guvenli_cerez=False, okuyucu: Okuyucu | None = None) -> Flask:
    app = Flask(__name__, static_folder="static", static_url_path="")
    simdi = simdi or (lambda: datetime.now(TURKIYE))
    app.config.update(
        SECRET_KEY=gizli_anahtar,
        MAX_CONTENT_LENGTH=32 * 1024,
        SESSION_COOKIE_NAME="ek1",
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=guvenli_cerez,
        PERMANENT_SESSION_LIFETIME=OTURUM_SURESI,  # çerez kopyalansa da bundan sonra geçmez
        SIMDI=simdi,
    )
    app.json.ensure_ascii = False
    if depo is not None:
        app.extensions["ek1_surec"] = Surec(depo, simdi, okuyucu)
    app.register_blueprint(denetim.uclar)
    app.register_blueprint(belgeler.uclar)
    _sayfalar(app)
    _hatalar(app)
    _komutlar(app, depo)

    @app.before_request
    def baska_siteden_istek():
        # Tarayıcı bu başlığı başka bir siteden gelen istekte sunucunun izni olmadan gönderemez.
        if request.method not in ("GET", "HEAD", "OPTIONS") and "X-EK1" not in request.headers:
            return jsonify(hata="İstek bu siteden gelmiyor."), 403

    izinler = "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'self'; object-src 'none'"
    if depo is not None and depo.dosya_sunucusu:
        izinler += f"; connect-src 'self' {depo.dosya_sunucusu}"

    @app.after_request
    def guvenlik_basliklari(yanit):
        yanit.headers["Content-Security-Policy"] = izinler
        yanit.headers["X-Content-Type-Options"] = "nosniff"
        yanit.headers["Referrer-Policy"] = "no-referrer"
        yanit.headers["X-Robots-Tag"] = "noindex"
        if request.path.startswith("/api/"):
            yanit.headers["Cache-Control"] = "no-store"
        return yanit

    return app


def _sayfalar(app: Flask) -> None:
    """Sayfaların kendisinde bilgi yoktur; bilgi, yetkiyi denetleyen uçlardan gelir."""

    @app.get("/")
    def ana_sayfa():
        if "ek1_surec" not in app.extensions:
            return redirect("/deneme")
        if (k := belgeler.oturumdaki()) is None:
            return app.send_static_file("giris.html")
        return redirect("/komisyon" if k.rol is Rol.KOMISYON else "/ana-sayfa")

    for adres, dosya in {
        "/deneme": "form.html",
        "/form/<kimlik>": "form.html",
        "/ana-sayfa": "ana-sayfa.html",
        "/belgelerim": "belgelerim.html",
        "/komisyon": "komisyon.html",
        "/inceleme/<kimlik>": "inceleme.html",
        "/takvim": "staj-takvimi.html",
        "/sorular": "sorular.html",
        "/kurallar": "kurallar.html",
        "/istatistik": "istatistik.html",
    }.items():
        app.add_url_rule(
            adres, dosya + adres, lambda kimlik=None, dosya=dosya: app.send_static_file(dosya)
        )


def _hatalar(app: Flask) -> None:
    @app.errorhandler(SurecHatasi)
    def surec_hatasi(hata: SurecHatasi):
        return jsonify(hata=str(hata)), hata.kod

    @app.errorhandler(YazilamayanAlan)
    def yazilamayan(hata: YazilamayanAlan):
        return jsonify(hata=str(hata), alanlar=hata.alanlar), 422

    @app.errorhandler(UygunsuzPdf)
    def uygunsuz_pdf(hata: UygunsuzPdf):
        return jsonify(hata=str(hata)), 400

    @app.errorhandler(CokDeneme)
    def cok_deneme(hata: CokDeneme):
        return jsonify(hata="Çok fazla yanlış deneme oldu. 15 dakika sonra yeniden deneyin."), 429

    @app.errorhandler(DosyaHatasi)
    def dosya_hatasi(hata: DosyaHatasi):
        logging.getLogger(__name__).error("%s", hata)
        return jsonify(hata="Dosya alanına ulaşılamadı. Biraz sonra yeniden deneyin."), 502

    @app.errorhandler(HTTPException)
    def http_hatasi(hata: HTTPException):
        if hata.code < 400:
            return hata  # yönlendirme
        if request.path.startswith("/api/"):
            return jsonify(hata=HTTP_MESAJLARI.get(hata.code, "İstek işlenemedi.")), hata.code
        return app.send_static_file("hata.html"), hata.code


def _komutlar(app: Flask, depo: Depo | None) -> None:
    @app.cli.command("kur")
    def kur():
        """Deneme hesaplarını ve örnek belgeleri kurar. Var olan belgeleri siler."""
        if depo is None:
            raise click.ClickException("Kayıt yeri yok.")
        sifreler = hesaplari_kur(depo)
        simdi = app.config["SIMDI"]()
        ornekleri_kur(depo, simdi, denetim.varsayilan_yil(simdi.astimezone(TURKIYE).date()))
        for ad, sifre in sifreler.items():
            click.echo(f"{ad:10} {sifre}")
        click.echo("Şifreler yalnızca bir kez gösterilir." if sifreler else "Hesaplar zaten vardı, şifreler değişmedi.")

    @app.cli.command("yayin-kur")
    def yayin_kur():
        """Vercel her yayında çalıştırır: Supabase'i ve deneme hesaplarını hazırlar, kayıtları silmez."""
        if depo is None or depo.dosya_sunucusu is None:
            click.echo("Supabase bağlı değil; yalnızca /deneme açılacak.")
            return
        if os.environ.get("VERCEL_ENV", "production") != "production":
            click.echo("Deneme yayını; veritabanına dokunulmadı.")
            return
        adlar = {ad: f"EK1_SIFRE_{ad.upper()}" for ad, _, _ in HESAPLAR}
        sifreler = {ad: os.environ.get(ayar, "").strip() for ad, ayar in adlar.items()}
        if kisa := [adlar[ad] for ad, s in sifreler.items() if len(s) < EN_KISA_SIFRE]:
            raise click.ClickException(
                f"Vercel ayarlarında en az {EN_KISA_SIFRE} karakterlik şifre gerekiyor: {', '.join(kisa)}"
            )
        depo.kur()
        ilk_kurulum = depo.kullanici_adla(HESAPLAR[0][0]) is None
        hesaplari_sifrele(depo, sifreler)
        if ilk_kurulum:
            simdi = app.config["SIMDI"]()
            ornekleri_kur(depo, simdi, denetim.varsayilan_yil(simdi.astimezone(TURKIYE).date()))
        click.echo("Supabase hazır.")
