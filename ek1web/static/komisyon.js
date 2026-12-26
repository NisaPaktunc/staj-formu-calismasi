import { el, noktali } from "./arac.js";
import { durumEtiketi, gunFarki, hataGoster, istek, kabuk, karsilama, oku, sor } from "./ortak.js";
import { simge } from "./simgeler.js";

const $ = (id) => document.getElementById(id);
const SUZGECLER = [
  ["bekleyen", "Karar bekleyen", "kum", (b) => ["yuklendi", "komisyonda"].includes(b.durum)],
  ["duzeltme", "Düzeltme istenen", "geri", (b) => b.durum === "duzeltme"],
  ["onaylandi", "Onaylanan", "tamam", (b) => b.durum === "onaylandi"],
  ["hepsi", "Hepsi", "liste", () => true],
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
    ...SUZGECLER.map(([ad, yazi, resim, uygun]) =>
      el("button", { type: "button", "aria-pressed": ad === secili ? "true" : "false", onclick: () => { secili = ad; ciz(); } }, 
        el("span", { class: `yuvarlak yuvarlak-${ad}` }, simge(resim)), el("span", {}, yazi), el("strong", {}, String(belgeler.filter(uygun).length)))),
  );
  const gorunen = belgeler.filter(SUZGECLER.find(([ad]) => ad === secili)[3]).sort(SIRALAR[$("sira").value]);
  $("liste").replaceChildren(
    gorunen.length
      ? el("ul", { class: "belge-listesi" }, ...gorunen.map((b) =>
          el("li", {},
            el("a", { href: `/inceleme/${b.id}` },
              el("span", { class: "kim" }, el("strong", {}, b.ogrenci || "Adı yazılmamış"), el("span", { class: "soluk" }, b.ogrenci_no)),
              el("span", {}, el("span", {}, b.firma), el("span", { class: "soluk" }, `${noktali(b.baslama)} - ${noktali(b.bitis)}`, kalan(b) && `, ${kalan(b)}`)),
              sorun(b),
              el("span", { class: "sagda" }, durumEtiketi(b.durum), b.yukleme.sira > 1 && el("span", { class: "soluk" }, `${b.yukleme.sira}. yükleme`))))))
      : el("p", { class: "kart bos" }, "Bu durumda belge yok."),
  );
}

function karsilamaCiz() {
  const bekleyen = belgeler.filter(SUZGECLER[0][3]).sort(SIRALAR.baslama);
  const ilk = bekleyen[0];
  $("karsilama").replaceChildren(
    karsilama(
      ilk ? `${bekleyen.length} belge kararınızı bekliyor` : "Bekleyen belge yok",
      ilk ? `Stajı en önce başlayan: ${ilk.ogrenci || "Adı yazılmamış"}, ${ilk.firma}${kalan(ilk) && ` (${kalan(ilk)})`}.` : "Yeni bir belge yüklenince burada görünecek.",
      ilk && el("a", { class: "dugme ana", href: `/inceleme/${ilk.id}` }, "İncele"),
    ),
  );
}

async function yukle() {
  try {
    belgeler = await oku("belgeler");
    ciz();
    karsilamaCiz();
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
const kisi = await oku("ben");
if (kisi.rol !== "komisyon") location.replace("/");
kabuk("Komisyon paneli", { kisi, dugmeler: [el("button", { type: "button", class: "dugme sade", id: "sifirla", onclick: sifirla }, "Örnek verileri sıfırla")] });
yukle();
