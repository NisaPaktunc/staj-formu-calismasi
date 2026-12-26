"""Yalnızca Supabase deposuna özgü davranışlar. Ortak akışlar test_web.py içinde koşulur."""

import os
from urllib.error import HTTPError

import pytest

from ek1surec.supabase_depo import baglanti_adresi

yerel_kopya = pytest.mark.skipif("EK1_TEST_POSTGRES" not in os.environ, reason="Supabase'in yerel kopyası yok")


def test_vercelin_baglanti_adresi():
    adres = "postgres://postgres.abc:s%40@havuz:6543/postgres?sslmode=require&supa=base-pooler.x"
    assert baglanti_adresi(adres) == "postgres://postgres.abc:s%40@havuz:6543/postgres?sslmode=require"


@pytest.fixture
def kurulu(monkeypatch):
    """Ortam: iki öğrenci, iki üye ve örnek belgeler."""
    from supabase_ortami import bos_depo
    from test_web import Ortam
    from werkzeug.security import generate_password_hash

    from ek1surec import supabase_depo, yerel_depo

    for modul in (supabase_depo, yerel_depo):
        monkeypatch.setattr(modul, "generate_password_hash", lambda s: generate_password_hash(s, "pbkdf2:sha256:1"))
    depo = bos_depo()
    yield Ortam(depo)
    depo.kapat()


@yerel_kopya
def test_gorme_yetkisi_veritabaninda(kurulu):
    """Uygulama kodu süzmese de veritabanı yetkisiz satırı vermez."""
    import psycopg
    from test_web import hazirla

    depo = kurulu.depo
    kimlik = hazirla(kurulu.istemci("ogr"))
    ogr, ogr2, uye = (depo.kullanici_adla(ad) for ad in ("ogr", "ogr2", "uye"))

    def say(k):
        with depo._okur(k) as vt:
            return tuple(
                vt.execute(f"select count(*) as n from ek1.{t}").fetchone()["n"] for t in ("belge", "yukleme")
            )

    sayilar = {k.ad: say(k) for k in (ogr, ogr2, uye)}
    assert sayilar == {"ogr": (1, 0), "ogr2": (0, 0), "uye": (0, 0)}
    from ek1surec.modeller import Durum, YuklemeBilgisi

    y = YuklemeBilgisi(pdf=b"%PDF-", zaman=kurulu.simdi, onay_tarihi="", degerler={}, on_denetim=[])
    assert depo.yukleme_ekle(kimlik, [Durum.IMZA_BEKLIYOR], Durum.YUKLENDI, y)
    sayilar = {k.ad: say(k) for k in (ogr, ogr2, uye)}
    assert sayilar == {"ogr": (1, 1), "ogr2": (0, 0), "uye": (1, 1)}

    for sorgu in ("select sifre_ozeti from ek1.kullanici", "delete from ek1.belge", "select * from ek1.giris_denemesi"):
        with pytest.raises(psycopg.errors.InsufficientPrivilege), depo._okur(uye) as vt:
            vt.execute(sorgu)
    # Rol ve kimlik işlemle birlikte biter, havuzdaki sonraki kullanıcıya geçmez
    with depo._havuz.connection() as vt:
        s = vt.execute("select current_user as rol, current_setting('ek1.kullanici', true) as k").fetchone()
        assert s["rol"] != "ek1_okur" and not s["k"]


@yerel_kopya
def test_supabase_api_rolleri_ulasamaz(kurulu):
    import psycopg

    for rol in ("anon", "authenticated"):
        with pytest.raises(psycopg.errors.InsufficientPrivilege), kurulu.depo._havuz.connection() as vt:
            vt.execute(f"set local role {rol}")
            vt.execute("select * from ek1.belge")


@yerel_kopya
def test_tarayicidan_dogrudan_yukleme(kurulu):
    from supabase_ortami import gonder
    from test_web import durum, hazirla

    from ek1pdf import pdf_uret

    pdf = pdf_uret({})
    c, diger = kurulu.istemci("ogr"), kurulu.istemci("ogr2")
    kimlik = hazirla(c)
    adres_yolu, yukleme = f"/api/belgeler/{kimlik}/yukleme-adresi", f"/api/belgeler/{kimlik}/yukleme"
    assert diger.post(adres_yolu).status_code == 404
    assert f"connect-src 'self' {kurulu.depo.dosya_sunucusu}" in c.get("/form/x").headers["Content-Security-Policy"]
    hedef = c.post(adres_yolu).get_json()
    assert c.put(f"{yukleme}?dosya={hedef['dosya']}").status_code == 400  # henüz gönderilmedi
    assert c.put(f"{yukleme}?dosya=../x").status_code == 400

    with pytest.raises(HTTPError):
        gonder(hedef["adres"], b"merhaba", "text/plain")
    with pytest.raises(HTTPError):
        gonder(hedef["adres"], b"%PDF-" + b"0" * (10 * 1024 * 1024))
    assert gonder(hedef["adres"], pdf) == 200
    assert diger.put(f"{yukleme}?dosya={hedef['dosya']}").status_code == 404
    assert c.put(f"{yukleme}?dosya={hedef['dosya']}&onay_tarihi=2026-06-09").status_code == 204
    assert durum(c, kimlik) == "yuklendi"
    assert c.put(f"{yukleme}?dosya={hedef['dosya']}").status_code == 400  # bir kez kullanılır
    assert kurulu.depo._dosyalar.listele("gecici") == []


