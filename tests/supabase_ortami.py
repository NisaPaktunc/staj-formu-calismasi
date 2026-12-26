"""Supabase'in yerel kopyasıyla test. Kurulumu tests/supabase/README.md anlatır.

Buradaki işlevler hedefteki bütün kayıtları siler; yalnızca yerel kopyayla çalışır.
"""

import os
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from ek1surec.supabase_depo import SupabaseDepo
from ek1surec.supabase_dosya import DosyaAlani

YEREL = ("127.0.0.1", "localhost")


def bos_depo() -> SupabaseDepo:
    adres, dosya = os.environ["EK1_TEST_POSTGRES"], os.environ["EK1_TEST_STORAGE"]
    assert urlsplit(adres).hostname in YEREL and urlsplit(dosya).hostname in YEREL
    # Yerel kopyada Supabase'in ağ geçidi yoktur, Storage kökten yanıt verir
    depo = SupabaseDepo(adres, DosyaAlani(dosya, os.environ["EK1_TEST_ANAHTAR"], api_yolu=""))
    depo.kur()
    depo.belgeleri_sil()
    with depo._havuz.connection() as vt:
        vt.execute("delete from ek1.kullanici")
        vt.execute("delete from ek1.giris_denemesi")
    return depo


def indir(adres: str) -> bytes:
    with urlopen(adres) as yanit:
        assert "attachment" in yanit.headers["Content-Disposition"]
        return yanit.read()


def gonder(adres: str, veri: bytes, tur: str = "application/pdf") -> int:
    with urlopen(Request(adres, veri, {"Content-Type": tur}, method="PUT")) as yanit:
        return yanit.status
