// Komisyonun verdiği kararların özeti.
import { el } from "./arac.js";
import { acilis, kabuk } from "./ortak.js";

const yuzde = (pay, payda) => `%${Math.round((100 * pay) / payda)}`;
const topla = (liste, ad) => liste.reduce((t, m) => t + m[ad], 0);

function satir(m, pay, payda) {
  return el("li", {}, el("span", {}, `${m.madde}. ${m.baslik}`), el("span", { class: "soluk" }, `${pay} / ${payda}`), el("strong", {}, yuzde(pay, payda)));
}

function hatalar(maddeler) {
  const yanlis = maddeler.filter((m) => m.yanlis).sort((a, b) => b.yanlis - a.yanlis || a.madde - b.madde);
  return el("section", { class: "kart" },
    el("h2", {}, "En sık yanlış bulunan maddeler"),
    yanlis.length
      ? el("ul", { class: "oranlar" }, ...yanlis.map((m) => satir(m, m.yanlis, m.bakilan)))
      : el("p", { class: "soluk" }, "Komisyon henüz hiçbir maddeye yanlış demedi."));
}

function uyusma(maddeler) {
  const olan = maddeler.filter((m) => m.karsilastirilan);
  const farkli = olan.filter((m) => m.uyusan < m.karsilastirilan).sort((a, b) => a.uyusan / a.karsilastirilan - b.uyusan / b.karsilastirilan);
  const [uyusan, hepsi] = [topla(olan, "uyusan"), topla(olan, "karsilastirilan")];
  return el("section", { class: "kart" },
    el("h2", {}, "Ön karar ile komisyon ne kadar uyuşuyor?"),
    hepsi
      ? el("p", {}, `Ön kararı olan ${hepsi} madde kararının ${uyusan} tanesinde komisyon aynı sonuca vardı: `, el("strong", {}, yuzde(uyusan, hepsi)), ".")
      : el("p", { class: "soluk" }, "Henüz karşılaştırılacak ön karar yok."),
    farkli.length > 0 && el("p", {}, "Komisyonun farklı karar verdiği maddeler ve uyuşma oranları:"),
    farkli.length > 0 && el("ul", { class: "oranlar" }, ...farkli.map((m) => satir(m, m.uyusan, m.karsilastirilan))),
    el("p", { class: "soluk" }, "Üye ön kararı görerek karar verdiği için bu oran, sistemin doğruluğunu tek başına ölçmez. Ön kararı olmayan maddeler sayılmaz."));
}

const [kisi, ozet] = await acilis("komisyon", "istatistik");
kabuk("İstatistik", { kisi });
const toplam = ozet.onay + ozet.duzeltme;
document.getElementById("icerik").append(
  ...(toplam
    ? [
        el("p", {}, `Bugüne kadar ${toplam} karar verildi: ${ozet.onay} onay, ${ozet.duzeltme} düzeltme isteği. Örnek belgeler de sayılır.`),
        hatalar(ozet.maddeler),
        uyusma(ozet.maddeler),
      ]
    : [el("div", { class: "kart bos" }, el("h2", {}, "Henüz karar yok"), el("p", {}, "Komisyon karar verdikçe özet burada görünür."))]),
);
