import os
from datetime import datetime
from io import BytesIO

import pytest
from ortak import TEMEL
from pypdf import PdfReader, PdfWriter
from werkzeug.security import generate_password_hash

from ek1denetim.belge import TURKIYE
from ek1surec import yerel_depo
from ek1surec.modeller import Rol
from ek1surec.on_denetim import KURAL_ALANLARI
from ek1surec.yerel_depo import YerelDepo
from ek1web import uygulama_kur, varsayilan_uygulama
from ek1web.denetim import varsayilan_yil

FORM = {k: v for k, v in TEMEL.items() if k in KURAL_ALANLARI}
FORM |= {"baslama_tarihi": "2026-08-03", "bitis_tarihi": "2026-08-28", "dogum_tarihi": "2005-01-01"}
BASLIK = {"X-EK1": "1"}


class Ortam:
    def __init__(self, depo):
        self.simdi = datetime(2026, 6, 10, 12, tzinfo=TURKIYE)
        self.depo = depo
        for ad, rol in (("ogr", Rol.OGRENCI), ("ogr2", Rol.OGRENCI), ("uye", Rol.KOMISYON), ("uye2", Rol.KOMISYON)):
            self.depo.kullanici_ekle(ad, ad.upper(), rol, "sifre-" + ad)
        self.app = uygulama_kur(self.depo, "test", simdi=lambda: self.simdi)

    def istemci(self, ad=None):
        c = self.app.test_client()
        c.environ_base["HTTP_X_EK1"] = "1"
        if ad:
            assert c.post("/api/giris", json={"ad": ad, "sifre": "sifre-" + ad}).status_code == 200
        return c


# Supabase'in yerel kopyası çalışıyorsa akış testleri onunla da koşulur (tests/supabase/README.md)
DEPOLAR = ["yerel", *(["supabase"] if "EK1_TEST_POSTGRES" in os.environ else [])]


@pytest.fixture(params=DEPOLAR)
def ortam(request, tmp_path, monkeypatch):
    # Şifre özeti bilerek yavaştır; testlerde hızlısı yeter
    def hizli(s):
        return generate_password_hash(s, "pbkdf2:sha256:1")

    monkeypatch.setattr(yerel_depo, "generate_password_hash", hizli)
    if request.param == "yerel":
        yield Ortam(YerelDepo(tmp_path))
        return
    from supabase_ortami import bos_depo

    from ek1surec import supabase_depo

    monkeypatch.setattr(supabase_depo, "generate_password_hash", hizli)
    depo = bos_depo()
    yield Ortam(depo)
    depo.kapat()


@pytest.fixture
def taranmis():
    """Sistemin metin katmanını taşımayan, geçerli bir PDF."""
    y = PdfWriter()
    y.add_blank_page(595, 842)
    cikti = BytesIO()
    y.write(cikti)
    return cikti.getvalue()


def hazirla(c, form=FORM):
    """Belge açar, doldurur, PDF'ini indirir."""
    kimlik = c.post("/api/belgeler").get_json()["id"]
    assert c.put(f"/api/belgeler/{kimlik}/degerler", json=form).status_code == 200
    assert c.post(f"/api/belgeler/{kimlik}/pdf").mimetype == "application/pdf"
    return kimlik


def yukle(c, kimlik, pdf, onay="2026-06-09"):
    return c.put(f"/api/belgeler/{kimlik}/yukleme?onay_tarihi={onay}", data=pdf, content_type="application/pdf")


def karar(c, kimlik, inceleme, onaylandi, aciklama="", isyeri=True, **degisen):
    maddeler = {str(m["madde"]): True for m in inceleme["maddeler"]} | degisen
    return c.post(f"/api/belgeler/{kimlik}/karar", json={
        "yukleme_id": inceleme["yukleme"]["id"], "onaylandi": onaylandi, "maddeler": maddeler,
        "isyeri_uygun": isyeri, "aciklama": aciklama})  # fmt: skip


def durum(c, kimlik):
    return c.get(f"/api/belgeler/{kimlik}").get_json()["durum"]