@yerel_kopya
def test_dosya_alani_disariya_kapali(kurulu):
    from supabase_ortami import indir

    from ek1surec.supabase_dosya import ALAN

    d = kurulu.depo._dosyalar
    d.yaz("yuklenen/a.pdf", b"%PDF-")
    try:
        for yol in (f"/object/public/{ALAN}/yuklenen/a.pdf", f"/object/{ALAN}/yuklenen/a.pdf"):
            with pytest.raises(HTTPError):
                indir(d._kok + yol)
        assert d.oku("yuklenen/a.pdf") == b"%PDF-" and d.oku("yuklenen/b.pdf") is None
    finally:
        d.sil(["yuklenen/a.pdf"])


@yerel_kopya
def test_sifre_deneme_siniri(kurulu, monkeypatch):
    def dene(ad, sifre, adres="192.0.2.1", **baslik):
        return kurulu.istemci().post("/api/giris", json={"ad": ad, "sifre": sifre},
                                     environ_base={"REMOTE_ADDR": adres}, headers=baslik).status_code  # fmt: skip

    for _ in range(10):
        assert dene("ogr", "yanlis") == 401
    assert dene("ogr", "sifre-ogr") == 429
    # Vercel dışında başlıkla başka yerden geliyormuş gibi yapılamaz
    assert dene("ogr", "sifre-ogr", **{"X-Real-Ip": "192.0.2.9"}) == 429
    assert dene("ogr", "sifre-ogr", "192.0.2.2") == 200  # hesabın sahibi kilitlenmez
    assert dene("ogr", "sifre-ogr") == 429  # onun girişi, deneyen kişinin sayacını sıfırlamaz
    for _ in range(12):  # başarılı giriş kendi sayacını sıfırlar, başka hesap etkilenmez
        assert dene("uye", "sifre-uye") == 200
    monkeypatch.setenv("VERCEL", "1")
    assert dene("ogr", "sifre-ogr", **{"X-Real-Ip": "192.0.2.3"}) == 200
    with kurulu.depo._havuz.connection() as vt:
        kaynaklar = {s["kaynak"] for s in vt.execute("select kaynak from ek1.giris_denemesi")}
        assert kaynaklar and not any("192.0.2" in k for k in kaynaklar)


@yerel_kopya
def test_hesap_basina_toplam_sinir(kurulu, monkeypatch):
    from ek1surec import supabase_depo
    from ek1surec.depo import CokDeneme

    monkeypatch.setattr(supabase_depo, "EN_COK_HESAP_DENEMESI", 3)
    for i in range(3):
        assert kurulu.depo.giris_dogrula("ogr", "yanlis", f"yer{i}") is None
    with pytest.raises(CokDeneme):
        kurulu.depo.giris_dogrula("ogr", "sifre-ogr", "yer9")


@yerel_kopya
def test_yayin_kur(kurulu, monkeypatch):
    kos = kurulu.app.test_cli_runner().invoke
    monkeypatch.setenv("VERCEL_ENV", "preview")
    assert "dokunulmadı" in kos(args=["yayin-kur"]).output and kurulu.depo.kullanici_adla("ogrenci") is None
    monkeypatch.setenv("VERCEL_ENV", "production")
    sonuc = kos(args=["yayin-kur"])
    assert sonuc.exit_code == 1 and "EK1_SIFRE_KOMISYON2" in sonuc.output
    for ad in ("OGRENCI", "KOMISYON1", "KOMISYON2"):
        monkeypatch.setenv(f"EK1_SIFRE_{ad}", "uydurma-" + ad)
    sonuc = kos(args=["yayin-kur"])
    assert sonuc.exit_code == 0, sonuc.output
    assert "uydurma" not in sonuc.output
    c = kurulu.istemci()
    assert c.post("/api/giris", json={"ad": "ogrenci", "sifre": "uydurma-OGRENCI"}).status_code == 200
    assert kos(args=["yayin-kur"]).exit_code == 0
    assert c.get("/api/ben").status_code == 200  # şifre aynıysa yeni yayın oturumu kapatmaz
    belgeler = c.get("/api/belgeler").get_json()
    assert len(belgeler) == 2
    # Sonraki yayın kayıtlara dokunmaz, yalnızca şifreyi yeniler
    monkeypatch.setenv("EK1_SIFRE_OGRENCI", "yeni-uydurma")
    assert kos(args=["yayin-kur"]).exit_code == 0
    assert c.get("/api/belgeler").status_code == 401  # eski şifreyle açılan oturum kapanır
    assert c.post("/api/giris", json={"ad": "ogrenci", "sifre": "yeni-uydurma"}).status_code == 200
    assert c.get("/api/belgeler").get_json() == belgeler


def test_yayin_kur_supabase_yokken(tmp_path):
    from ek1surec.yerel_depo import YerelDepo
    from ek1web import uygulama_kur

    for depo in (None, YerelDepo(tmp_path)):
        sonuc = uygulama_kur(depo, "test").test_cli_runner().invoke(args=["yayin-kur"])
        assert sonuc.exit_code == 0 and "bağlı değil" in sonuc.output
