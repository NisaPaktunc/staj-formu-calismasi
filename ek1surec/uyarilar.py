"""Belgenin diğer belgelerle birlikte bakılınca ortaya çıkan sorunları.

Komisyon belgeyi her açtığında yeniden hesaplanır, çünkü sonradan yüklenen bir belge de
eskisini ilgilendirebilir. Hiçbiri karar vermez, yalnızca uyarır.
"""

from collections.abc import Callable
from datetime import date

from ek1denetim.belge import TURKIYE
from ek1denetim.bicimler import tarih_yaz

from .modeller import BelgeKaydi, Yukleme
from .on_denetim import MADDE_KUTUSU, iso_tarih

TEKRAR_NOTU = "Bu kutudaki resmin birebir aynısı başka bir belgede de var."


def _izler(b: BelgeKaydi, ad: str) -> set[str]:
    return {iz for y in b.yuklemeler for iz in y.izler.get(ad, ())}


def tekrar_notlari(y: Yukleme, digerleri: list[BelgeKaydi]) -> dict[int, list[str]]:
    """Aynı imza ya da kaşe görüntüsü başka belgede de varsa ilgili maddelerin notları (19, 20, 22)."""
    return {
        no: [TEKRAR_NOTU]
        for no, kutu in MADDE_KUTUSU.items()
        if any(set(y.izler.get(kutu, ())) & _izler(d, kutu) for d in digerleri)
    }


def _tarihler(y: Yukleme) -> tuple[date, date] | None:
    ilk, son = iso_tarih(y.degerler.get("baslama_tarihi")), iso_tarih(y.degerler.get("bitis_tarihi"))
    return (ilk, son) if ilk and son and ilk <= son else None


def belge_uyarilari(
    b: BelgeKaydi, digerleri: list[BelgeKaydi], basvuru_donemi: Callable[[int], tuple[date, date]]
) -> list[dict]:
    """Uyarının ilgili olduğu diğer belge varsa kimliği `belge` altındadır."""
    y = b.son_yukleme
    uyarilar = []
    for d in digerleri:
        if set(y.izler.get("sayfa", ())) & _izler(d, "sayfa"):
            uyarilar.append({"metin": "Aynı dosya başka bir belge için de yüklenmiş.", "belge": d.id})
    if tarihler := _tarihler(y):
        for d in digerleri:
            if d.sahip_id != b.sahip_id or (t := _tarihler(d.son_yukleme)) is None:
                continue
            if t[0] <= tarihler[1] and tarihler[0] <= t[1]:
                firma = d.son_yukleme.degerler.get("firma_adi") or "adı yazılmamış firma"
                metin = f"Öğrencinin aynı günlere denk gelen başka bir stajı var: {firma}, {tarih_yaz(t[0])} - {tarih_yaz(t[1])}."
                uyarilar.append({"metin": metin, "belge": d.id})
        son_gun = basvuru_donemi(tarihler[0].year)[1]
        ilk_yukleme = b.yuklemeler[0].zaman.astimezone(TURKIYE).date()
        if ilk_yukleme > son_gun:
            metin = f"Belge, başvuruların son gününden ({tarih_yaz(son_gun)}) sonra, {tarih_yaz(ilk_yukleme)} günü yüklenmiş."
            uyarilar.append({"metin": metin, "belge": None})
    return uyarilar