# --- Denetim ve deneme PDF'i: giriş gerekmez ---


def test_dogru_form(ortam):
    yanit = ortam.istemci().post("/api/denetle", json=FORM).get_json()
    assert {s["karar"] for s in yanit["sonuclar"]} == {"doğru"}
    t = yanit["takvim"]
    assert t["onerilen_bitis"] == "2026-08-28" and t["son_yukleme_gunu"] == "2026-07-14"
    assert len(t["is_gunleri"]) == 20 and not t["son_gun_gecti"]


def test_bos_form(ortam):
    yanit = ortam.istemci().post("/api/denetle", json={}).get_json()
    assert yanit["takvim"] is None and len(yanit["sonuclar"]) == 19


def test_basvuru_son_gunu_20_gunden_once_dolabilir(ortam):
    form = FORM | {"baslama_tarihi": "2026-08-17", "bitis_tarihi": "2026-09-11"}
    t = ortam.istemci().post("/api/denetle", json=form).get_json()["takvim"]
    assert t["son_yukleme_gunu"] == "2026-07-20" and t["son_gun_basvurudan"]


@pytest.mark.parametrize("ilk, son", [("0002-08-03", ""), ("2026-08-03", "9999-12-31"), ("2026-08-28", "2026-08-03")])
def test_yazarken_olusan_uc_tarihler(ortam, ilk, son):
    form = FORM | {"baslama_tarihi": ilk, "bitis_tarihi": son}
    assert ortam.istemci().post("/api/denetle", json=form).status_code == 200


@pytest.mark.parametrize("veri", [[], {"firma_adi": 5}, {"yok_boyle": "a"}, {"firma_adi": "a" * 301}])
def test_bozuk_istek(ortam, veri):
    assert ortam.istemci().post("/api/denetle", json=veri).status_code == 400


def test_takvim(ortam):
    t = ortam.istemci().get("/api/takvim").get_json()
    assert t["varsayilan_yil"] == 2026 and set(t["yillar"]) == {"2026", "2027"}
    yaz = t["yillar"]["2026"]
    assert yaz["tatiller"]["2026-07-15"]
    assert (yaz["basvuru_ilk_gun"], yaz["basvuru_son_gun"]) == ("2026-06-01", "2026-07-20")


@pytest.mark.parametrize(
    "adres", ["/deneme", "/ana-sayfa", "/belgelerim", "/komisyon", "/takvim", "/sorular", "/kurallar", "/istatistik", "/form/x", "/inceleme/x", "/yok"]
)
def test_her_sayfa_temayi_stilden_once_uygular(ortam, adres):
    sayfa = ortam.istemci().get(adres).get_data(as_text=True)
    assert 0 < sayfa.index('src="/tema.js"') < sayfa.index('href="/stil.css"')


def test_varsayilan_yil():
    from datetime import date

    assert varsayilan_yil(date(2026, 7, 20)) == 2026
    assert varsayilan_yil(date(2026, 7, 21)) == 2027
    assert varsayilan_yil(date(2030, 1, 1)) == 2027


def test_deneme_pdf(ortam):
    c = ortam.istemci()
    yanit = c.post("/api/pdf", json=FORM)
    assert yanit.mimetype == "application/pdf" and yanit.headers["Cache-Control"] == "no-store"
    metin = PdfReader(BytesIO(yanit.data)).pages[0].extract_text()
    assert "03.08.2026" in metin and "01.01.2005" in metin and "20 gün" in metin
    yanit = c.post("/api/pdf", json=FORM | {"firma_eposta": "a" * 300})
    assert yanit.status_code == 422 and yanit.get_json()["alanlar"] == ["firma_eposta"]


# --- Oturum ve yetki ---


def test_giris(ortam):
    c = ortam.istemci()
    assert c.get("/api/ben").status_code == 401
    for ad, sifre in (("ogr", "yanlis"), ("yok", "sifre-ogr"), ("ogr", "")):
        assert c.post("/api/giris", json={"ad": ad, "sifre": sifre}).status_code == 401
    assert c.post("/api/giris", json=[]).status_code == 400
    c = ortam.istemci("ogr")
    assert c.get("/api/ben").get_json() == {"ad": "OGR", "rol": "ogrenci"}
    assert c.get("/").location == "/ana-sayfa"
    c.post("/api/cikis")
    assert c.get("/api/ben").status_code == 401


