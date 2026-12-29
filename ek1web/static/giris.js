import { ORNEK } from "./alanlar.js";
import { kagitKur } from "./kagit.js";
import { hataGoster, istek, kabuk } from "./ortak.js";

const $ = (id) => document.getElementById(id);
kabuk("Yaz stajı kabul formu");
kagitKur($("kagit"))({ ...ORNEK, baslama_tarihi: "2027-07-12", bitis_tarihi: "2027-08-09" });
$("ad").focus();

$("giris").addEventListener("submit", async (olay) => {
  olay.preventDefault();
  $("hata").hidden = true;
  try {
    const kisi = await (await istek("POST", "giris", { ad: $("ad").value, sifre: $("sifre").value })).json();
    location.assign(kisi.rol === "komisyon" ? "/komisyon" : "/ana-sayfa");
  } catch (hata) {
    hataGoster($("hata"), hata);
    $("sifre").select();
  }
});
