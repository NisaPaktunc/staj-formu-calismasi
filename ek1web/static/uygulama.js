import { ALANLAR, BOLUMLER, ORNEK } from "./alanlar.js";
import { el, kisaTarih, uzunTarih } from "./arac.js";
import { kagitKur } from "./kagit.js";
import { acilis, hataGoster, indir, istek, kabuk, oku, oturum, sor } from "./ortak.js";
import { takvimKur } from "./takvim.js";

const $ = (id) => document.getElementById(id);
// /form/<id> kayıtlı belgeyi açar; /deneme giriş gerektirmez ve hiçbir şey saklamaz.
const belgeId = location.pathname.startsWith("/form/") ? location.pathname.split("/").pop() : null;
const SON_BOLUM = BOLUMLER.length - 1;

const durum = {
  degerler: {},
  dokunulan: new Set(), // hata yalnızca kullanıcının uğradığı alanda gösterilir
  bolum: 0,
  sonuclar: new Map(), // madde -> sonuç
  takvim: null,
  sonOneri: "", // bitişi sistem mi doldurdu, kullanıcı mı seçti?
};

const alanBul = (ad) => ALANLAR.find((a) => a.ad === ad);
const gorunur = (alan) => !alan.goster || alan.goster(durum.degerler);

// --- Kaydetme ---

let kaydedilen = "{}";
let kayitZamani;
let suren = Promise.resolve();

const doluDegerler = () => Object.fromEntries(ALANLAR.filter(gorunur).map((a) => [a.ad, durum.degerler[a.ad] ?? ""]).filter(([, d]) => d));

function kaydiPlanla() {
  if (!belgeId) return;
  clearTimeout(kayitZamani);
  $("taslak").textContent = "Kaydediliyor…";
  kayitZamani = setTimeout(() => kaydet().catch(() => {}), 700);
}

// Kayıtlar sırayla gider, böylece eski değerler yenilerin üzerine yazılmaz.
function kaydet() {
  clearTimeout(kayitZamani);
  suren = suren.catch(() => {}).then(async () => {
    const degerler = JSON.stringify(doluDegerler());
    if (degerler !== kaydedilen) {
      try {
        await istek("PUT", `belgeler/${belgeId}/degerler`, JSON.parse(degerler));
      } catch (hata) {
        $("taslak").textContent = `Kaydedilemedi. ${hata.message}`;
        if (!hata.kod) kayitZamani = setTimeout(() => kaydet().catch(() => {}), 5000);
        throw hata;
      }
      kaydedilen = degerler;
    }
    $("taslak").textContent = "Kaydedildi.";
  });
  return suren;
}

// Yazdıktan hemen sonra sayfadan çıkılırsa son değişiklik de gitsin.
window.addEventListener("pagehide", () => {
  const degerler = JSON.stringify(doluDegerler());
  if (!belgeId || degerler === kaydedilen) return;
  fetch(`/api/belgeler/${belgeId}/degerler`, {
    method: "PUT", keepalive: true, headers: { "Content-Type": "application/json", "X-EK1": "1" }, body: degerler,
  });
});

// --- Denetim ---

let istekNo = 0;
let zamanlayici;

function denetimiPlanla(bekleme = 250) {
  clearTimeout(zamanlayici);
  zamanlayici = setTimeout(denetle, bekleme);
}

async function denetle() {
  clearTimeout(zamanlayici);
  const no = ++istekNo;
  try {
    const veri = await (await istek("POST", "denetle", doluDegerler())).json();
    if (no !== istekNo) return false; // daha yeni bir istek var
    $("baglanti").hidden = true;
    durum.sonuclar = new Map(veri.sonuclar.map((s) => [s.madde, s]));
    durum.takvim = veri.takvim;
    if (bitisiOner()) return denetle();
    ciz();
    return true;
  } catch (hata) {
    if (no !== istekNo) return false;
    console.error(hata);
    $("baglanti").hidden = false;
    denetimiPlanla(5000);
    return false;
  }
}