def test_sifresiz_hesapla_girilemez(ortam):
    ortam.depo.kullanici_ekle("kapali", "Kapalı", Rol.OGRENCI, None)
    assert ortam.istemci().post("/api/giris", json={"ad": "kapali", "sifre": ""}).status_code == 401


def test_baska_siteden_istek_reddedilir(ortam):
    c = ortam.istemci("ogr")
    del c.environ_base["HTTP_X_EK1"]
    assert c.post("/api/belgeler").status_code == 403


def test_her_uc_giris_ister(ortam):
    c = ortam.istemci()
    acik = {"/api/giris", "/api/cikis", "/api/takvim", "/api/denetle", "/api/pdf"}
    for kural in ortam.app.url_map.iter_rules():
        if not kural.rule.startswith("/api/") or kural.rule in acik:
            continue
        adres = kural.rule.replace("<belge_id>", "x").replace("<yukleme_id>", "x").replace("<int:no>", "1")
        for yontem in kural.methods - {"HEAD", "OPTIONS"}:
            assert c.open(adres, method=yontem).status_code == 401, (yontem, adres)


def test_ogrenci_baskasinin_belgesine_ulasamaz(ortam, taranmis):
    sahip, diger = ortam.istemci("ogr"), ortam.istemci("ogr2")
    kimlik = hazirla(sahip)
    yukle(sahip, kimlik, taranmis)
    yid = sahip.get(f"/api/belgeler/{kimlik}").get_json()["yukleme"]["id"]
    assert diger.get("/api/belgeler").get_json() == []
    for yontem, adres, ek in (
        ("GET", f"/api/belgeler/{kimlik}", {}),
        ("DELETE", f"/api/belgeler/{kimlik}", {}),
        ("PUT", f"/api/belgeler/{kimlik}/degerler", {"json": {}}),
        ("POST", f"/api/belgeler/{kimlik}/pdf", {}),
        ("PUT", f"/api/belgeler/{kimlik}/yukleme", {"data": taranmis}),
        ("GET", f"/api/yuklemeler/{yid}/pdf", {}),
        ("GET", f"/api/yuklemeler/{yid}/sayfa/1", {}),
    ):
        assert diger.open(adres, method=yontem, **ek).status_code == 404, adres


def test_ogrenci_komisyon_islerini_yapamaz(ortam, taranmis):
    ogr, uye = ortam.istemci("ogr"), ortam.istemci("uye")
    kimlik = hazirla(ogr)
    yukle(ogr, kimlik, taranmis)
    assert ogr.post(f"/api/belgeler/{kimlik}/incele").status_code == 403
    inceleme = uye.post(f"/api/belgeler/{kimlik}/incele").get_json()
    assert karar(ogr, kimlik, inceleme, True).status_code == 403
    assert ogr.post("/api/ornekler/sifirla").status_code == 403
    assert uye.post("/api/belgeler").status_code == 403


def test_komisyon_yuklenmemis_belgeyi_gormez(ortam):
    kimlik = hazirla(ortam.istemci("ogr"))
    uye = ortam.istemci("uye")
    assert uye.get("/api/belgeler").get_json() == []
    assert uye.get(f"/api/belgeler/{kimlik}").status_code == 404


# --- Akış ---


