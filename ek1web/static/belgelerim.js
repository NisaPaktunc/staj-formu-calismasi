import { el, noktali } from "./arac.js";
import { DURUMLAR, durumEtiketi, hataGoster, indir, istek, kabuk, oku, sor, yukleneniIndir, zamanYaz } from "./ortak.js";
import { ASAMA, ASAMALAR, belgeEkle, yuklemeFormu, yuklemeUyarisi } from "./surec.js";

const $ = (id) => document.getElementById(id);

// Hata olursa sayfanın üstünde gösterir; bitince listeyi yeniler.
async function yap(is) {
  $("hata").hidden = true;
  try {
    await is();
    await listele();
  } catch (hata) {
    hataGoster($("hata"), hata);
    $("hata").scrollIntoView({ block: "center" });
  }
}

const dugme = (yazi, onclick, sinif = "sade") => el("button", { type: "button", class: `dugme ${sinif}`, onclick }, yazi);
const formaGit = (b, yazi, sinif = "sade") => el("a", { class: `dugme ${sinif}`, href: `/form/${b.id}` }, yazi);

const formuIndir = (b) =>
  yap(async () => indir(await (await istek("POST", `belgeler/${b.id}/pdf`)).blob(), "ek1-staj-formu.pdf"));

function eylemler(b) {
  const sil = dugme("Sil", async () => {
    if (await sor("Belge silinsin mi?", "Yazdığınız bilgiler silinir, geri alınamaz.", "Sil")) yap(() => istek("DELETE", `belgeler/${b.id}`));
  });
  switch (b.durum) {
    case "taslak":
      return [el("div", { class: "eylemler" }, formaGit(b, "Forma devam et", "ana"), !b.yukleme && sil)];
    case "imza_bekliyor":
      return [
        yuklemeFormu(b, "İmzalı ve kaşeli belgeyi yükleyin", yap),
        el("div", { class: "eylemler" }, dugme("PDF'i yeniden indir", () => formuIndir(b)), formaGit(b, "Bilgileri değiştir"), !b.yukleme && sil),
      ];
    case "duzeltme":
      return [
        yuklemeFormu(b, "Yalnızca imza, kaşe ya da tarama düzeldiyse yeniden yükleyin", yap),
        el("div", { class: "eylemler" }, formaGit(b, "Formdaki bilgileri düzelt"), dugme("PDF'i yeniden indir", () => formuIndir(b))),
      ];
    case "yuklendi":
      return [
        el("p", {}, `${zamanYaz(b.yukleme.zaman)} tarihinde yüklendi, komisyonun açması bekleniyor.`),
        yuklemeUyarisi(b),
        el("details", { open: !!yuklemeUyarisi(b) }, el("summary", {}, "Yanlış dosya mı yüklediniz?"), yuklemeFormu(b, "Dosyayı değiştirin", yap)),
      ];
    case "komisyonda":
      return [el("p", {}, "Komisyon belgenizi inceliyor. Sonuç burada görünecek.")];
    case "onaylandi":
      return [
        el("p", {}, `${zamanYaz(b.karar.zaman)} tarihinde onaylandı.`, b.karar.aciklama ? ` ${b.karar.aciklama}` : ""),
        el("div", { class: "eylemler" }, dugme("Onaylı belgeyi indir", () => yukleneniIndir(b.yukleme.id), "ana")),
      ];
  }
}

function kart(b) {
  const adim = ASAMA[b.durum];
  // Düzeltme notu, öğrenci belgeyi yeniden yükleyene kadar görünür kalır.
  const notVar = b.karar && !b.karar.onaylandi && ["duzeltme", "taslak", "imza_bekliyor"].includes(b.durum);
  // Üye açıklamayı elle değiştirmiş olabilir; yazmadığı maddeler de görünsün.
  const digerYanlislar = notVar ? b.karar.yanlislar.filter((ad) => !b.karar.aciklama.includes(ad)) : [];
  return el(
    "article",
    { class: "kart", "data-belge": b.id },
    el("div", { class: "kart-ust" },
      el("div", {},
        el("h3", {}, b.firma || "Adı yazılmamış firma"),
        el("p", { class: "soluk" }, b.baslama && b.bitis ? `${noktali(b.baslama)} - ${noktali(b.bitis)}` : "Staj tarihleri seçilmedi")),
      durumEtiketi(b.durum)),
    el("ol", { class: "yol", "aria-label": `Aşama: ${DURUMLAR[b.durum]}` },
      ...ASAMALAR.map((ad, i) => el("li", { class: i < adim ? "bitti" : i === adim ? "simdi" : "" }, ad))),
    notVar && el("div", { class: "sonuc kotu-kutu" },
      el("h4", {}, "Komisyonun düzeltme notu"),
      el("p", { class: "cok-satir" }, b.karar.aciklama),
      digerYanlislar.length > 0 && el("p", {}, `Yanlış bulunan diğer maddeler: ${digerYanlislar.join(", ")}.`),
      !b.karar.isyeri_uygun && el("p", {}, "İşyeri staj için uygun bulunmadı."),
      el("p", { class: "soluk" }, `${b.karar.uye}, ${zamanYaz(b.karar.zaman)}`)),
    ...eylemler(b),
  );
}

async function listele() {
  const belgeler = await oku("belgeler");
  $("liste").replaceChildren(
    ...(belgeler.length
      ? belgeler.map(kart)
      : [el("div", { class: "kart bos" }, el("h3", {}, "Henüz belgeniz yok"), el("p", {}, "Yeni belge ile staj bilgilerinizi yazın. Sistem imzalanacak PDF'i hazırlar."))]),
  );
}

$("yeni").addEventListener("click", () => yap(belgeEkle));

const kisi = await oku("ben");
if (kisi.rol !== "ogrenci") location.replace("/");
kabuk("Belgelerim", { kisi });
yap(async () => {});
