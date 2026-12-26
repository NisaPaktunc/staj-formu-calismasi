"""Depo arayüzünün yerel karşılığı: SQLite dosyası ve PDF klasörü."""

import json
import sqlite3
from collections.abc import Collection, Iterator
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from werkzeug.security import check_password_hash, generate_password_hash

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

SEMA = """
create table if not exists kullanici (
  id text primary key, ad text not null unique, gorunen_ad text not null,
  rol text not null, sifre_ozeti text
);
create table if not exists belge (
  id text primary key, sahip_id text not null references kullanici(id),
  durum text not null, degerler text not null, guncelleme text not null
);
create table if not exists yukleme (
  sira integer primary key, id text not null unique,
  belge_id text not null references belge(id) on delete cascade,
  zaman text not null, onay_tarihi text not null, degerler text not null, on_denetim text not null,
  izler text not null default '{}', okuma text
);
create table if not exists karar (
  sira integer primary key, id text not null unique,
  belge_id text not null references belge(id) on delete cascade,
  yukleme_id text not null references yukleme(id), uye_id text not null references kullanici(id),
  onaylandi integer not null, maddeler text not null, isyeri_uygun integer not null,
  aciklama text not null, zaman text not null
);
"""

# Var olmayan ad ile yanlış şifre aynı sürede yanıtlansın diye karşılaştırılan özet
_BOS_OZET = generate_password_hash("")


def sifre_dogru(ozet: str | None, sifre: str) -> bool:
    return check_password_hash(ozet or _BOS_OZET, sifre) and ozet is not None


def _json(deger) -> str:
    return json.dumps(deger, ensure_ascii=False)