def test_bastan_sona(ortam, taranmis):
    ogr, uye, uye2 = ortam.istemci("ogr"), ortam.istemci("uye"), ortam.istemci("uye2")
    kimlik = hazirla(ogr, FORM | {"firma_telefon": ""})
    assert durum(ogr, kimlik) == "imza_bekliyor"
    assert yukle(ogr, kimlik, taranmis).status_code == 204
    assert durum(ogr, kimlik) == "yuklendi"

    inceleme = uye.post(f"/api/belgeler/{kimlik}/incele").get_json()
    assert durum(ogr, kimlik) == "komisyonda"
    maddeler = {m["madde"]: m for m in inceleme["maddeler"]}
    assert len(maddeler) == 25
    # Kaşe ve imza okunmadı; telefon boş ama kaşede olabilir. Hiçbiri "yanlış" denmez.
    assert {no for no, m in maddeler.items() if m["karar"] == "incelenmedi"} == {0, 7, 19, 20, 22, 25}
    assert not any(m["karar"] == "yanlış" for m in maddeler.values())
    assert uye.get(f"/api/yuklemeler/{inceleme['yukleme']['id']}/sayfa/1").data[:2] == b"\xff\xd8"
    assert uye.get(f"/api/yuklemeler/{inceleme['yukleme']['id']}/sayfa/2").status_code == 404

    # İnceleme sürerken öğrenci belgeyi değiştiremez
    assert yukle(ogr, kimlik, taranmis).status_code == 409
    assert ogr.put(f"/api/belgeler/{kimlik}/degerler", json={}).status_code == 409
    assert ogr.delete(f"/api/belgeler/{kimlik}").status_code == 409

    assert karar(uye, kimlik, inceleme, False).status_code == 400  # açıklama yok
    assert karar(uye, kimlik, inceleme, False, "Kaşe yok.", **{"19": False}).status_code == 204
    assert karar(uye2, kimlik, inceleme, True).status_code == 409  # karar zaten verildi
    b = ogr.get(f"/api/belgeler/{kimlik}").get_json()
    assert b["durum"] == "duzeltme" and b["karar"]["yanlislar"] == ["Kaşe"]

    # Düzeltilmiş belge 20 gün sınırından sonra yüklenir; süre ilk yüklemeden sayılır
    ortam.simdi = datetime(2026, 7, 20, 12, tzinfo=TURKIYE)
    assert yukle(ogr, kimlik, taranmis, "2026-07-19").status_code == 204
    ikinci = uye2.post(f"/api/belgeler/{kimlik}/incele").get_json()
    assert next(m for m in ikinci["maddeler"] if m["madde"] == 21)["karar"] == "doğru"
    assert len(ikinci["gecmis"]) == 1
    assert karar(uye2, kimlik, inceleme, True).status_code == 409  # eski yükleme
    assert karar(uye2, kimlik, ikinci, True).status_code == 204
    assert durum(ogr, kimlik) == "onaylandi"
    yid = ogr.get(f"/api/belgeler/{kimlik}").get_json()["yukleme"]["id"]
    yanit = ogr.get(f"/api/yuklemeler/{yid}/pdf")
    if yanit.status_code == 302:
        from supabase_ortami import indir

        assert indir(yanit.location) == taranmis
    else:
        assert yanit.data == taranmis


def test_onay_kosullari(ortam, taranmis):
    ogr, uye = ortam.istemci("ogr"), ortam.istemci("uye")
    kimlik = hazirla(ogr)
    yukle(ogr, kimlik, taranmis)
    i = uye.post(f"/api/belgeler/{kimlik}/incele").get_json()
    assert karar(uye, kimlik, i, True, isyeri=False).status_code == 400
    assert karar(uye, kimlik, i, True, **{"5": False}).status_code == 400
    assert karar(uye, kimlik, i, True, **{"5": "evet"}).status_code == 400
    eksik = {"yukleme_id": i["yukleme"]["id"], "onaylandi": True, "maddeler": {}, "isyeri_uygun": True, "aciklama": ""}
    assert uye.post(f"/api/belgeler/{kimlik}/karar", json=eksik).status_code == 400
    assert uye.post(f"/api/belgeler/{kimlik}/karar", json=[]).status_code == 400
    assert durum(ogr, kimlik) == "komisyonda"


