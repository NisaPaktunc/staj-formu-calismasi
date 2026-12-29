import { el, noktali } from "./arac.js";
import { acilis, belgeOkut, durumEtiketi, hataGoster, istek, kabuk, raporuIndir, sor, yukleneniIndir, zamanYaz } from "./ortak.js";

const $ = (id) => document.getElementById(id);
const belgeId = location.pathname.split("/").pop();

let belge;
let anahtar; // yarım kalan kararların bu sekmedeki kaydı
let kararlar = {}; // madde -> true (doğru) | false (yanlış)
let isyeri = null; // true: uygun, false: uygun değil, null: henüz bakılmadı
let okuma = null; // null: okunuyor; sonra { okundu, neden }
let aciklama = null; // null: öneri metni kullanılıyor

const acik = () => belge.durum === "komisyonda";
const sorunlu = (m) => m.karar !== "doğru" || !m.emin || m.notlar.length > 0;
const kaydet = () => sessionStorage.setItem(anahtar, JSON.stringify({ kararlar, isyeri, aciklama }));

// --- Belge görünümü ---

function gorunumKur() {
  const kok = $("gorunum");
  kok.hidden = false;
  kok.replaceChildren(
    el("div", { class: "gorunum-ust" },
      el("h2", {}, "Yüklenen belge"),
      el("button", { type: "button", class: "baglanti-dugme", onclick: () => yukleneniIndir(belge.yukleme.id) }, "PDF'i indir")),
    el("div", { class: "sayfalar", id: "sayfalar", tabindex: "0", role: "region", "aria-label": "Belge sayfaları" },
      ...Array.from({ length: belge.sayfa_sayisi }, (_, i) =>
        el("div", { class: "sayfa" }, el("img", { src: `/api/yuklemeler/${belge.yukleme.id}/sayfa/${i + 1}`, alt: `Yüklenen belge, ${i + 1}. sayfa` })))),
    el("p", { class: "ipucu" }, "Maddeye dokununca belgedeki yeri işaretlenir. Taramada kayma varsa işaret yaklaşık olabilir."),
  );
}

function yeriGoster(m) {
  for (const s of document.querySelectorAll("[data-madde]")) s.classList.toggle("secili", Number(s.dataset.madde) === m.madde);
  const sayfa = document.querySelector(".sayfa");
  sayfa.querySelectorAll(".isaret").forEach((i) => i.remove());
  const isaretler = m.yerler.map(([x, y, en, boy]) => {
    const i = el("span", { class: "isaret" });
    Object.assign(i.style, { left: `${x}%`, top: `${y}%`, width: `${en}%`, height: `${boy}%` });
    return i;
  });
  sayfa.append(...isaretler);
  const kap = $("sayfalar");
  const ilk = isaretler[0];
  kap.scrollTo({
    left: ilk.offsetLeft + ilk.offsetWidth / 2 - kap.clientWidth / 2,
    top: ilk.offsetTop + ilk.offsetHeight / 2 - kap.clientHeight / 2,
    behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth",
  });
}

// --- Maddeler ---

function kararVer(m, deger) {
  kararlar[m.madde] = deger;
  kaydet();
  yeriGoster(m);
  kararlariCiz();
}

function maddeKur(m) {
  const onKarar = { doğru: ["iyi", "Ön karar: doğru"], yanlış: ["kotu", "Ön karar: yanlış"], incelenmedi: ["bakilacak", "Ön karar yok"] }[m.karar];
  const sec = (deger, yazi) =>
    el("button", { type: "button", "data-deger": String(deger), "aria-pressed": "false", disabled: !acik(), onclick: () => kararVer(m, deger) }, yazi);
  return el(
    "li",
    { class: "madde", "data-madde": m.madde },
    el("button", { type: "button", class: "madde-yazi", onclick: () => yeriGoster(m), "aria-label": `${m.madde}. ${m.baslik}, belgede göster` },
      el("span", { class: "madde-baslik" }, el("strong", {}, `${m.madde}. ${m.baslik}`), el("span", { class: onKarar[0] }, onKarar[1])),
      el("span", {}, m.gerekce),
      m.kayit && el("span", { class: "kayit" }, "Sistemdeki kayıt: ", el("b", {}, m.kayit)),
      m.okunan && el("span", { class: "kayit" }, "Belgede okunan: ", el("b", {}, m.okunan)),
      ...m.notlar.map((n) => el("span", { class: "not" }, n))),
    el("div", { class: "secim", role: "group", "aria-label": `${m.baslik} kararı` }, sec(true, "Doğru"), sec(false, "Yanlış")),
  );
}

function oneriMetni() {
  const satirlar = belge.maddeler
    .filter((m) => kararlar[m.madde] === false)
    .map((m) => `${m.baslik}: ${m.karar === "yanlış" ? m.gerekce : "Uygun bulunmadı."}`);
  if (isyeri === false) satirlar.push("İşyeri: Staj için uygun bulunmadı.");
  return satirlar.join("\n");
}

