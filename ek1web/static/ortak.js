// Bütün sayfaların kullandığı parçalar: istek, menü ve üst çubuk, onay penceresi, durum adları.
import { el } from "./arac.js";
import { simge } from "./simgeler.js";

export class IstekHatasi extends Error {
  constructor(mesaj, kod, veri) {
    super(mesaj);
    this.kod = kod;
    this.veri = veri;
  }
}

// `govde` bir nesneyse JSON, dosyaysa olduğu gibi gönderilir. Yanıtın kendisini döndürür.
export async function istek(yontem, yol, govde) {
  const basliklar = { "X-EK1": "1" };
  if (govde instanceof Blob) basliklar["Content-Type"] = "application/pdf";
  else if (govde !== undefined) {
    basliklar["Content-Type"] = "application/json";
    govde = JSON.stringify(govde);
  }
  let yanit;
  try {
    yanit = await fetch(`/api/${yol}`, { method: yontem, headers: basliklar, body: govde });
  } catch {
    throw new IstekHatasi("Sunucuya ulaşılamadı. Bağlantınızı kontrol edin.", 0);
  }
  if (yanit.ok) return yanit;
  const veri = await yanit.json().catch(() => ({}));
  if (yanit.status === 401 && yol !== "giris") location.assign("/");
  throw new IstekHatasi(veri.hata ?? "Beklenmeyen bir hata oldu.", yanit.status, veri);
}

export const oku = async (yol) => (await istek("GET", yol)).json();

// Dosyayı, varsa doğrudan dosya sunucusuna, yoksa uygulamaya gönderir.
// Yüklenen belgeyi yapay zekâya okutur. Okunamazsa sayfa yine çalışır, nedenini döndürür.
export async function belgeOkut(belgeId) {
  try {
    return await (await istek("POST", `belgeler/${belgeId}/oku`)).json();
  } catch (hata) {
    return { okundu: false, neden: hata.message };
  }
}

export async function belgeYukle(belgeId, dosya, onayTarihi) {
  const yol = `belgeler/${belgeId}/yukleme?onay_tarihi=${onayTarihi}`;
  const hedef = await (await istek("POST", `belgeler/${belgeId}/yukleme-adresi`)).json();
  if (!hedef.adres) return istek("PUT", yol, dosya);
  let yanit;
  try {
    yanit = await fetch(hedef.adres, { method: "PUT", headers: { "Content-Type": "application/pdf" }, body: dosya });
  } catch {
    throw new IstekHatasi("Dosya gönderilemedi. Bağlantınızı kontrol edin.", 0);
  }
  if (!yanit.ok) throw new IstekHatasi("Dosya kabul edilmedi. PDF olmalı ve 10 MB'ı geçmemeli.", yanit.status);
  return istek("PUT", `${yol}&dosya=${hedef.dosya}`);
}

// Yüklenmiş belge başka bir sunucudan gelebilir; tarayıcı bağlantı olarak açar.
export const yukleneniIndir = (yuklemeId) => el("a", { href: `/api/yuklemeler/${yuklemeId}/pdf`, download: "" }).click();

export function indir(blob, ad) {
  const adres = URL.createObjectURL(blob);
  el("a", { href: adres, download: ad }).click();
  setTimeout(() => URL.revokeObjectURL(adres), 60_000);
}

// Oturumdaki kişi; giriş yapılmamışsa null. Hesapların kapalı olduğu yayında `hesapVar` false olur.
export async function oturum() {
  const yanit = await fetch("/api/ben");
  return { kisi: yanit.ok ? await yanit.json() : null, hesapVar: yanit.status !== 503 };
}

const MENU = {
  ogrenci: [["/ana-sayfa", "ev", "Ana sayfa"], ["/belgelerim", "belge", "Belgelerim"]],
  komisyon: [["/komisyon", "gelen", "Gelen belgeler"]],
  konuk: [["/deneme", "kalem", "Formu dene"]],
  ortak: [["/takvim", "takvim", "Takvim"], ["/sorular", "soru", "Sorular"]],
};
// Menüde olmayan sayfalar, bağlı oldukları menü öğesini etkin gösterir.
const UST_SAYFA = [["/form/", "/belgelerim"], ["/inceleme/", "/komisyon"]];

function menuKur(kisi, hesapVar) {
  const ogeler = [...MENU[kisi?.rol ?? "konuk"], ...MENU.ortak];
  if (!kisi && hesapVar) ogeler.push(["/", "giris", "Giriş"]);
  const adres = UST_SAYFA.find(([bas]) => location.pathname.startsWith(bas))?.[1] ?? location.pathname;
  return el("nav", { class: "menu", "aria-label": "Ana menü" },
    ...ogeler.map(([yol, resim, yazi]) => el("a", { href: yol, "aria-current": yol === adres ? "page" : null }, simge(resim), el("span", {}, yazi))));
}

function temaSecici() {
  const secenek = (tema, resim, ad) =>
    el("button", { type: "button", "data-tema-sec": tema, "aria-label": ad, title: ad, onclick: () => window.temaSec(tema) }, simge(resim));
  const kutu = el("div", { class: "tema-secici", role: "group", "aria-label": "Tema" }, secenek("acik", "gunes", "Açık tema"), secenek("koyu", "ay", "Koyu tema"));
  const guncelle = () => {
    for (const d of kutu.children) d.setAttribute("aria-pressed", d.dataset.temaSec === document.documentElement.dataset.tema ? "true" : "false");
  };
  document.addEventListener("tema", guncelle);
  guncelle();
  return kutu;
}

