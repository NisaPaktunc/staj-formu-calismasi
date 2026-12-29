import { el, noktali } from "./arac.js";
import { acilis, durumEtiketi, gunFarki, hataGoster, istek, kabuk, oku, sor } from "./ortak.js";

const $ = (id) => document.getElementById(id);
const SUZGECLER = [
  ["bekleyen", "Karar bekleyen", (b) => ["yuklendi", "komisyonda"].includes(b.durum)],
  ["duzeltme", "Düzeltme istenen", (b) => b.durum === "duzeltme"],
  ["onaylandi", "Onaylanan", (b) => b.durum === "onaylandi"],
  ["hepsi", "Hepsi", () => true],
];
const SIRALAR = {
  baslama: (a, b) => (a.baslama || "9").localeCompare(b.baslama || "9"),
  yukleme: (a, b) => b.yukleme.zaman.localeCompare(a.yukleme.zaman),
  sorun: (a, b) => b.yukleme.yanlis - a.yukleme.yanlis,
};
let belgeler = [];
let secili = "bekleyen";

function kalan(b) {
  if (!b.baslama) return "";
  const gun = gunFarki(b.baslama);
  return gun > 0 ? `${gun} gün kaldı` : gun === 0 ? "bugün başlıyor" : "başladı";
}

function sorun(b) {
  if (["onaylandi", "duzeltme"].includes(b.durum)) {
    const sayi = b.karar.yanlislar.length;
    return el("span", {}, sayi ? `Komisyon ${sayi} maddeyi yanlış buldu` : `${b.karar.uye} karar verdi`);
  }
  const { yanlis, incelenmedi, basilmamis } = b.yukleme;
  if (basilmamis) return el("span", {}, el("strong", { class: "kotu" }, "Basılmadan yüklenmiş olabilir"), yanlis ? `, ${yanlis} sorun` : "");
  return el("span", {}, yanlis ? el("strong", { class: "kotu" }, `${yanlis} sorun`) : el("strong", { class: "iyi" }, "Kayıtta sorun yok"), `, ${incelenmedi} maddeye siz bakacaksınız`);
}

function ciz() {
  $("suzgec").replaceChildren(
    ...SUZGECLER.map(([ad, yazi, uygun]) =>
      el("button", { type: "button", "aria-pressed": ad === secili ? "true" : "false", onclick: () => { secili = ad; ciz(); } },
        yazi, " ", el("span", { class: "sayi" }, String(belgeler.filter(uygun).length)))),
  );
  const gorunen = belgeler.filter(SUZGECLER.find(([ad]) => ad === secili)[2]).sort(SIRALAR[$("sira").value]);
  $("liste").replaceChildren(
    gorunen.length
      ? el("table", { class: "belge-listesi" },
          el("thead", {}, el("tr", {}, ...["Öğrenci", "Staj yeri", "Staj tarihleri", "Denetim", "Durum"].map((b) => el("th", { scope: "col" }, b)))),
          el("tbody", {}, ...gorunen.map((b) =>
            el("tr", {},
              el("td", {}, el("a", { href: `/inceleme/${b.id}` }, b.ogrenci || "Adı yazılmamış"), el("span", { class: "soluk" }, b.ogrenci_no)),
              el("td", {}, b.firma),
              el("td", {}, `${noktali(b.baslama)} - ${noktali(b.bitis)}`, kalan(b) && el("span", { class: "soluk" }, kalan(b))),
              el("td", {}, sorun(b)),
              el("td", {}, durumEtiketi(b.durum), b.yukleme.sira > 1 && el("span", { class: "soluk" }, `${b.yukleme.sira}. yükleme`))))))
      : el("p", { class: "bos" }, "Bu durumda belge yok."),
  );
}

function ozetCiz() {
  const bekleyen = belgeler.filter(SUZGECLER[0][2]).sort(SIRALAR.baslama);
  const ilk = bekleyen[0];
  $("ozet").replaceChildren(
    ...(ilk
      ? [`${bekleyen.length} belge kararınızı bekliyor. Stajı en önce başlayan: `, el("a", { href: `/inceleme/${ilk.id}` }, ilk.ogrenci || "Adı yazılmamış"), `, ${ilk.firma}${kalan(ilk) && ` (${kalan(ilk)})`}.`]
      : ["Bekleyen belge yok. Yeni bir belge yüklenince burada görünecek."]),
  );
}

async function yukle() {
  try {
    belgeler = await oku("belgeler");
    ciz();
    ozetCiz();
  } catch (hata) {
    hataGoster($("hata"), hata);
  }
}

async function sifirla(olay) {
  const dugme = olay.currentTarget;
  if (!(await sor("Örnek veriler sıfırlansın mı?", "Bütün belgeler, yüklemeler ve kararlar silinir. Yerlerine hazır örnekler gelir.", "Sıfırla"))) return;
  dugme.disabled = true;
  try {
    await istek("POST", "ornekler/sifirla");
    await yukle();
  } catch (hata) {
    hataGoster($("hata"), hata);
  }
  dugme.disabled = false;
}

$("sira").addEventListener("change", ciz);
const [kisi] = await acilis("komisyon");
kabuk("Gelen belgeler", { kisi, dugmeler: [el("button", { type: "button", class: "dugme sade", id: "sifirla", onclick: sifirla }, "Örnek verileri sıfırla")] });
yukle();
