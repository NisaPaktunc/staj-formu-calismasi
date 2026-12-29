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

// Yüklenen belgeyi yapay zekâya okutur. Okunamazsa sayfa yine çalışır, nedenini döndürür.
export async function belgeOkut(belgeId) {
  try {
    return await (await istek("POST", `belgeler/${belgeId}/oku`)).json();
  } catch (hata) {
    return { okundu: false, neden: hata.message };
  }
}

// Dosyayı, varsa doğrudan dosya sunucusuna, yoksa uygulamaya gönderir.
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

// Komisyonun kararını madde madde gösteren PDF
export const raporuIndir = async (belgeId) => indir(await (await istek("GET", `belgeler/${belgeId}/rapor`)).blob(), "ek1-denetim-raporu.pdf");

export function indir(blob, ad) {
  const adres = URL.createObjectURL(blob);
  el("a", { href: adres, download: ad }).click();
  setTimeout(() => URL.revokeObjectURL(adres), 60_000);
}

// Oturumdaki kişi; giriş yapılmamışsa null. Hesapların kapalı olduğu yayında `hesapVar` false olur.
export async function oturum() {
  try {
    const yanit = await fetch("/api/ben");
    return { kisi: yanit.ok ? await yanit.json() : null, hesapVar: yanit.status !== 503 };
  } catch {
    return { kisi: null, hesapVar: true }; // bağlantı yok; sayfa yine görünsün
  }
}

// Giriş isteyen sayfaların başı: kişiyi ve `yollar`daki verileri getirir. Rol uymuyorsa kişiyi
// kendi sayfasına gönderir, veri gelmezse nedenini yazar; ikisinde de sayfanın kalanı çalışmaz.
export async function acilis(rol, ...yollar) {
  const veriler = Promise.all(yollar.map(oku));
  veriler.catch(() => {}); // hata aşağıda, kişi belli olduktan sonra ele alınır
  let kisi = null;
  try {
    kisi = await oku("ben");
    if (kisi.rol === rol) return [kisi, ...(await veriler)];
    location.replace("/");
  } catch (hata) {
    if (hata.kod !== 401) acilmadi(hata, kisi);
  }
  return new Promise(() => {});
}

function acilmadi(hata, kisi) {
  const mesaj = el("p", { role: "alert" });
  hataGoster(mesaj, hata);
  document.body.replaceChildren(el("main", { class: "orta" },
    el("div", { class: "kart bos" }, el("h2", {}, "Bu sayfa açılamadı"), mesaj, el("p", {}, el("a", { href: "/" }, "Ana sayfaya dön")))));
  kabuk("Sayfa açılamadı", { kisi });
}

const MENU = {
  ogrenci: [["/ana-sayfa", "Ana sayfa"], ["/belgelerim", "Belgelerim"]],
  komisyon: [["/komisyon", "Gelen belgeler"], ["/istatistik", "İstatistik"]],
  konuk: [["/deneme", "Formu dene"]],
  ortak: [["/takvim", "Takvim"], ["/kurallar", "Kurallar"], ["/sorular", "Sorular"]],
};
// Menüde olmayan sayfalar, bağlı oldukları menü öğesini etkin gösterir.
const UST_SAYFA = [["/form/", "/belgelerim"], ["/inceleme/", "/komisyon"]];

function menuKur(kisi, hesapVar) {
  const ogeler = [...MENU[kisi?.rol ?? "konuk"], ...MENU.ortak];
  if (!kisi && hesapVar) ogeler.push(["/", "Giriş"]);
  const adres = UST_SAYFA.find(([bas]) => location.pathname.startsWith(bas))?.[1] ?? location.pathname;
  return el("nav", { class: "menu", "aria-label": "Ana menü" },
    ...ogeler.map(([yol, yazi]) => el("a", { href: yol, "aria-current": yol === adres ? "page" : null }, yazi)));
}

function temaDugmesi() {
  const dugme = el("button", { type: "button", class: "tema-dugmesi", onclick: () => window.temaSec(document.documentElement.dataset.tema === "koyu" ? "acik" : "koyu") });
  const guncelle = () => {
    const koyu = document.documentElement.dataset.tema === "koyu";
    const ad = koyu ? "Açık temaya geç" : "Koyu temaya geç";
    dugme.replaceChildren(simge(koyu ? "gunes" : "ay"));
    dugme.setAttribute("aria-label", ad);
    dugme.title = ad;
  };
  document.addEventListener("tema", guncelle);
  guncelle();
  return dugme;
}

function hesapMenusu(kisi) {
  const cikis = async () => {
    await istek("POST", "cikis");
    location.assign("/");
  };
  const kutu = el("details", { class: "hesap" },
    el("summary", { "aria-label": `Hesap: ${kisi.ad}` }, el("span", {}, kisi.ad)),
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

// `bant`, renkli üst alanda başlığın altına gelir.
// Sayfanın içeriğini üst çubuk, ödev uyarısı, sayfa başlığı ve alt bilgiyle çevreler.
export function kabuk(baslik, { kisi = null, hesapVar = true, dugmeler = [], bant = null } = {}) {
  const icerik = [...document.body.childNodes];
  document.body.append(
    el("header", { class: "ust" },
      el("div", { class: "ust-ic" },
        el("a", { class: "marka", href: "/" }, "Staj Portalı"),
        menuKur(kisi, hesapVar),
        temaDugmesi(),
        kisi && hesapMenusu(kisi)),
      el("p", { class: "deneme" }, el("strong", {}, "Ders projesi, deneme sürümü."), " Gerçek kişi, firma bilgisi ya da belge kullanmayın."),
      el("div", { class: "sayfa-basi" }, el("h1", {}, baslik), dugmeler.length > 0 && el("div", { class: "ust-dugmeler" }, ...dugmeler)),
      bant),
    ...icerik,
    el("footer", { class: "alt" },
      el("p", {}, "Yaz stajı kabul formu (EK-1) için hazırlanmış bir öğrenci projesidir. Hiçbir kurumun resmî sistemi değildir. Sitedeki kişi, firma ve belgeler uydurmadır.")),
  );
  document.body.classList.add("hazir");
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