// Bitiş boşsa ya da önceki öneriyse, 20 iş gününü tamamlayan güne ayarlanır.
function bitisiOner() {
  const oneri = durum.takvim?.onerilen_bitis;
  const { bitis_tarihi: bitis } = durum.degerler;
  if (!oneri || (bitis && bitis !== durum.sonOneri) || bitis === oneri) {
    if (oneri && bitis === oneri) durum.sonOneri = oneri;
    return false;
  }
  durum.sonOneri = oneri;
  degerYaz("bitis_tarihi", oneri);
  kagitCiz(durum.degerler, durum.bolum);
  kaydiPlanla();
  return true;
}

// --- Değer değişimi ---

function degerYaz(ad, deger) {
  durum.degerler[ad] = deger;
  const girdi = $(ad);
  if (girdi?.matches("input")) {
    if (girdi.value !== deger) girdi.value = deger;
  } else {
    for (const r of document.querySelectorAll(`input[name="${ad}"]`)) r.checked = r.value === deger;
  }
}

function degisti(ad, deger) {
  degerYaz(ad, deger);
  kaydiPlanla();
  uyrukGorunurlugu();
  kagitCiz(durum.degerler, durum.bolum);
  denetimiPlanla();
}

function baslamaSec(iso) {
  durum.dokunulan.add("baslama_tarihi").add("bitis_tarihi");
  degerYaz("bitis_tarihi", "");
  degisti("baslama_tarihi", iso);
  denetle();
}

// --- Alanların durumu ---

function maddeninSorunu(madde, ad) {
  const s = durum.sonuclar.get(madde);
  if (!s || s.karar === "doğru") return null;
  if (s.sorunlu_alanlar.length && !s.sorunlu_alanlar.includes(ad)) return null;
  return s;
}

function alanDurumu(alan) {
  const deger = (durum.degerler[alan.ad] ?? "").trim();
  if (alan.denetleyen) return { tur: "" }; // sonucu bağlı olduğu alanda görünür
  if (alan.denetlenmez) {
    return !alan.istege && !deger ? { tur: "yanlis", metin: `${alan.etiket} yazılmamış.` } : { tur: deger ? "dogru" : "" };
  }
  if (!durum.sonuclar.size) return { tur: "" };
  const sorunlar = alan.maddeler.map((m) => maddeninSorunu(m, alan.ad)).filter(Boolean);
  if (!sorunlar.length) return { tur: "dogru" };
  const bekliyor = sorunlar.every((s) => s.karar === "bekliyor");
  return { tur: bekliyor ? "bekliyor" : "yanlis", metin: sorunlar.map((s) => s.gerekce).join(" "), maddeler: sorunlar.map((s) => s.madde) };
}

// Bir bölümdeki sorunlar: { metin, ad, tur }. Tarihlerin uygunluğu (26) Tarihler bölümündedir.
function bolumSorunlari(no) {
  const gorulen = new Set();
  const liste = [];
  for (const alan of BOLUMLER[no].alanlar) {
    const d = alanDurumu(alan);
    if (!d.metin || gorulen.has(d.metin)) continue;
    gorulen.add(d.metin);
    liste.push({ ...d, ad: alan.ad, etiket: alan.etiket });
  }
  const s26 = durum.sonuclar.get(26);
  if (BOLUMLER[no].takvim && s26?.karar === "yanlış" && durum.sonuclar.get(12)?.karar === "doğru") {
    liste.push({ tur: "yanlis", metin: s26.gerekce, ad: "baslama_tarihi", etiket: "Staj tarihleri" });
  }
  return liste;
}

const hatalar = (no) => bolumSorunlari(no).filter((s) => s.tur === "yanlis");

// --- Çizim ---

