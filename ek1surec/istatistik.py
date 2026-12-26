"""Verilmiş kararların özeti: sık yapılan hatalar ve ön kararın komisyonla uyuşması."""

from collections.abc import Iterable

from .modeller import BelgeKaydi
from .on_denetim import INCELENMEDI, MADDELER


def karar_ozeti(belgeler: Iterable[BelgeKaydi]) -> dict:
    """Her karar, verildiği yüklemenin ön kararıyla karşılaştırılır.

    Üyenin boş bıraktığı madde sayılmaz. Ön kararı olmayan madde karşılaştırmaya girmez.
    """
    maddeler = {no: {"madde": no, "baslik": ad, "bakilan": 0, "yanlis": 0, "karsilastirilan": 0, "uyusan": 0} for no, ad in MADDELER.items()}
    onay = duzeltme = 0
    for b in belgeler:
        yuklemeler = {y.id: y for y in b.yuklemeler}
        for k in b.kararlar:
            onay, duzeltme = onay + k.onaylandi, duzeltme + (not k.onaylandi)
            for m in yuklemeler[k.yukleme_id].on_denetim:
                if (son := k.maddeler.get(m["madde"])) is None:
                    continue
                s = maddeler[m["madde"]]
                s["bakilan"] += 1
                s["yanlis"] += not son
                if m["karar"] != INCELENMEDI:
                    s["karsilastirilan"] += 1
                    s["uyusan"] += son == (m["karar"] == "doğru")
    return {"onay": onay, "duzeltme": duzeltme, "maddeler": list(maddeler.values())}