function hesapMenusu(kisi) {
  const cikis = async () => {
    await istek("POST", "cikis");
    location.assign("/");
  };
  const kutu = el("details", { class: "hesap" },
    el("summary", { "aria-label": `Hesap: ${kisi.ad}` }, kisi.ad.charAt(0)),
    el("div", { class: "hesap-ic" }, el("strong", {}, kisi.ad), el("span", { class: "soluk" }, kisi.rol === "komisyon" ? "Komisyon üyesi" : "Öğrenci"),
      el("button", { type: "button", class: "dugme sade", id: "cikis", onclick: cikis }, "Çıkış yap")));
  document.addEventListener("click", (o) => { if (!kutu.contains(o.target)) kutu.open = false; });
  kutu.addEventListener("keydown", (o) => {
    if (o.key !== "Escape") return;
    kutu.open = false;
    kutu.firstElementChild.focus();
  });
  return kutu;
}

const marka = () =>
  el("div", { class: "marka" }, el("img", { src: "/simge.svg", alt: "", width: 40, height: 40 }),
    el("p", {}, el("strong", {}, "Staj Portalı"), el("span", {}, "Ders projesi")));

// Sayfanın içeriğini yan menü, üst çubuk ve ödev uyarısıyla çevreler.
export function kabuk(baslik, { kisi = null, hesapVar = true, dugmeler = [] } = {}) {
  const icerik = el("div", { class: "icerik" },
    el("header", { class: "ust" },
      el("img", { class: "ust-simge", src: "/simge.svg", alt: "", width: 34, height: 34 }),
      el("h1", {}, baslik),
      dugmeler.length > 0 && el("div", { class: "ust-dugmeler" }, ...dugmeler),
      temaSecici(),
      kisi && hesapMenusu(kisi)),
    el("p", { class: "deneme" }, el("strong", {}, "Ders projesi, deneme sürümü."), " Hiçbir kurumun resmî sistemi değildir. Sitedeki kişi, firma ve belgeler uydurmadır. Gerçek kimlik, telefon, firma bilgisi ya da belge kullanmayın."));
  icerik.append(...document.body.childNodes);
  document.body.append(
    el("aside", { class: "yan" }, marka(), menuKur(kisi, hesapVar),
      el("div", { class: "yan-alt" }, el("img", { src: "/cizim/baykus.svg", alt: "", width: 118, height: 126 }), el("p", {}, kisi?.rol === "ogrenci" ? `Kolay gelsin, ${kisi.ad.split(" ")[0]}!` : "Kolay gelsin!"))),
    icerik,
  );
  document.body.classList.add("hazir");
}

// Çizimli karşılama alanı
export function karsilama(baslik, metin, eylem, elYazisi) {
  return el("section", { class: "karsilama" },
    el("div", { class: "karsilama-yazi" }, el("h2", {}, baslik), el("p", {}, metin), eylem),
    elYazisi && el("p", { class: "el-yazisi", "aria-hidden": "true" }, elYazisi));
}

export function sor(baslik, metin, tamam) {
  const kutu = el(
    "dialog",
    { "aria-labelledby": "onay-baslik" },
    el(
      "form",
      { method: "dialog" },
      el("h2", { id: "onay-baslik" }, baslik),
      el("p", {}, metin),
      el(
        "div",
        { class: "gezinme" },
        el("button", { class: "dugme sade", value: "vazgec" }, "Vazgeç"),
        el("button", { class: "dugme ana", value: "tamam", id: "onay-tamam" }, tamam),
      ),
    ),
  );
  document.body.append(kutu);
  kutu.showModal();
  return new Promise((coz) =>
    kutu.addEventListener("close", () => {
      kutu.remove();
      coz(kutu.returnValue === "tamam");
    }),
  );
}

export const DURUMLAR = {
  taslak: "Taslak",
  imza_bekliyor: "İmza bekliyor",
  yuklendi: "Yüklendi",
  komisyonda: "Komisyonda",
  onaylandi: "Onaylandı",
  duzeltme: "Düzeltme istendi",
};
export const durumEtiketi = (durum) => el("span", { class: `durum durum-${durum}` }, DURUMLAR[durum]);

const zamanBicim = new Intl.DateTimeFormat("tr-TR", { day: "numeric", month: "long", year: "numeric", hour: "2-digit", minute: "2-digit", timeZone: "Europe/Istanbul" });
export const zamanYaz = (iso) => zamanBicim.format(new Date(iso));

// Bugünden o güne kadar geçen gün; geçmiş günlerde eksi.
export const gunFarki = (iso) => Math.round((Date.parse(iso) - Date.parse(bugunIso())) / 864e5);

export const bugunIso = () => new Intl.DateTimeFormat("en-CA", { timeZone: "Europe/Istanbul" }).format(new Date());

export function hataGoster(kutu, hata) {
  if (!(hata instanceof IstekHatasi)) console.error(hata);
  kutu.textContent = hata instanceof IstekHatasi ? hata.message : "Beklenmeyen bir hata oldu.";
  kutu.hidden = false;
}