function alanKur(alan) {
  const { ad, etiket } = alan;
  const mesaj = el("p", { class: "mesaj", id: `${ad}-mesaj`, "aria-live": "polite" });
  const ipucu = alan.ipucu && el("p", { class: "ipucu", id: `${ad}-ipucu` }, alan.ipucu);
  const aciklama = [ipucu && `${ad}-ipucu`, `${ad}-mesaj`].filter(Boolean).join(" ");
  // Yalnızca alanlar çizilir: özetteki düğmeler yeniden kurulursa, alandan çıkarken
  // onlara yapılan tıklama kaybolur.
  const ugra = () => {
    durum.dokunulan.add(ad);
    alanlariCiz();
    adimlariCiz();
  };
  const ad2 = [etiket, alan.istege && el("span", { class: "istege" }, " (varsa)")];

  if (alan.tur === "eh") {
    const secenek = (deger, yazi) =>
      el("label", {}, el("input", { type: "radio", name: ad, value: deger, onchange: () => { durum.dokunulan.add(ad); degisti(ad, deger); } }), el("span", {}, yazi));
    return el(
      "fieldset",
      { class: `alan eh${alan.genis ? " genis" : ""}`, id: ad, tabindex: "-1", "data-alan": ad, "aria-describedby": aciklama },
      el("legend", {}, etiket),
      el("div", { class: "secenekler" }, secenek("E", "Evet"), secenek("H", "Hayır")),
      ipucu,
      mesaj,
    );
  }
  return el(
    "div",
    { class: `alan${alan.genis ? " genis" : ""}`, "data-alan": ad },
    el("label", { for: ad }, ...ad2),
    el("input", {
      id: ad,
      type: alan.tur ?? "text",
      inputmode: alan.tus,
      maxlength: alan.tur === "date" ? null : 120,
      "aria-describedby": aciklama,
      oninput: (o) => {
        if (ad === "baslama_tarihi" && durum.degerler.bitis_tarihi === durum.sonOneri) degerYaz("bitis_tarihi", "");
        degisti(ad, o.target.value);
      },
      onblur: ugra,
    }),
    ipucu,
    mesaj,
  );
}

function bolumleriKur() {
  $("adimlar").replaceChildren(
    ...BOLUMLER.map((b, i) =>
      el("li", {}, el("button", { type: "button", onclick: () => bolumeGit(i) }, el("span", { class: "no" }, String(i + 1)), el("span", { class: "adim-ad" }, b.ad))),
    ),
  );
  $("bolumler").replaceChildren(
    ...BOLUMLER.map((b, i) =>
      el(
        "section",
        { class: "bolum", id: `bolum-${i}`, hidden: true, "aria-labelledby": `baslik-${i}` },
        el("h2", { id: `baslik-${i}`, tabindex: "-1" }, b.baslik),
        b.takvim && el("p", { class: "aciklama" }, "Takvimde başlama gününe dokunun. Bitiş tarihi, 20 iş gününü dolduracak şekilde seçilir."),
        el(
          "div",
          { class: b.takvim ? "tarih-duzeni" : "" },
          b.alanlar.length ? el("div", { class: "alanlar" }, ...b.alanlar.map(alanKur)) : null,
          b.takvim && el("div", { class: "takvim", id: "takvim" }),
        ),
        b.takvim && el("div", { class: "tarih-ozeti", id: "tarih-ozeti", "aria-live": "polite" }),
        i === SON_BOLUM && el("div", { id: "kontrol" }),
      ),
    ),
  );
  for (const alan of ALANLAR) if (durum.degerler[alan.ad]) degerYaz(alan.ad, durum.degerler[alan.ad]);
  uyrukGorunurlugu();
}

function uyrukGorunurlugu() {
  for (const alan of ALANLAR) if (alan.goster) document.querySelector(`[data-alan="${alan.ad}"]`).hidden = !gorunur(alan);
}

function ciz() {
  alanlariCiz();
  adimlariCiz();
  tarihOzetiCiz();
  if (durum.bolum === SON_BOLUM) kontrolCiz();
}

function alanlariCiz() {
  for (const alan of ALANLAR) {
    const kutu = document.querySelector(`[data-alan="${alan.ad}"]`);
    const d = alanDurumu(alan);
    const goster = d.tur === "dogru" ? !!durum.degerler[alan.ad] : durum.dokunulan.has(alan.ad);
    kutu.dataset.durum = goster ? d.tur : "";
    $(`${alan.ad}-mesaj`).textContent = goster && d.metin ? d.metin : "";
    $(alan.ad).setAttribute("aria-invalid", goster && d.tur === "yanlis" ? "true" : "false");
  }
}

