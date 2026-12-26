"""Supabase Storage'daki özel dosya alanı."""

import json
from http.client import HTTPException
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlsplit
from urllib.request import Request, urlopen

from .pdf_dosyasi import EN_BUYUK_DOSYA

ALAN = "ek1-belgeler"
ADRES_SURESI = 60  # indirme adresinin geçerli olduğu saniye


class DosyaHatasi(Exception):
    """Dosya alanına ulaşılamadı ya da istek reddedildi. Mesaj adres ve anahtar taşımaz."""

    def __init__(self, islem: str, kod: int | None = None):
        super().__init__(f"Dosya alanı hatası: {islem}, kod {kod}")
        self.kod = kod


class DosyaAlani:
    def __init__(self, adres: str, gizli_anahtar: str, api_yolu: str = "/storage/v1"):
        self._kok = adres.rstrip("/") + api_yolu
        parcalar = urlsplit(adres)
        self.sunucu = f"{parcalar.scheme}://{parcalar.netloc}"
        self._basliklar = {"apikey": gizli_anahtar}
        # Yeni anahtarlar (sb_secret_...) yalnızca apikey başlığında gider. Eski tür anahtar
        # bir JWT'dir ve Authorization başlığını da ister.
        if gizli_anahtar.startswith("eyJ"):
            self._basliklar["Authorization"] = f"Bearer {gizli_anahtar}"

    def _istek(self, islem: str, yontem: str, yol: str, govde: bytes | dict | list | None = None) -> bytes:
        basliklar = dict(self._basliklar)
        if isinstance(govde, bytes):
            basliklar["Content-Type"] = "application/pdf"
        elif govde is not None:
            basliklar["Content-Type"] = "application/json"
            govde = json.dumps(govde).encode()
        try:
            with urlopen(Request(self._kok + yol, govde, basliklar, method=yontem), timeout=30) as yanit:
                return yanit.read()
        except HTTPError as hata:
            with hata:
                kod = hata.code
                try:  # Storage, "bulunamadı" için de 400 döndürüp asıl kodu gövdeye yazar
                    kod = int(json.load(hata)["statusCode"])
                except (ValueError, KeyError, TypeError):
                    pass
            raise DosyaHatasi(islem, kod) from None
        except (URLError, HTTPException, OSError):
            raise DosyaHatasi(islem) from None

    def kur(self) -> None:
        """Özel alanı açar; varsa ayarlarını yeniler."""
        ayar = {
            "public": False,
            "file_size_limit": EN_BUYUK_DOSYA,
            "allowed_mime_types": ["application/pdf"],
        }
        alanlar = json.loads(self._istek("alanları okuma", "GET", "/bucket"))
        if any(a["id"] == ALAN for a in alanlar):
            self._istek("alan ayarı", "PUT", f"/bucket/{ALAN}", ayar)
        else:
            self._istek("alan açma", "POST", "/bucket", {"id": ALAN, "name": ALAN, **ayar})

    def yaz(self, yol: str, pdf: bytes) -> None:
        self._istek("yazma", "POST", f"/object/{ALAN}/{yol}", pdf)

    def oku(self, yol: str) -> bytes | None:
        try:
            return self._istek("okuma", "GET", f"/object/authenticated/{ALAN}/{yol}")
        except DosyaHatasi as hata:
            if hata.kod == 404:
                return None
            raise

    def sil(self, yollar: list[str]) -> None:
        for i in range(0, len(yollar), 100):
            self._istek("silme", "DELETE", f"/object/{ALAN}", {"prefixes": yollar[i : i + 100]})

    def listele(self, klasor: str) -> list[str]:
        yanit = self._istek("listeleme", "POST", f"/object/list/{ALAN}", {"prefix": klasor, "limit": 1000})
        return [f"{klasor}/{d['name']}" for d in json.loads(yanit)]

    def yukleme_adresi(self, yol: str) -> str:
        """Tarayıcının dosyayı anahtarsız gönderebileceği, süreli ve tek dosyalık adres."""
        return self._kok + json.loads(self._istek("yükleme adresi", "POST", f"/object/upload/sign/{ALAN}/{yol}", {}))["url"]

    def indirme_adresi(self, yol: str, ad: str) -> str:
        yanit = self._istek("indirme adresi", "POST", f"/object/sign/{ALAN}/{yol}", {"expiresIn": ADRES_SURESI})
        return f"{self._kok}{json.loads(yanit)['signedURL']}&download={quote(ad)}"
