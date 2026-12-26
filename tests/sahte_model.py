"""Gemini'nin yerine geçen taklit. Belgeyi gerçekten okumaz, verilen değerleri okumuş gibi yanıtlar."""

import json
from copy import deepcopy
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

from ek1surec.okuma import ALANLAR, KASE_ALANLARI
from ek1surec.on_denetim import formdaki_degerler

BOS_KASE = dict.fromkeys(KASE_ALANLARI, "")
VAR = {"var": True, "islak": True, "yapistirilmis": False, "gerekce": ""}
YOK = {"var": False, "islak": False, "yapistirilmis": False, "gerekce": ""}


def okuma(form: dict, onay: str = "10.06.2026", **degisen) -> dict:
    """Kayıtla aynı, kaşeli ve imzalı bir belgenin okunmuş hali. `alanlar` verilirse eklenir."""
    kayit = formdaki_degerler(form)
    veri = {
        "belge_turu": {"sag_ust": "EK-1", "baslik": "STAJ KABUL FORMU (Yaz stajı)"},
        "baslik_kutusu": {
            "dokuman_no": "ORN.FR.0001", "ilk_yayin_tarihi": "01.02.2025", "revizyon_tarihi": "",
            "revizyon_no": "00", "sayfa_no": "1/1",
        },
        "alanlar": {ad: kayit.get(ad, "") for ad in ALANLAR} | degisen.pop("alanlar", {}),
        "onay_tarihi": onay, "firma_kasesi": BOS_KASE, "yetkili_kasesi": BOS_KASE,
        "kase": VAR, "yetkili_imza": VAR, "ogrenci_imza": VAR,
        "calisan_sayisi": {"uygun": True, "gerekce": "Sayı yazılmış."},
        "muhendis_sayisi": {"uygun": True, "gerekce": "Sayı ve alan yazılmış."},
    }  # fmt: skip
    return deepcopy(veri | degisen)


class SahteGemini:
    """Yerelde çalışan, Gemini'nin Interactions biçiminde yanıt veren sunucu."""

    def __init__(self, port: int = 0):
        self.kod, self.yazi, self.istekler = 200, "{}", []
        dis = self

        class Isleyici(BaseHTTPRequestHandler):
            def do_POST(self):
                govde = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                dis.istekler.append((dict(self.headers), govde))
                adimlar = [
                    {"type": "user_input", "content": [{"type": "text", "text": "girdi"}]},
                    {"type": "model_output", "content": [{"type": "text", "text": dis.yazi}]},
                ]
                yanit = json.dumps({"status": "completed", "steps": adimlar}).encode()
                self.send_response(dis.kod)
                self.end_headers()
                self.wfile.write(yanit)

            def log_message(self, *a):
                pass

        self._sunucu = ThreadingHTTPServer(("127.0.0.1", port), Isleyici)
        self.adres = f"http://127.0.0.1:{self._sunucu.server_port}/"
        Thread(target=self._sunucu.serve_forever, daemon=True).start()

    def kapat(self):
        self._sunucu.shutdown()
        self._sunucu.server_close()