def test_bilgi_degisince_eski_cikti_gecersiz(ortam, taranmis):
    c = ortam.istemci("ogr")
    kimlik = hazirla(c)
    assert c.put(f"/api/belgeler/{kimlik}/degerler", json=FORM).get_json()["durum"] == "imza_bekliyor"
    assert c.put(f"/api/belgeler/{kimlik}/degerler", json=FORM | {"faks": "1"}).get_json()["durum"] == "taslak"
    assert yukle(c, kimlik, taranmis).status_code == 409


def test_komisyon_yuklenen_kaydi_gorur(ortam, taranmis):
    ogr, uye = ortam.istemci("ogr"), ortam.istemci("uye")
    kimlik = hazirla(ogr)
    yukle(ogr, kimlik, taranmis)
    i = uye.post(f"/api/belgeler/{kimlik}/incele").get_json()
    karar(uye, kimlik, i, False, "Düzeltin.")
    ogr.put(f"/api/belgeler/{kimlik}/degerler", json=FORM | {"firma_adi": "Yeni Ad"})
    b = uye.get(f"/api/belgeler/{kimlik}").get_json()
    assert b["firma"] == FORM["firma_adi"] and b["durum"] == "duzeltme" and "degerler" not in b


def test_basilmamis_belge_isaretlenir(ortam):
    ogr, uye = ortam.istemci("ogr"), ortam.istemci("uye")
    kimlik = hazirla(ogr)
    yukle(ogr, kimlik, ogr.post(f"/api/belgeler/{kimlik}/pdf").data)
    assert uye.get("/api/belgeler").get_json()[0]["yukleme"]["basilmamis"]
    i = uye.post(f"/api/belgeler/{kimlik}/incele").get_json()
    assert {m["madde"] for m in i["maddeler"] if any("basılmadan" in n for n in m["notlar"])} == {19, 20, 22}


@pytest.mark.parametrize("dosya", [b"", b"merhaba", b"%PDF-1.7 bozuk"])
def test_uygunsuz_dosya(ortam, dosya):
    c = ortam.istemci("ogr")
    kimlik = hazirla(c)
    assert yukle(c, kimlik, dosya).status_code == 400
    assert durum(c, kimlik) == "imza_bekliyor"


def test_buyuk_dosya_ve_sayfa_siniri(ortam):
    c = ortam.istemci("ogr")
    kimlik = hazirla(c)
    assert yukle(c, kimlik, b"%PDF-" + b"0" * (10 * 1024 * 1024)).status_code == 413
    y = PdfWriter()
    for _ in range(6):
        y.add_blank_page(100, 100)
    cikti = BytesIO()
    y.write(cikti)
    assert yukle(c, kimlik, cikti.getvalue()).status_code == 400


def test_silme(ortam, taranmis):
    c = ortam.istemci("ogr")
    kimlik = hazirla(c)
    assert c.delete(f"/api/belgeler/{kimlik}").status_code == 204
    assert c.get("/api/belgeler").get_json() == []


def test_ornekler(ortam):
    from ek1surec.ornekler import hesaplari_kur

    sifreler = hesaplari_kur(ortam.depo)
    assert set(sifreler) == {"ogrenci", "komisyon1", "komisyon2"} and hesaplari_kur(ortam.depo) == {}
    c = ortam.istemci("uye")
    for _ in range(2):  # ikinci kez de aynı sonucu verir
        assert c.post("/api/ornekler/sifirla").status_code == 204
        assert sorted(b["durum"] for b in c.get("/api/belgeler").get_json()) == [
            "duzeltme", "onaylandi", "yuklendi", "yuklendi", "yuklendi"]  # fmt: skip
    if isinstance(ortam.depo, YerelDepo):
        assert len(list(ortam.depo._pdfler.iterdir())) == 5
    else:
        assert len(ortam.depo._dosyalar.listele("yuklenen")) == 5


def test_vercelde_yalnizca_deneme_acik(monkeypatch):
    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.delenv("POSTGRES_URL", raising=False)
    c = varsayilan_uygulama().test_client()
    assert c.get("/").location == "/deneme" and c.get("/deneme").status_code == 200
    assert c.post("/api/denetle", json={}, headers=BASLIK).status_code == 200
    assert c.get("/api/belgeler").status_code == 503
