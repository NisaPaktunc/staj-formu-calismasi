import { el, kisaTarih, uzunTarih } from "./arac.js";
import { gunFarki, hataGoster, istek, kabuk, oku, oturum } from "./ortak.js";
import { takvimKur } from "./takvim.js";

const $ = (id) => document.getElementById(id);
let baslama = "";
let istekNo = 0;

function kalan(iso) {
  const gun = gunFarki(iso);
  return gun > 0 ? `${gun} gün kaldı` : gun === 0 ? "Bugün" : "Geçti";
}

function tarihSatiri(ad, iso) {
  return el("li", { class: iso && gunFarki(iso) < 0 ? "gecti" : "" },
    el("span", {}, el("strong", {}, ad), el("span", { class: "soluk" }, iso ? uzunTarih(iso) : "Henüz açıklanmadı")),
    iso && el("span", { class: "kalan-gun" }, kalan(iso)));
}

function ozetCiz(t, bitis) {
  $("ozet").replaceChildren(
    el("p", {}, el("strong", {}, `${uzunTarih(baslama)} - ${uzunTarih(bitis)}`)),
    t.donem_icinde
      ? el("p", { class: "iyi" }, "20 iş günü, staj döneminin içinde.")
      : el("p", { class: "kotu" }, "Bu başlangıçla 20 iş günü güz yarıyılından önce dolmuyor. Daha erken bir gün seçin."),
    t.tatiller.length ? el("p", {}, `Sayılmayan tatiller: ${t.tatiller.map((x) => `${kisaTarih(x.tarih)} ${x.ad}`).join(", ")}.`) : "",
    el("p", { class: t.son_gun_gecti ? "kotu" : "" }, t.son_gun_gecti ? "İmzalı belgeyi yükleme süresi geçti: " : "İmzalı belge için son gün: ", el("strong", {}, uzunTarih(t.son_yukleme_gunu)), "."),
  );
}

async function hesapla() {
  if (!baslama) return;
  const no = ++istekNo;
  $("hata").hidden = true;
  const sor = async (bitis) =>
    (await (await istek("POST", "denetle", { baslama_tarihi: baslama, bitis_tarihi: bitis, cumartesi: $("cumartesi").checked ? "E" : "H" })).json()).takvim;
  try {
    const bitis = (await sor("")).onerilen_bitis;
    const t = await sor(bitis); // iş günleri ve tatiller, bitiş belli olunca gelir
    if (no !== istekNo) return;
    takvim.guncelle({ baslama, bitis, isGunleri: new Set(t.is_gunleri) });
    ozetCiz(t, bitis);
  } catch (hata) {
    hataGoster($("hata"), hata);
  }
}

kabuk("Staj takvimi", await oturum());
let takvim;
try {
  const bilgi = await oku("takvim");
  takvim = takvimKur($("takvim"), bilgi, (iso) => {
    baslama = iso;
    hesapla();
  });
  $("cumartesi").addEventListener("change", hesapla);
  const yil = bilgi.yillar[bilgi.varsayilan_yil];
  $("tarih-baslik").textContent = `${bilgi.varsayilan_yil} yazının önemli tarihleri`;
  $("tarihler").replaceChildren(
    tarihSatiri("Başvurular başlar", yil.basvuru_ilk_gun),
    tarihSatiri("Başvurular biter", yil.basvuru_son_gun),
    tarihSatiri("Stajın başlayabileceği ilk gün", yil.ilk_gun),
    tarihSatiri("Stajın bitebileceği son gün", yil.son_gun),
  );
} catch (hata) {
  hataGoster($("hata"), hata);
}