// Sistemin emin olmadığı ön karar toplu onaylanmaz; üye o maddeye kendisi bakar.
const topluOnaylanir = (m) => !(m.madde in kararlar) && m.karar !== "incelenmedi" && m.emin;

// Yalnızca değişen kısımları günceller; böylece odak ve kaydırma yerinde kalır.
function kararlariCiz() {
  for (const m of belge.maddeler) {
    for (const d of document.querySelectorAll(`[data-madde="${m.madde}"] .secim button`)) {
      d.setAttribute("aria-pressed", d.dataset.deger === String(kararlar[m.madde]) ? "true" : "false");
    }
  }
  if (!acik()) return;
  const kalan = belge.maddeler.filter((m) => !(m.madde in kararlar));
  const yanlis = belge.maddeler.filter((m) => kararlar[m.madde] === false).length;
  const katilinabilir = kalan.filter(topluOnaylanir).length;
  $("katil").hidden = !katilinabilir || okuma === null; // okuma bitince ön kararlar değişir
  $("katil").textContent = `Kalan ${katilinabilir} ön karara katıl`;
  $("ilerleme").textContent =
    (kalan.length ? `${kalan.length} maddeye daha karar verin.` : yanlis ? `${yanlis} madde yanlış.` : "Bütün maddeler doğru.") +
    (isyeri === null ? " İşyerinin uygunluğunu seçin." : isyeri ? "" : " İşyeri uygun değil.");
  for (const d of document.querySelectorAll("#isyeri button")) d.setAttribute("aria-pressed", d.dataset.deger === String(isyeri) ? "true" : "false");
  if (aciklama === null) $("aciklama").value = oneriMetni();
  $("onayla").disabled = kalan.length > 0 || yanlis > 0 || !isyeri;
  $("duzeltme").disabled = isyeri === null || !$("aciklama").value.trim();
}

function kararAlani() {
  return el(
    "div",
    { class: "karar-alani" },
    el("h3", {}, "Son karar"),
    el("p", { id: "ilerleme", role: "status" }),
    el("button", { type: "button", class: "dugme sade", id: "katil", onclick: () => {
      for (const m of belge.maddeler.filter(topluOnaylanir)) kararlar[m.madde] = m.karar === "doğru";
      kaydet();
      kararlariCiz();
    } }),
    el("div", { class: "isyeri" },
      el("p", { id: "isyeri-yazi" }, el("strong", {}, "İşyeri staja uygun mu?"), " Yazılım ya da donanım faaliyeti ve sorumlu mühendis bulunmalı."),
      el("div", { class: "secim", id: "isyeri", role: "group", "aria-labelledby": "isyeri-yazi" },
        ...[[true, "Uygun"], [false, "Uygun değil"]].map(([deger, yazi]) =>
          el("button", { type: "button", "data-deger": String(deger), "aria-pressed": "false", onclick: () => { isyeri = deger; kaydet(); kararlariCiz(); } }, yazi)))),
    el("div", { class: "alan" },
      el("label", { for: "aciklama" }, "Öğrenciye açıklama"),
      el("textarea", { id: "aciklama", rows: 5, maxlength: 4000, "aria-describedby": "aciklama-ipucu", oninput: (o) => { aciklama = o.target.value; kaydet(); kararlariCiz(); } }),
      el("p", { class: "ipucu", id: "aciklama-ipucu" }, "“Yanlış” dediğiniz maddelerden hazırlanır, değiştirebilirsiniz.")),
    el("p", { class: "hata", id: "karar-hata", role: "alert", hidden: true }),
    el("div", { class: "gezinme" },
      el("button", { type: "button", class: "dugme sade", id: "duzeltme", onclick: () => gonder(false) }, "Düzeltme iste"),
      el("button", { type: "button", class: "dugme ana", id: "onayla", onclick: () => gonder(true) }, "Belgeyi onayla")),
  );
}

async function gonder(onaylandi) {
  const tamam = onaylandi
    ? await sor("Belge onaylansın mı?", "Öğrenci onaylı belgeyi indirebilecek. Karar geri alınamaz.", "Onayla")
    : await sor("Düzeltme istensin mi?", "Açıklamanız öğrenciye gösterilecek ve belge yeniden yüklenene kadar listede “Düzeltme istenen” bölümünde kalacak.", "Düzeltme iste");
  if (!tamam) return;
  $("karar-hata").hidden = true;
  try {
    await istek("POST", `belgeler/${belgeId}/karar`, {
      yukleme_id: belge.yukleme.id, onaylandi, maddeler: kararlar, isyeri_uygun: isyeri === true, aciklama: $("aciklama").value,
    });
    sessionStorage.removeItem(anahtar);
    location.assign("/komisyon");
  } catch (hata) {
    hataGoster($("karar-hata"), hata);
  }
}