class YerelDepo:
    dosya_sunucusu = None

    def __init__(self, klasor: Path | str):
        self._klasor = Path(klasor)
        self._pdfler = self._klasor / "pdf"
        self._pdfler.mkdir(parents=True, exist_ok=True)
        with self._baglan() as vt:
            vt.executescript(SEMA)
            # Bu sütunlar sonradan eklendi; eski kayıtların yanına açılır.
            var = {s["name"] for s in vt.execute("pragma table_info(yukleme)")}
            for ad, tur in (("izler", "text not null default '{}'"), ("okuma", "text")):
                if ad not in var:
                    vt.execute(f"alter table yukleme add column {ad} {tur}")

    @contextmanager
    def _baglan(self) -> Iterator[sqlite3.Connection]:
        """Blok bitince kaydeder, hata olursa geri alır."""
        vt = sqlite3.connect(self._klasor / "ek1.sqlite3")
        vt.row_factory = sqlite3.Row
        try:
            vt.execute("pragma foreign_keys = on")
            with vt:
                yield vt
        finally:
            vt.close()

    # --- Kullanıcılar ---

    def kullanici_ekle(self, ad: str, gorunen_ad: str, rol: Rol, sifre: str | None) -> Kullanici:
        k = Kullanici(str(uuid4()), ad, gorunen_ad, rol)
        ozet = generate_password_hash(sifre) if sifre else None
        with self._baglan() as vt:
            vt.execute("insert into kullanici values (?,?,?,?,?)", (k.id, ad, gorunen_ad, rol.value, ozet))
        return k

    def sifre_yaz(self, kullanici_id: str, sifre: str) -> None:
        satir = self._kullanici_satiri("id", kullanici_id)
        if satir and sifre_dogru(satir["sifre_ozeti"], sifre):
            return  # aynı şifre; açık oturumlar kapanmasın
        with self._baglan() as vt:
            vt.execute(
                "update kullanici set sifre_ozeti = ? where id = ?", (generate_password_hash(sifre), kullanici_id)
            )

    def _kullanici_satiri(self, sutun: str, deger: str) -> sqlite3.Row | None:
        with self._baglan() as vt:
            return vt.execute(f"select * from kullanici where {sutun} = ?", (deger,)).fetchone()

    @staticmethod
    def _kullanici(satir: sqlite3.Row | None) -> Kullanici | None:
        return satir and Kullanici(satir["id"], satir["ad"], satir["gorunen_ad"], Rol(satir["rol"]), sifre_izi(satir["sifre_ozeti"]))

    def kullanici_adla(self, ad: str) -> Kullanici | None:
        return self._kullanici(self._kullanici_satiri("ad", ad))

    def kullanici(self, kullanici_id: str) -> Kullanici | None:
        return self._kullanici(self._kullanici_satiri("id", kullanici_id))

    def giris_dogrula(self, ad: str, sifre: str, kaynak: str = "") -> Kullanici | None:
        satir = self._kullanici_satiri("ad", ad)
        return self._kullanici(satir) if sifre_dogru(satir["sifre_ozeti"] if satir else None, sifre) else None

    # --- Okuma ---

    def belgeler(self, kullanici: Kullanici) -> list[BelgeKaydi]:
        return self._belgeleri_oku(kullanici)

    def belge(self, belge_id: str, kullanici: Kullanici) -> BelgeKaydi | None:
        return next(iter(self._belgeleri_oku(kullanici, belge_id)), None)

    def _belgeleri_oku(self, kullanici: Kullanici, belge_id: str | None = None) -> list[BelgeKaydi]:
        if kullanici.rol is Rol.KOMISYON:
            kosul, degiskenler = "exists (select 1 from yukleme y where y.belge_id = b.id)", []
        else:
            kosul, degiskenler = "b.sahip_id = ?", [kullanici.id]
        if belge_id is not None:
            kosul += " and b.id = ?"
            degiskenler.append(belge_id)
        with self._baglan() as vt:
            satirlar = vt.execute(
                f"select b.* from belge b where {kosul} order by b.guncelleme desc", degiskenler
            ).fetchall()
            return [self._belge(vt, s) for s in satirlar]

    @staticmethod
    def _belge(vt: sqlite3.Connection, s: sqlite3.Row) -> BelgeKaydi:
        yuklemeler = vt.execute("select * from yukleme where belge_id = ? order by sira", (s["id"],))
        kararlar = vt.execute(
            "select k.*, u.gorunen_ad from karar k join kullanici u on u.id = k.uye_id"
            " where k.belge_id = ? order by k.sira",
            (s["id"],),
        )
        return BelgeKaydi(
            id=s["id"],
            sahip_id=s["sahip_id"],
            durum=Durum(s["durum"]),
            degerler=json.loads(s["degerler"]),
            guncelleme=datetime.fromisoformat(s["guncelleme"]),
            yuklemeler=tuple(
                Yukleme(
                    id=y["id"],
                    belge_id=y["belge_id"],
                    zaman=datetime.fromisoformat(y["zaman"]),
                    onay_tarihi=y["onay_tarihi"],
                    degerler=json.loads(y["degerler"]),
                    on_denetim=json.loads(y["on_denetim"]),
                    izler=json.loads(y["izler"]),
                    okuma=json.loads(y["okuma"]) if y["okuma"] else None,
                )
                for y in yuklemeler
            ),
            kararlar=tuple(
                KomisyonKarari(
                    id=k["id"],
                    belge_id=k["belge_id"],
                    yukleme_id=k["yukleme_id"],
                    uye_id=k["uye_id"],
                    uye_adi=k["gorunen_ad"],
                    onaylandi=bool(k["onaylandi"]),
                    maddeler={int(no): d for no, d in json.loads(k["maddeler"]).items()},
                    isyeri_uygun=bool(k["isyeri_uygun"]),
                    aciklama=k["aciklama"],
                    zaman=datetime.fromisoformat(k["zaman"]),
                )
                for k in kararlar
            ),
        )

    def yuklenen_pdf(self, yukleme_id: str, kullanici: Kullanici) -> bytes | None:
        with self._baglan() as vt:
            satir = vt.execute("select id, belge_id from yukleme where id = ?", (yukleme_id,)).fetchone()
        if satir is None or self.belge(satir["belge_id"], kullanici) is None:
            return None
        return self._pdf_yolu(satir["id"]).read_bytes()

    # Yerelde dosyalar uygulamanın kendisinden geçer.
    def yukleme_adresi(self, belge_id: str) -> None:
        return None

    def gecici_pdf(self, belge_id: str, dosya_id: str) -> None:
        return None

    def indirme_adresi(self, yukleme_id: str, kullanici: Kullanici, ad: str) -> None:
        return None

    def _pdf_yolu(self, yukleme_id: str) -> Path:
        return self._pdfler / f"{yukleme_id}.pdf"

    # --- Yazma ---

    def belge_olustur(self, sahip_id: str, degerler: dict[str, str], zaman: datetime) -> str:
        belge_id = str(uuid4())
        with self._baglan() as vt:
            vt.execute(
                "insert into belge values (?,?,?,?,?)",
                (belge_id, sahip_id, Durum.TASLAK.value, _json(degerler), zaman.isoformat()),
            )
        return belge_id

    @staticmethod
    def _gecir(vt, belge_id: str, beklenen: Collection[Durum], durum: Durum, zaman: datetime) -> bool:
        yerler = ",".join("?" * len(beklenen))
        return (
            vt.execute(
                f"update belge set durum = ?, guncelleme = ? where id = ? and durum in ({yerler})",
                (durum.value, zaman.isoformat(), belge_id, *(d.value for d in beklenen)),
            ).rowcount
            == 1
        )

    def degerleri_yaz(self, belge_id, beklenen, durum, degerler, zaman) -> bool:
        with self._baglan() as vt:
            if not self._gecir(vt, belge_id, beklenen, durum, zaman):
                return False
            vt.execute("update belge set degerler = ? where id = ?", (_json(degerler), belge_id))
        return True

    def durum_yaz(self, belge_id, beklenen, durum, zaman) -> bool:
        with self._baglan() as vt:
            return self._gecir(vt, belge_id, beklenen, durum, zaman)

    def yukleme_ekle(self, belge_id, beklenen, durum, yukleme: YuklemeBilgisi) -> bool:
        yukleme_id = str(uuid4())
        yol = self._pdf_yolu(yukleme_id)
        yol.write_bytes(yukleme.pdf)
        tamam = False
        try:
            with self._baglan() as vt:
                if self._gecir(vt, belge_id, beklenen, durum, yukleme.zaman):
                    vt.execute(
                        "insert into yukleme (id, belge_id, zaman, onay_tarihi, degerler, on_denetim, izler)"
                        " values (?,?,?,?,?,?,?)",
                        (yukleme_id, belge_id, yukleme.zaman.isoformat(), yukleme.onay_tarihi,
                         _json(yukleme.degerler), _json(yukleme.on_denetim), _json(yukleme.izler)),
                    )  # fmt: skip
                    tamam = True
        finally:
            if not tamam:
                yol.unlink()
        return tamam

    def okuma_yaz(self, belge_id, yukleme_id, beklenen, okuma, on_denetim) -> bool:
        yerler = ",".join("?" * len(beklenen))
        with self._baglan() as vt:
            sonuc = vt.execute(
                "update yukleme set okuma = ?, on_denetim = ? where id = ? and okuma is null"
                " and sira = (select max(sira) from yukleme where belge_id = ?)"
                f" and exists (select 1 from belge b where b.id = yukleme.belge_id and b.durum in ({yerler}))",
                (_json(okuma), _json(on_denetim), yukleme_id, belge_id, *(d.value for d in beklenen)),
            )
            return sonuc.rowcount == 1

    def karar_ekle(self, belge_id, beklenen, durum, karar: KararBilgisi) -> bool:
        with self._baglan() as vt:
            if not self._gecir(vt, belge_id, beklenen, durum, karar.zaman):
                return False
            vt.execute(
                "insert into karar (id, belge_id, yukleme_id, uye_id, onaylandi, maddeler,"
                " isyeri_uygun, aciklama, zaman) values (?,?,?,?,?,?,?,?,?)",
                (str(uuid4()), belge_id, karar.yukleme_id, karar.uye_id, karar.onaylandi,
                 _json(karar.maddeler), karar.isyeri_uygun, karar.aciklama, karar.zaman.isoformat()),
            )  # fmt: skip
        return True

    def belge_sil(self, belge_id, beklenen) -> bool:
        yerler = ",".join("?" * len(beklenen))
        with self._baglan() as vt:
            return (
                vt.execute(
                    f"delete from belge where id = ? and durum in ({yerler})"
                    " and not exists (select 1 from yukleme y where y.belge_id = belge.id)",
                    (belge_id, *(d.value for d in beklenen)),
                ).rowcount
                == 1
            )

    def belgeleri_sil(self) -> None:
        with self._baglan() as vt:
            kimlikler = [s["id"] for s in vt.execute("select id from yukleme")]
            for tablo in ("karar", "yukleme", "belge"):
                vt.execute(f"delete from {tablo}")
        for kimlik in kimlikler:
            self._pdf_yolu(kimlik).unlink(missing_ok=True)
