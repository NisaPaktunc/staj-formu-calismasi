import { hataGoster, istek, kabuk } from "./ortak.js";

const $ = (id) => document.getElementById(id);
kabuk("Staj Portalı");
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
