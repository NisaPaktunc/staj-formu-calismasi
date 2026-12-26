"""Depo arayüzünün Supabase karşılığı: Postgres kayıtları ve özel dosya alanı.

Okumalar veritabanında satır güvenliği kurallarıyla yapılır (`supabase.sql`). Yazmalardan
önce yetkiyi ve durumu `Surec` denetler.
"""

from collections.abc import Collection, Iterator
from contextlib import contextmanager
from datetime import datetime
from importlib.resources import files
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from uuid import UUID, uuid4

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool
from werkzeug.security import generate_password_hash

from .depo import CokDeneme
from .modeller import (
    BelgeKaydi,
    Durum,
    KararBilgisi,
    KomisyonKarari,
    Kullanici,
    Rol,
    Yukleme,
    YuklemeBilgisi,
    sifre_izi,
)
from .supabase_dosya import DosyaAlani
from .yerel_depo import sifre_dogru

EN_COK_DENEME = 10  # aynı yerden aynı hesaba
EN_COK_HESAP_DENEMESI = 100  # her yerden aynı hesaba; düşük olursa başkası hesabı kilitleyebilir
DENEME_SURESI = "15 minutes"
GECICI = "gecici"
YUKLENEN = "yuklenen"


def baglanti_adresi(adres: str) -> str:
    """Vercel'in verdiği adresteki, Postgres istemcisinin tanımadığı ekleri atar."""
    p = urlsplit(adres)
    ekler = [(ad, d) for ad, d in parse_qsl(p.query) if ad not in ("supa", "pgbouncer")]
    return urlunsplit(p._replace(query=urlencode(ekler)))


def _kimlik(deger: str) -> str | None:
    """Adresten gelen kimlik UUID değilse öyle bir kayıt da yoktur."""
    try:
        return str(UUID(deger))
    except ValueError:
        return None


def _durumlar(beklenen: Collection[Durum]) -> list[str]:
    return [d.value for d in beklenen]


