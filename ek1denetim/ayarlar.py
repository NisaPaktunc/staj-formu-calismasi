"""Kurallarda yoruma açık kalan noktalar için yapılan seçimler ve sabitler.

Komisyon farklı karar verirse yalnızca buradaki değer değişir.
"""

from dataclasses import dataclass

UNVANLAR = frozenset(
    """
    prof profesör doç doçent dr doktor yrd öğr öğretim üyesi üye gör görevlisi
    arş araştırma uzm uzman av avukat müh mühendis yük mim
    bil bilg elk elkt elektr elektron mak end inş
    """.split()
)


@dataclass(frozen=True)
class Ayarlar:
    # dahili numara için firma numarası geçerli mi olmalı, yazılı olması yeter mi?
    dahili_icin_firma_numarasi_gecerli_olmali: bool = False
    dahili_en_az_hane: int = 3
    dahili_en_cok_hane: int = 5
    # "e", "hayır" gibi küçük harfli değerler
    eh_kucuk_harf_kabul: bool = True

    iki_haneli_yil_kabul: bool = False
    sifirsiz_gun_ay_kabul: bool = True
    # telefondan atılan işaretler (boşluk her zaman atılır)
    telefonda_atilan_isaretler: str = "-‐‑–().\u2212"
    # yetkili adının önünde kabul edilen unvanlar
    unvanlar: frozenset[str] = UNVANLAR

    tireli_ad_kabul: bool = False
    # 20 günlük süre ilk yüklemeden mi sayılır, son yüklemeden mi?
    teslimde_ilk_yukleme_gecerli: bool = True
    # boş alanın yerine geçen kaşedeki değer de biçime uymalı mı?
    kasedeki_deger_bicime_uymali: bool = False
    # formda tek kaşe yeri İmza/Kaşe kutusudur; oradaki kaşe firmanın bilgisi için de geçerli mi?
    firma_bilgisi_imza_kutusundaki_kasede_olabilir: bool = True

    # Sabitler
    ilk_giris_yili: int = 2014
    staj_is_gunu: int = 20  # tam 20
    teslim_gun_sayisi: int = 20  # takvim günü

    # Başvuru alınan günler (ay, gün), örnektir. Kuralların dışındadır, yalnızca uyarı verir.
    basvuru_ilk_gun: tuple[int, int] = (6, 1)
    basvuru_son_gun: tuple[int, int] = (7, 20)


VARSAYILAN = Ayarlar()
