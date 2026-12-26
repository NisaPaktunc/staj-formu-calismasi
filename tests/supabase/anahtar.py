"""Yerel Storage kopyasının kabul ettiği yönetici anahtarını yazar."""

import hashlib
import hmac
import json
from base64 import urlsafe_b64encode

ORTAK = b"yerel-deneme-anahtari-en-az-otuz-iki-karakter"  # compose.yml ile aynı


def _b64(veri: bytes) -> bytes:
    return urlsafe_b64encode(veri).rstrip(b"=")


govde = {"role": "service_role", "iat": 1700000000, "exp": 2100000000}
metin = _b64(b'{"alg":"HS256","typ":"JWT"}') + b"." + _b64(json.dumps(govde).encode())
print((metin + b"." + _b64(hmac.new(ORTAK, metin, hashlib.sha256).digest())).decode())