function adimlariCiz() {
  [...$("adimlar").children].forEach((li, i) => {
    const dugme = li.firstElementChild;
    const etkin = i === durum.bolum;
    if (etkin) dugme.setAttribute("aria-current", "step");
    else dugme.removeAttribute("aria-current");
    const ugranan = BOLUMLER[i].alanlar.some((a) => durum.dokunulan.has(a.ad));
    const hataSayisi = i < SON_BOLUM && durum.sonuclar.size ? hatalar(i).length : null;
    li.dataset.durum = hataSayisi === 0 ? "tamam" : hataSayisi && ugranan && !etkin ? "eksik" : "";
    li.querySelector(".no").textContent = hataSayisi === 0 ? "✓" : String(i + 1);
    dugme.setAttribute("aria-label", `${i + 1}. ${BOLUMLER[i].ad}` + (hataSayisi === 0 ? ", tamam" : li.dataset.durum ? `, ${hataSayisi} düzeltme` : ""));
  });
}

function tarihOzetiCiz() {
  const { baslama_tarihi: baslama, bitis_tarihi: bitis } = durum.degerler;
  const t = durum.takvim;
  takvim?.guncelle({ baslama, bitis, isGunleri: new Set(t?.is_gunleri) });
  const kutu = $("tarih-ozeti");
  if (!baslama || !durum.sonuclar.size) return kutu.replaceChildren();

  const s12 = durum.sonuclar.get(12);
  const s26 = durum.sonuclar.get(26);
  const satirlar = [];
  if (s12.karar === "doğru" && s26) {
    satirlar.push(el("p", { class: s26.karar === "doğru" ? "iyi" : "kotu" }, s26.gerekce));
    // Tatiller aşağıda ayrıca yazılır.
    for (const n of s26.notlar) if (!n.startsWith("Aradaki tatiller")) satirlar.push(el("p", {}, n));
  }
  if (t) {
    if (bitis && bitis !== t.onerilen_bitis) {
      satirlar.push(
        el("p", {}, `20 iş günü ${uzunTarih(t.onerilen_bitis)} günü doluyor. `,
          el("button", { type: "button", class: "baglanti-dugme", onclick: () => { durum.sonOneri = t.onerilen_bitis; degisti("bitis_tarihi", t.onerilen_bitis); } }, "Bu tarihi kullan")),
      );
    }
    if (t.tatiller.length) satirlar.push(el("p", {}, `Sayılmayan tatiller: ${t.tatiller.map((x) => `${kisaTarih(x.tarih)} ${x.ad}`).join(", ")}.`));
    satirlar.push(sonGunSatiri(t));
  }
  kutu.replaceChildren(...satirlar);
}

function sonGunSatiri(t) {
  const neden = t.son_gun_basvurudan ? "yaz stajı başvurularının son günü" : "staj başlangıcından 20 gün önce";
  return el(
    "p",
    { class: t.son_gun_gecti ? "kotu" : "" },
    t.son_gun_gecti ? "İmzalı belgeyi yükleme süresi geçti: " : "İmzalı belgeyi en geç ",
    el("strong", {}, uzunTarih(t.son_yukleme_gunu)),
    t.son_gun_gecti ? ` (${neden}).` : ` günü yükleyin (${neden}). Başvurular ${kisaTarih(t.basvuru_ilk_gun)} günü başlar.`,
  );
}

