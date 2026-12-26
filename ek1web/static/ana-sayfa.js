// Öğrencinin ana sayfası: sıradaki iş, süreç, kalan süre, yükleme ve takvim.
import { el, kisaTarih, noktali, uzunTarih } from "./arac.js";
import { kagitKur } from "./kagit.js";
import { acilis, durumEtiketi, gunFarki, hataGoster, istek, kabuk, oku, zamanYaz } from "./ortak.js";
import { ASAMA, asamaCizgisi, belgeEkle, yuklemeFormu, yuklemeUyarisi } from "./surec.js";
import { takvimKur } from "./takvim.js";

const $ = (id) => document.getElementById(id);
// Birden çok belge varsa öğrenciden iş bekleyen öne çıkar.
const ONCELIK = ["duzeltme", "imza_bekliyor", "taslak", "komisyonda", "yuklendi", "onaylandi"];

async function yap(is) {
  $("hata").hidden = true;
  try {
    await is();
    await ciz();
  } catch (hata) {
    hataGoster($("hata"), hata);
    $("hata").scrollIntoView({ block: "center" });
  }
}

const baglanti = (href, yazi, sinif = "ana") => el("a", { class: `dugme ${sinif}`, href }, yazi);
const yeniDugmesi = () => el("button", { type: "button", class: "dugme ana", id: "yeni", onclick: () => yap(belgeEkle) }, "Staj formunu doldur");

// Belgenin durumuna göre sıradaki iş ve düğmesi
function siradaki(b) {
  if (!b) return ["Bilgilerinizi yazın, sistem imzalanacak formu hazırlasın.", yeniDugmesi()];
  const firma = b.firma || "Staj";
  return {
    taslak: () => [`${firma} için formunuz yarım kaldı.`, baglanti(`/form/${b.id}`, "Forma devam et")],
    imza_bekliyor: () => [`${firma} formunu imzalatıp kaşeletin, sonra taranmış halini yükleyin.`, baglanti("#yukle", "Belge yükle")],
    duzeltme: () => [`Komisyon, ${firma} belgenizde düzeltme istedi.`, baglanti("/belgelerim", "Düzeltme notunu gör")],
    yuklendi: () => [yuklemeUyarisi(b) ? `${firma} için yüklediğiniz dosyada sorun görünüyor.` : `${firma} belgeniz yüklendi, komisyonun açması bekleniyor.`, baglanti("/belgelerim", "Belgeyi gör")],
    komisyonda: () => [`Komisyon, ${firma} belgenizi inceliyor.`, baglanti("/belgelerim", "Belgeyi gör")],
    onaylandi: () => [`${firma} belgeniz onaylandı.`, baglanti("/belgelerim", "Onaylı belgeyi al")],
  }[b.durum]();
}

const kart = (sinif, baslik, ek, ...icerik) =>
  el("section", { class: sinif }, el("div", { class: "kart-baslik" }, el("h2", {}, baslik), ek), ...icerik);

function siradakiIs(b) {
  const [metin, eylem] = siradaki(b);
  return el("section", { class: "p-siradaki" }, el("h2", {}, metin), asamaCizgisi(b ? ASAMA[b.durum] : 0), eylem);
}

// Öğrenciyi şu an ilgilendiren tarih: önce son yükleme günü, belge gidince stajın kendisi.
function sayac(b, t, yil) {
  if (!b?.baslama || !b.bitis || !t) return ["Staj döneminin başlamasına", yil.ilk_gun];
  if (["taslak", "imza_bekliyor"].includes(b.durum) && !b.yukleme) return ["İmzalı belgeyi yüklemek için", t.son_yukleme_gunu];
  return gunFarki(b.baslama) >= 0 ? ["Stajınızın başlamasına", b.baslama] : ["Stajınızın bitmesine", b.bitis];
}

function kalanKarti(b, t, yil) {
  const [yazi, iso] = sayac(b, t, yil);
  const gun = gunFarki(iso);
  return el("section", { class: "p-kalan" },
    el("h2", {}, yazi),
    el("p", {}, el("strong", { class: "buyuk" }, gun > 0 ? `${gun} gün` : gun === 0 ? "Bugün" : "Geçti"), ` ${uzunTarih(iso)}`));
}