class SupabaseDepo:
    def __init__(self, veritabani: str, dosyalar: DosyaAlani):
        self._dosyalar = dosyalar
        self.dosya_sunucusu = dosyalar.sunucu
        self._havuz = ConnectionPool(
            baglanti_adresi(veritabani),
            # Supabase'in bağlantı havuzu her işlemde başka bağlantı verebilir; hazır sorgu kullanılamaz.
            kwargs={"prepare_threshold": None, "row_factory": dict_row, "connect_timeout": 10},
            min_size=0,
            max_size=4,
            max_idle=60,
            timeout=15,
            check=ConnectionPool.check_connection,
            open=True,
        )

    def kapat(self) -> None:
        self._havuz.close()

    def kur(self) -> None:
        """Tabloları, görme kurallarını ve dosya alanını kurar. Var olan kayıtlar kalır."""
        sql = files(__package__).joinpath("supabase.sql").read_text("utf-8")
        with self._havuz.connection() as vt:
            vt.execute("select pg_advisory_xact_lock(296)")  # iki yayın aynı anda kurmasın
            vt.execute(sql)
        self._dosyalar.kur()

    @contextmanager
    def _okur(self, kullanici: Kullanici) -> Iterator[psycopg.Connection]:
        """Bu bloktaki sorgular yalnızca kullanıcının görebildiği satırları bulur."""
        with self._havuz.connection() as vt:
            vt.execute("select set_config('ek1.kullanici', %s, true)", (kullanici.id,))
            vt.execute("set local role ek1_okur")
            yield vt

    # --- Kullanıcılar ---

    def kullanici_ekle(self, ad: str, gorunen_ad: str, rol: Rol, sifre: str | None) -> Kullanici:
        k = Kullanici(str(uuid4()), ad, gorunen_ad, rol)
        ozet = generate_password_hash(sifre) if sifre else None
        with self._havuz.connection() as vt:
            vt.execute(
                "insert into ek1.kullanici values (%s,%s,%s,%s,%s)", (k.id, ad, gorunen_ad, rol.value, ozet)
            )
        return k

    def sifre_yaz(self, kullanici_id: str, sifre: str) -> None:
        satir = self._kullanici_satiri("id", kullanici_id)
        if satir and sifre_dogru(satir["sifre_ozeti"], sifre):
            return  # aynı şifre; her yayında açık oturumlar kapanmasın
        with self._havuz.connection() as vt:
            vt.execute(
                "update ek1.kullanici set sifre_ozeti = %s where id = %s",
                (generate_password_hash(sifre), kullanici_id),
            )

    def _kullanici_satiri(self, sutun: str, deger: str) -> dict | None:
        with self._havuz.connection() as vt:
            return vt.execute(f"select * from ek1.kullanici where {sutun} = %s", (deger,)).fetchone()

    @staticmethod
    def _kullanici(satir: dict | None) -> Kullanici | None:
        return satir and Kullanici(
            str(satir["id"]), satir["ad"], satir["gorunen_ad"], Rol(satir["rol"]), sifre_izi(satir["sifre_ozeti"])
        )

    def kullanici_adla(self, ad: str) -> Kullanici | None:
        return self._kullanici(self._kullanici_satiri("ad", ad))

    def kullanici(self, kullanici_id: str) -> Kullanici | None:
        kimlik = _kimlik(kullanici_id)
        return self._kullanici(self._kullanici_satiri("id", kimlik)) if kimlik else None

    def giris_dogrula(self, ad: str, sifre: str, kaynak: str = "") -> Kullanici | None:
        ad = ad[:100].replace("\0", "")
        # Deneme, şifreye bakılmadan önce sayılır; aynı anda gelen istekler sınırı aşamaz.
        with self._havuz.connection() as vt:
            vt.execute(f"delete from ek1.giris_denemesi where zaman < now() - interval '{DENEME_SURESI}'")
            vt.execute("select pg_advisory_xact_lock(297, hashtext(%s))", (ad,))
            sayi = vt.execute(
                "select count(*) as hesap, count(*) filter (where kaynak = %s) as yer"
                " from ek1.giris_denemesi where ad = %s",
                (kaynak, ad),
            ).fetchone()
            if sayi["yer"] >= EN_COK_DENEME or sayi["hesap"] >= EN_COK_HESAP_DENEMESI:
                raise CokDeneme
            vt.execute("insert into ek1.giris_denemesi (ad, kaynak) values (%s, %s)", (ad, kaynak))
        satir = self._kullanici_satiri("ad", ad)
        if not sifre_dogru(satir["sifre_ozeti"] if satir else None, sifre):
            return None
        with self._havuz.connection() as vt:
            vt.execute("delete from ek1.giris_denemesi where ad = %s and kaynak = %s", (ad, kaynak))
        return self._kullanici(satir)

    # --- Okuma ---

    def belgeler(self, kullanici: Kullanici) -> list[BelgeKaydi]:
        return self._belgeleri_oku(kullanici)

    def belge(self, belge_id: str, kullanici: Kullanici) -> BelgeKaydi | None:
        kimlik = _kimlik(belge_id)
        return next(iter(self._belgeleri_oku(kullanici, kimlik)), None) if kimlik else None

    def _belgeleri_oku(self, kullanici: Kullanici, belge_id: str | None = None) -> list[BelgeKaydi]:
        with self._okur(kullanici) as vt:
            belgeler = vt.execute(
                "select * from ek1.belge where %(id)s::uuid is null or id = %(id)s::uuid"
                " order by guncelleme desc",
                {"id": belge_id},
            ).fetchall()
            kimlikler = [b["id"] for b in belgeler]
            yuklemeler, kararlar = {k: [] for k in kimlikler}, {k: [] for k in kimlikler}
            for y in vt.execute("select * from ek1.yukleme where belge_id = any(%s) order by sira", (kimlikler,)):
                yuklemeler[y["belge_id"]].append(
                    Yukleme(
                        id=str(y["id"]),
                        belge_id=str(y["belge_id"]),
                        zaman=y["zaman"],
                        onay_tarihi=y["onay_tarihi"],
                        degerler=y["degerler"],
                        on_denetim=y["on_denetim"],
                        izler=y["izler"],
                        okuma=y["okuma"],
                    )
                )
            for k in vt.execute(
                "select k.*, u.gorunen_ad from ek1.karar k join ek1.kullanici u on u.id = k.uye_id"
                " where k.belge_id = any(%s) order by k.sira",
                (kimlikler,),
            ):
                kararlar[k["belge_id"]].append(
                    KomisyonKarari(
                        id=str(k["id"]),
                        belge_id=str(k["belge_id"]),
                        yukleme_id=str(k["yukleme_id"]),
                        uye_id=str(k["uye_id"]),
                        uye_adi=k["gorunen_ad"],
                        onaylandi=k["onaylandi"],
                        maddeler={int(no): d for no, d in k["maddeler"].items()},
                        isyeri_uygun=k["isyeri_uygun"],
                        aciklama=k["aciklama"],
                        zaman=k["zaman"],
                    )
                )
        return [
            BelgeKaydi(
                id=str(b["id"]),
                sahip_id=str(b["sahip_id"]),
                durum=Durum(b["durum"]),
                degerler=b["degerler"],
                guncelleme=b["guncelleme"],
                yuklemeler=tuple(yuklemeler[b["id"]]),
                kararlar=tuple(kararlar[b["id"]]),
            )
            for b in belgeler
        ]

    def _yuklenen_yolu(self, yukleme_id: str, kullanici: Kullanici) -> str | None:
        """Kullanıcı yüklemeyi görebiliyorsa dosyanın yeri."""
        if (kimlik := _kimlik(yukleme_id)) is None:
            return None
        with self._okur(kullanici) as vt:
            satir = vt.execute("select id from ek1.yukleme where id = %s", (kimlik,)).fetchone()
        return satir and f"{YUKLENEN}/{satir['id']}.pdf"

    def yuklenen_pdf(self, yukleme_id: str, kullanici: Kullanici) -> bytes | None:
        yol = self._yuklenen_yolu(yukleme_id, kullanici)
        return self._dosyalar.oku(yol) if yol else None

    def indirme_adresi(self, yukleme_id: str, kullanici: Kullanici, ad: str) -> str | None:
        yol = self._yuklenen_yolu(yukleme_id, kullanici)
        return self._dosyalar.indirme_adresi(yol, ad) if yol else None

    # --- Tarayıcıdan doğrudan yükleme ---

    def yukleme_adresi(self, belge_id: str) -> tuple[str, str]:
        dosya_id = str(uuid4())
        return dosya_id, self._dosyalar.yukleme_adresi(self._gecici_yol(belge_id, dosya_id))

    def gecici_pdf(self, belge_id: str, dosya_id: str) -> bytes | None:
        if (dosya_id := _kimlik(dosya_id)) is None:
            return None
        yol = self._gecici_yol(belge_id, dosya_id)
        if (pdf := self._dosyalar.oku(yol)) is not None:
            self._dosyalar.sil([yol])
        return pdf

    @staticmethod
    def _gecici_yol(belge_id: str, dosya_id: str) -> str:
        return f"{GECICI}/{belge_id}_{dosya_id}.pdf"

    # --- Yazma ---

    def belge_olustur(self, sahip_id: str, degerler: dict[str, str], zaman: datetime) -> str:
        belge_id = str(uuid4())
        with self._havuz.connection() as vt:
            vt.execute(
                "insert into ek1.belge values (%s,%s,%s,%s,%s)",
                (belge_id, sahip_id, Durum.TASLAK.value, Jsonb(degerler), zaman),
            )
        return belge_id

    @staticmethod
    def _gecir(vt, belge_id: str, beklenen: Collection[Durum], durum: Durum, zaman: datetime) -> bool:
        sonuc = vt.execute(
            "update ek1.belge set durum = %s, guncelleme = %s where id = %s and durum = any(%s)",
            (durum.value, zaman, belge_id, _durumlar(beklenen)),
        )
        return sonuc.rowcount == 1

    def degerleri_yaz(self, belge_id, beklenen, durum, degerler, zaman) -> bool:
        with self._havuz.connection() as vt:
            if not self._gecir(vt, belge_id, beklenen, durum, zaman):
                return False
            vt.execute("update ek1.belge set degerler = %s where id = %s", (Jsonb(degerler), belge_id))
        return True

    def durum_yaz(self, belge_id, beklenen, durum, zaman) -> bool:
        with self._havuz.connection() as vt:
            return self._gecir(vt, belge_id, beklenen, durum, zaman)

    def yukleme_ekle(self, belge_id, beklenen, durum, yukleme: YuklemeBilgisi) -> bool:
        yukleme_id = str(uuid4())
        yol = f"{YUKLENEN}/{yukleme_id}.pdf"
        self._dosyalar.yaz(yol, yukleme.pdf)
        tamam = False
        try:
            with self._havuz.connection() as vt:
                if self._gecir(vt, belge_id, beklenen, durum, yukleme.zaman):
                    vt.execute(
                        "insert into ek1.yukleme (id, belge_id, zaman, onay_tarihi, degerler, on_denetim, izler)"
                        " values (%s,%s,%s,%s,%s,%s,%s)",
                        (yukleme_id, belge_id, yukleme.zaman, yukleme.onay_tarihi,
                         Jsonb(yukleme.degerler), Jsonb(yukleme.on_denetim), Jsonb(yukleme.izler)),
                    )  # fmt: skip
                    tamam = True
        finally:
            if not tamam:
                self._dosyalar.sil([yol])
        return tamam

    def okuma_yaz(self, belge_id, yukleme_id, beklenen, okuma, on_denetim) -> bool:
        with self._havuz.connection() as vt:
            # Belge kilitlenir; bu arada karar verilmesi ya da yeni dosya yüklenmesi bekler.
            belge = vt.execute(
                "select id from ek1.belge where id = %s and durum = any(%s) for update",
                (belge_id, _durumlar(beklenen)),
            ).fetchone()
            sonuc = belge and vt.execute(
                "update ek1.yukleme set okuma = %s, on_denetim = %s where id = %s and okuma is null"
                " and sira = (select max(sira) from ek1.yukleme where belge_id = %s)",
                (Jsonb(okuma), Jsonb(on_denetim), yukleme_id, belge_id),
            )
            return bool(sonuc) and sonuc.rowcount == 1

    def karar_ekle(self, belge_id, beklenen, durum, karar: KararBilgisi) -> bool:
        with self._havuz.connection() as vt:
            if not self._gecir(vt, belge_id, beklenen, durum, karar.zaman):
                return False
            vt.execute(
                "insert into ek1.karar (id, belge_id, yukleme_id, uye_id, onaylandi, maddeler,"
                " isyeri_uygun, aciklama, zaman) values (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                (str(uuid4()), belge_id, karar.yukleme_id, karar.uye_id, karar.onaylandi,
                 Jsonb(karar.maddeler), karar.isyeri_uygun, karar.aciklama, karar.zaman),
            )  # fmt: skip
        return True

    def belge_sil(self, belge_id, beklenen) -> bool:
        with self._havuz.connection() as vt:
            sonuc = vt.execute(
                "delete from ek1.belge b where id = %s and durum = any(%s)"
                " and not exists (select from ek1.yukleme y where y.belge_id = b.id)",
                (belge_id, _durumlar(beklenen)),
            )
            return sonuc.rowcount == 1

    def belgeleri_sil(self) -> None:
        with self._havuz.connection() as vt:
            yollar = [f"{YUKLENEN}/{s['id']}.pdf" for s in vt.execute("select id from ek1.yukleme")]
            vt.execute("delete from ek1.belge")
        self._dosyalar.sil(yollar + self._dosyalar.listele(GECICI))