function kontrolCiz() {
  const kok = $("kontrol");
  if (!durum.sonuclar.size) return kok.replaceChildren(el("p", {}, "Bilgiler denetleniyor…"));
  const hepsi = BOLUMLER.slice(0, SON_BOLUM).flatMap((_, no) => bolumSorunlari(no).map((s) => ({ ...s, no })));
  const duzelt = hepsi.filter((s) => s.tur === "yanlis");
  const kasede = hepsi.filter((s) => s.tur === "bekliyor");
  const satir = (s) =>
    el("li", {}, el("span", {}, el("strong", {}, `${BOLUMLER[s.no].ad}:`), " ", s.metin),
      el("button", { type: "button", class: "baglanti-dugme", "aria-label": `${s.etiket}: alana git`, onclick: () => bolumeGit(s.no, s.ad) }, "Alana git"));

  kok.replaceChildren(
    duzelt.length
      ? el("div", { class: "sonuc kotu-kutu" }, el("h3", {}, `${duzelt.length} yer düzeltilmeli`), el("ul", {}, ...duzelt.map(satir)))
      : el("div", { class: "sonuc iyi-kutu" }, el("h3", {}, "Yazılan bilgiler kurallara uyuyor"), el("p", {}, "Son kararı, imzalı belgeyi gördükten sonra komisyon verir.")),
    ...(kasede.length ? [el("div", { class: "sonuc kase-kutu" }, el("h3", {}, "Kaşede yazması gerekenler"), el("ul", {}, ...kasede.map(satir)))] : []),
    el("h3", {}, "Bundan sonra"),
    el(
      "ol",
      { class: "sonraki" },
      el("li", {}, "Formu indirip iki nüsha çıktısını alın."),
      el("li", {}, "Öğrenci onayı kutusuna tarihi yazın ve kalemle imzalayın."),
      el("li", {}, "Firma yetkilisine imzalatın ve kaşeletin. Resim olarak eklenen imza ve kaşe kabul edilmez."),
      el("li", {}, durum.takvim ? sonGunSatiri(durum.takvim) : "İmzalı belgeyi staj başlangıcından en az 20 gün önce yükleyin."),
    ),
    el(
      "div",
      { class: "pdf-yeri" },
      el("button", { type: "button", class: `dugme ${duzelt.length ? "sade" : "ana"}`, id: "pdf-indir", onclick: pdfIndir }, duzelt.length ? "Yine de PDF indir" : "PDF indir"),
      el("p", { id: "pdf-not", role: "status" }, duzelt.length ? "Bu haliyle imzalatırsanız belge komisyondan geri dönebilir." : ""),
    ),
  );
}

async function pdfIndir() {
  const dugme = $("pdf-indir");
  const not = $("pdf-not");
  dugme.disabled = true;
  not.textContent = "PDF hazırlanıyor…";
  try {
    if (belgeId) await kaydet();
    const yanit = belgeId ? await istek("POST", `belgeler/${belgeId}/pdf`) : await istek("POST", "pdf", doluDegerler());
    indir(await yanit.blob(), "ek1-staj-formu.pdf");
    not.replaceChildren("PDF indirildi. ", belgeId ? el("a", { href: "/belgelerim" }, "İmzalı belgeyi Belgelerim sayfasından yükleyin") : "");
  } catch (hata) {
    const alan = alanBul(hata.veri?.alanlar?.[0]);
    if (!alan) return hataGoster(not, hata);
    not.replaceChildren(
      `${BOLUMLER[alan.bolum].ad}, ${alan.etiket}: ${hata.message} `,
      el("button", { type: "button", class: "baglanti-dugme", onclick: () => bolumeGit(alan.bolum, alan.ad) }, "Alana git"),
    );
  } finally {
    dugme.disabled = false;
  }
}

// --- Gezinme ---

function bolumeGit(no, odakAlani) {
  // Sonraki bir bölüme geçerken atlanan bölümlerin eksikleri de görünür olsun.
  for (let i = 0; i < no; i++) BOLUMLER[i].alanlar.forEach((a) => durum.dokunulan.add(a.ad));
  durum.bolum = no;
  BOLUMLER.forEach((_, i) => ($(`bolum-${i}`).hidden = i !== no));
  $("geri").hidden = no === 0;
  $("devam").hidden = no === SON_BOLUM;
  $("devam").textContent = no === SON_BOLUM - 1 ? "Son kontrole geç" : "Devam";
  document.body.dataset.bolum = no;
  kagitCiz(durum.degerler, no);
  ciz();
  const hedef = odakAlani ? $(odakAlani) : $(`baslik-${no}`);
  window.scrollTo({ top: 0 });
  hedef.focus({ preventScroll: !odakAlani });
}

$("form").addEventListener("submit", async (olay) => {
  olay.preventDefault();
  if (durum.bolum === SON_BOLUM) return;
  const no = durum.bolum;
  BOLUMLER[no].alanlar.forEach((a) => durum.dokunulan.add(a.ad));
  await denetle();
  if (durum.bolum !== no) return;
  const ilk = durum.sonuclar.size ? hatalar(no)[0] : null;
  if (ilk) {
    ciz();
    const hedef = $(ilk.ad);
    hedef.focus();
    hedef.scrollIntoView({ block: "center" });
  } else {
    bolumeGit(no + 1);
  }
});
$("geri").addEventListener("click", () => bolumeGit(durum.bolum - 1));

