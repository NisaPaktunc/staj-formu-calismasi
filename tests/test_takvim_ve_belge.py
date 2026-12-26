import json
from datetime import date, datetime, timezone

import pytest
from ortak import BUGUN, TEMEL

from ek1denetim import Belge, denetle
from ek1denetim.takvim import (
    is_gunu_sayisi,
    onerilen_bitis,
    son_yukleme_gunu,
    staj_donemi,
    tatil_adi,
)


@pytest.mark.parametrize(
    "ilk, son",
    [((2025, 6, 28), (2025, 9, 14)), ((2026, 7, 11), (2026, 9, 20)), ((2027, 6, 26), None)],
)  # fmt: skip
def test_staj_donemleri(ilk, son):
    donem = staj_donemi(ilk[0])
    assert donem.ilk_gun == date(*ilk)
    assert donem.son_gun == (date(*son) if son else None)


def test_is_gunu():
    assert is_gunu_sayisi(date(2026, 8, 3), date(2026, 8, 28)) == 20
    assert is_gunu_sayisi(date(2026, 7, 20), date(2026, 8, 21)) == 25
    assert is_gunu_sayisi(date(2024, 6, 15), date(2024, 6, 21)) == 2  # Kurban Bayramı 15-19.06
    assert tatil_adi(date(2026, 7, 15)) and not tatil_adi(date(2026, 7, 16))


def test_ogrenci_ekrani_yardimcilari():
    assert onerilen_bitis(date(2026, 8, 3)) == date(2026, 8, 28)
    assert onerilen_bitis(date(2026, 7, 15)) == date(2026, 8, 12)
    assert onerilen_bitis(date(2026, 8, 3), cumartesi_calisiliyor=True) == date(2026, 8, 25)
    assert son_yukleme_gunu(date(2026, 8, 3)) == date(2026, 7, 14)


def test_yukleme_gunu_turkiye_saatine_gore():
    b = Belge(yukleme_tarihi=datetime(2026, 7, 14, 21, 30, tzinfo=timezone.utc))
    assert b.yukleme_tarihi == date(2026, 7, 15)
    with pytest.raises(ValueError):
        Belge(yukleme_tarihi=datetime(2026, 7, 14))


def test_json_ile_gidis_donus():
    veri = {**TEMEL, "yukleme_tarihi": "2026-07-02T09:00:00+00:00", "firma_kasesi": {"telefon": "444 1 234"}}
    b = Belge.sozlukten(json.loads(json.dumps(veri)))
    assert b.yukleme_tarihi == date(2026, 7, 2) and b.firma_kasesi.telefon == "444 1 234"
    json.dumps([s.sozluge() for s in denetle(b, bugun=BUGUN)], ensure_ascii=False)
    with pytest.raises(ValueError):
        Belge.sozlukten({"tc": "1"})


def test_is_gunu_olmayan_uclar_uyarilir():
    from ortak import sonuc

    s = sonuc(26, baslama_tarihi="01.08.2026")  # cumartesi; iş günü sayısı yine 20
    assert s.karar.value == "doğru" and any("Başlama tarihi" in n for n in s.notlar)
    assert not any("iş günü değil" in n for n in sonuc(26).notlar)