function verilenKarar(k, sira) {
  // Üye açıklamada her maddeyi yazmamış olabilir.
  const yazilmayan = k.yanlislar.filter((ad) => !k.aciklama.includes(ad));
  return el("div", { class: `sonuc ${k.onaylandi ? "iyi-kutu" : "kotu-kutu"}` },
    el("h3", {}, k.onaylandi ? "Onaylandı" : "Düzeltme istendi"),
    k.aciklama && el("p", { class: "cok-satir" }, k.aciklama),
    yazilmayan.length > 0 && el("p", {}, `Yanlış bulunan diğer maddeler: ${yazilmayan.join(", ")}.`),
    !k.isyeri_uygun && el("p", {}, "İşyeri uygun bulunmadı."),
    el("p", { class: "soluk" }, `${k.uye}, ${zamanYaz(k.zaman)}`),
    // Rapor en son karar içindir; geçmişte en yeni karar başta durur.
    sira === 0 && el("div", { class: "eylemler" }, el("button", { type: "button", class: "dugme sade", onclick: raporAl }, "Denetim raporunu indir")));
}

async function raporAl() {
  $("hata").hidden = true;
  try {
    await raporuIndir(belgeId);
  } catch (hata) {
    hataGoster($("hata"), hata);
    $("hata").scrollIntoView({ block: "center" });
  }
}

const KAYDA_GORE = "Ön kararlar, öğrencinin sisteme yazdığı bilgilere göre verildi; belgedeki yazının kayıtla aynı olduğunu kontrol edin.";

function okumaBilgisi() {
  const kutu = (...icerik) => el("p", { class: "bilgi", id: "okuma", role: "status" }, ...icerik);
  if (okuma === null) return kutu("Yapay zekâ belgeyi okuyor, ön kararlar birazdan yenilenecek…");
  if (okuma.okundu) return kutu("Yapay zekâ belgeyi okudu ve sistemdeki kayıtla karşılaştırdı. Yanlış okuyabilir; kaşe ve imzaya her zaman siz bakın.");
  if (!acik() || !belge.okuma_acik) return kutu(`Yapay zekâ bu belgeyi okumadı. ${KAYDA_GORE}`);
  return kutu(`${okuma.neden} ${KAYDA_GORE} `, el("button", { type: "button", class: "baglanti-dugme", onclick: okut }, "Yeniden dene"));
}

async function okut() {
  okuma = null;
  denetimKur();
  okuma = await belgeOkut(belgeId);
  if (okuma.okundu) belge = await incele();
  denetimKur();
}

function denetimKur() {
  const bakilacak = belge.maddeler.filter(sorunlu);
  const gecen = belge.maddeler.filter((m) => !sorunlu(m));
  $("denetim").replaceChildren(
    ...[
      el("div", { class: "kart-ust" },
        el("div", {},
          el("h2", {}, belge.ogrenci || "Adı yazılmamış"),
          el("p", { class: "soluk" }, `${belge.firma}, ${noktali(belge.baslama)} - ${noktali(belge.bitis)}`),
          el("p", { class: "soluk" }, `${belge.yukleme.sira}. yükleme, ${zamanYaz(belge.yukleme.zaman)}`,
            belge.onay_tarihi && `. Öğrencinin bildirdiği onay tarihi ${noktali(belge.onay_tarihi)}`)),
        durumEtiketi(belge.durum)),
      belge.uyarilar.length > 0 && el("div", { class: "sonuc kotu-kutu", id: "uyarilar" },
        el("h3", {}, "Belgeyle ilgili uyarılar"),
        el("ul", {}, ...belge.uyarilar.map((u) =>
          el("li", {}, el("span", {}, u.metin), u.belge && el("a", { href: `/inceleme/${u.belge}` }, "Diğer belgeye bak"))))),
      ...belge.gecmis.map(verilenKarar),
      okumaBilgisi(),
      el("h3", {}, `Bakmanız gerekenler (${bakilacak.length})`),
      el("ul", { class: "maddeler" }, ...bakilacak.map(maddeKur)),
      el("details", { class: "gecenler" }, el("summary", {}, `Ön denetimden geçenler (${gecen.length})`), el("ul", { class: "maddeler" }, ...gecen.map(maddeKur))),
      acik() && kararAlani(),
    ].filter(Boolean),
  );
  if (acik() && aciklama !== null) $("aciklama").value = aciklama;
  kararlariCiz();
}

const incele = async () => (await istek("POST", `belgeler/${belgeId}/incele`)).json();

const [kisi] = await acilis("komisyon");
kabuk("Belge inceleme", { kisi, dugmeler: [el("a", { class: "dugme sade", href: "/komisyon" }, "Listeye dön")] });
try {
  belge = await incele();
  okuma = { okundu: belge.yukleme.okundu, neden: "" };
  anahtar = `ek1-inceleme-${belge.yukleme.id}`;
  if (acik()) {
    ({ kararlar = {}, isyeri = null, aciklama = null } = JSON.parse(sessionStorage.getItem(anahtar)) ?? {});
  } else if (belge.karar?.yukleme_id === belge.yukleme.id) {
    kararlar = belge.karar.maddeler;
  }
  gorunumKur();
  if (acik() && belge.okuma_acik && !okuma.okundu) await okut();
  else denetimKur();
} catch (hata) {
  hataGoster($("hata"), hata);
}