function yuklemeKarti(b) {
  if (["imza_bekliyor", "duzeltme"].includes(b?.durum)) {
    const baslik = b.durum === "duzeltme" ? "Yalnızca imza, kaşe ya da tarama düzeldiyse yeniden yükleyin" : "İmzalı ve kaşeli belgenin taranmış hali";
    const k = kart("p-yukle", "Belge yükleme", b.durum === "duzeltme" && el("a", { href: `/form/${b.id}` }, "Formu düzelt"), yuklemeFormu(b, baslik, yap));
    k.id = "yukle";
    return k;
  }
  if (b && b.durum !== "taslak") {
    return kart("p-yukle", "Yüklenen belge", null,
      el("p", {}, `${zamanYaz(b.yukleme.zaman)} tarihinde yüklendi. `, b.durum === "onaylandi" ? "Komisyon belgeyi onayladı." : "Komisyonun kararı burada ve Belgelerim sayfasında görünecek."),
      b.durum === "yuklendi" && yuklemeUyarisi(b),
      b.durum === "yuklendi" && yuklemeUyarisi(b) && baglanti("/belgelerim", "Dosyayı değiştir", "sade"));
  }
  return kart("p-yukle", "Nasıl ilerler?", null,
    el("ol", { class: "sonraki" },
      el("li", {}, "Formu doldurun, hatalar yazarken gösterilir."),
      el("li", {}, "PDF'i indirip çıktısını alın, imzalayın."),
      el("li", {}, "Firmaya imzalatıp kaşeletin."),
      el("li", {}, "Belgeyi tarayıp buradan yükleyin.")));
}

function belgelerKarti(belgeler) {
  return kart("p-belgeler", "Belgelerim", el("a", { href: "/belgelerim" }, "Tümünü gör"),
    belgeler.length
      ? el("ul", { class: "kisa-liste" }, ...belgeler.slice(0, 4).map((b) =>
          el("li", {}, el("span", {}, el("strong", {}, b.firma || "Adı yazılmamış firma"), el("span", { class: "soluk" }, b.baslama && b.bitis ? `${noktali(b.baslama)} - ${noktali(b.bitis)}` : "Staj tarihleri seçilmedi")),
            durumEtiketi(b.durum))))
      : el("p", { class: "soluk" }, "Henüz belgeniz yok."));
}

function takvimKarti(b, t, bilgi) {
  const kok = el("div", { class: "takvim" });
  const k = kart("p-takvim", "Staj takvimi", el("a", { href: "/takvim" }, "Tarih planla"), kok);
  const takvim = takvimKur(kok, bilgi);
  if (t && b.bitis) {
    takvim.guncelle({ baslama: b.baslama, bitis: b.bitis, isGunleri: new Set(t.is_gunleri) });
    k.append(el("p", { class: "bilgi" }, `Stajınız: ${kisaTarih(b.baslama)} - ${kisaTarih(b.bitis)}, ${t.is_gunleri.length} iş günü`));
  }
  return k;
}

async function ciz() {
  const [belgeler, bilgi] = await Promise.all([oku("belgeler"), oku("takvim")]);
  // Sorunlu dosya, komisyon açmadan değiştirilebildiği için en öne geçer.
  const sira = (b) => (b.durum === "yuklendi" && yuklemeUyarisi(b) ? -1 : ONCELIK.indexOf(b.durum));
  belgeler.sort((x, y) => sira(x) - sira(y) || y.guncelleme.localeCompare(x.guncelleme));
  const b = belgeler[0];
  const degerler = b ? (await oku(`belgeler/${b.id}`)).degerler : {};
  let t = null;
  if (b?.baslama) {
    const { cumartesi = "" } = degerler;
    t = (await (await istek("POST", "denetle", { baslama_tarihi: b.baslama, bitis_tarihi: b.bitis, cumartesi })).json()).takvim;
  }
  const kagit = el("div", { class: "kagit" });
  kagitKur(kagit)(degerler);
  bant.replaceChildren(siradakiIs(b), el("div", { class: "bant-kagit", "aria-hidden": "true" }, kagit));
  $("pano").replaceChildren(
    el("div", {}, yuklemeKarti(b), belgelerKarti(belgeler)),
    el("div", { class: "yan-sutun" }, kalanKarti(b, t, bilgi.yillar[bilgi.varsayilan_yil]), takvimKarti(b, t, bilgi)));
}

const [kisi] = await acilis("ogrenci");
const bant = el("div", { class: "bant" });
kabuk(`Merhaba ${kisi.ad.split(" ")[0]}`, { kisi, bant });
yap(async () => {});
