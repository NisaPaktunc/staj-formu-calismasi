from datetime import date, datetime

from . import kurallar as k
from .ayarlar import VARSAYILAN, Ayarlar
from .belge import TURKIYE, Belge
from .sonuc import Asama, Sonuc

KURAL_MADDELERI = {
    1: k.madde_1, 2: k.madde_2, 3: k.madde_3, 4: k.madde_4, 5: k.madde_5, 6: k.madde_6,
    7: k.madde_7, 8: k.madde_8, 11: k.madde_11, 12: k.madde_12, 13: k.madde_13,
    14: k.madde_14, 15: k.madde_15, 16: k.madde_16, 17: k.madde_17, 18: k.madde_18,
    21: k.madde_21, 26: k.madde_26,
}  # fmt: skip
MODEL_MADDELERI = (0, 9, 10, 25)
MODEL_VE_PDF_MADDELERI = (19, 20, 22)

# Girişte onay tarihi ve yükleme tarihi henüz yoktur; 9 ve 10 basit kodla kontrol edilir.
_GIRIS_MADDELERI = {
    **{no: kural for no, kural in KURAL_MADDELERI.items() if no != 21},
    9: k.on_kontrol_9,
    10: k.on_kontrol_10,
}


def denetle(
    belge: Belge,
    asama: Asama = Asama.BELGE,
    ayar: Ayarlar = VARSAYILAN,
    bugun: date | None = None,
) -> list[Sonuc]:
    """Kodla karar verilen maddeleri madde sırasıyla denetler.

    BELGE aşamasında 18 maddenin hepsi "doğru" ya da "yanlış" sonucu verir.
    `bugun` yalnızca yükleme tarihi yokken giriş yılının üst sınırı için kullanılır.
    """
    bugun = bugun or datetime.now(TURKIYE).date()
    maddeler = _GIRIS_MADDELERI if asama is Asama.GIRIS else KURAL_MADDELERI
    return [maddeler[no](belge, asama, ayar, bugun) for no in sorted(maddeler)]