function formuDegistir(degerler) {
  for (const { ad } of ALANLAR) degerYaz(ad, degerler[ad] ?? "");
  durum.dokunulan.clear();
  durum.sonOneri = "";
  kaydiPlanla();
  uyrukGorunurlugu();
  bolumeGit(0);
  denetle();
}

const doluMu = () => Object.values(durum.degerler).some(Boolean);

async function temizle() {
  if (doluMu() && (await sor("Form temizlensin mi?", "Yazdığınız bütün bilgiler silinir.", "Temizle"))) formuDegistir({});
}

async function ornekDoldur() {
  if (doluMu() && !(await sor("Örnek bilgiler yazılsın mı?", "Formdaki bilgilerin yerine uydurma örnek bilgiler gelir.", "Örnekle doldur"))) return;
  formuDegistir({ ...ORNEK, baslama_tarihi: ornekBaslama() });
}

// Staj döneminin ilk pazartesisi
function ornekBaslama() {
  if (!takvimBilgisi) return "";
  const gun = new Date(`${takvimBilgisi.yillar[takvimBilgisi.varsayilan_yil].ilk_gun}T00:00:00Z`);
  while (gun.getUTCDay() !== 1) gun.setUTCDate(gun.getUTCDate() + 1);
  return gun.toISOString().slice(0, 10);
}

const formDugmeleri = () => [
  el("button", { type: "button", class: "dugme sade", id: "ornek", onclick: ornekDoldur }, "Örnekle doldur"),
  el("button", { type: "button", class: "dugme sade", id: "temizle", onclick: temizle }, "Temizle"),
];

// --- Başlangıç ---

let takvim = null;
let takvimBilgisi = null;

const kagitCiz = kagitKur($("kagit"));

if (belgeId) {
  const [kisi, belge] = await acilis("ogrenci", `belgeler/${belgeId}`);
  // Komisyona gönderilmiş belge değiştirilemez; liste sayfası durumunu gösterir.
  if (!["taslak", "imza_bekliyor", "duzeltme"].includes(belge.durum)) location.replace("/");
  durum.degerler = { ...belge.degerler };
  kaydedilen = JSON.stringify(doluDegerler());
  if (belge.karar && !belge.karar.onaylandi) {
    $("komisyon-notu").hidden = false;
    $("komisyon-notu").append(el("h2", {}, "Komisyonun düzeltme notu"), el("p", { class: "cok-satir" }, belge.karar.aciklama));
    const digerleri = belge.karar.yanlislar.filter((ad) => !belge.karar.aciklama.includes(ad));
    if (digerleri.length) $("komisyon-notu").append(el("p", {}, `Yanlış bulunan diğer maddeler: ${digerleri.join(", ")}.`));
  }
  if (belge.durum !== "taslak") {
    $("cikti-notu").hidden = false;
    $("cikti-notu").textContent = "Bu formun PDF'ini indirmiştiniz. Bir bilgiyi değiştirirseniz o çıktı geçersiz olur; PDF'i yeniden indirip imzalatmanız gerekir.";
  }
  kabuk("EK-1 formu", { kisi, dugmeler: formDugmeleri() });
} else {
  kabuk("EK-1 formu", { ...(await oturum()), dugmeler: formDugmeleri() });
  $("taslak").textContent = "Bu deneme formu kaydedilmez, sayfayı kapatınca bilgiler silinir.";
}

bolumleriKur();
bolumeGit(0);
denetle();

try {
  takvimBilgisi = await oku("takvim");
  takvim = takvimKur($("takvim"), takvimBilgisi, baslamaSec);
  tarihOzetiCiz();
} catch (hata) {
  console.error(hata);
  $("takvim").replaceChildren(el("p", { class: "takvim-not" }, "Takvim yüklenemedi. Tarihleri yandaki alanlardan seçebilirsiniz."));
}
