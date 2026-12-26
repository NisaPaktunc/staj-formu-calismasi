// Öğrencinin belgesiyle ilgili, ana sayfa ile Belgelerim'in ortak kullandığı parçalar.
import { el } from "./arac.js";
import { belgeOkut, belgeYukle, bugunIso, istek } from "./ortak.js";

const ASAMALAR = ["Bilgiler", "İmza", "Komisyon", "Sonuç"];
export const ASAMA = { taslak: 0, imza_bekliyor: 1, duzeltme: 1, yuklendi: 2, komisyonda: 2, onaylandi: 4 };

// Belgenin dört aşaması; bulunduğu aşama koyu yazılır.
export const asamaCizgisi = (adim, ad = "Staj süreci") =>
  el("ol", { class: "yol", "aria-label": ad },
    ...ASAMALAR.map((a, i) => el("li", { class: i < adim ? "bitti" : i === adim ? "simdi" : "", "aria-current": i === adim ? "step" : null }, a)));

export async function belgeEkle() {
  const { id } = await (await istek("POST", "belgeler")).json();
  location.assign(`/form/${id}`);
}

// Yüklenen dosyada komisyon açmadan düzeltilebilecek sorunlar; yoksa null
export function yuklemeUyarisi(b) {
  const { basilmamis, eksikler } = b.yukleme;
  if (!basilmamis && !eksikler.length) return null;
  return el("div", { class: "sonuc kotu-kutu" },
    el("h4", {}, "Yüklediğiniz dosyada sorun görünüyor"),
    el("ul", {},
      basilmamis && el("li", {}, "Dosya basılıp taranmış görünmüyor. Çıktıyı kalemle imzalayıp kaşeletin, sonra tarayın."),
      ...eksikler.map((e) => el("li", {}, e))),
    b.durum === "yuklendi" && el("p", {}, "Komisyon belgeyi açana kadar dosyayı değiştirebilirsiniz."));
}

// `yap`, verilen işi çalıştırır; hatayı gösterir ve sayfayı yeniler.
export function yuklemeFormu(b, baslik, yap) {
  const ad = el("span", { class: "dosya-adi", "aria-live": "polite" }, "ya da PDF'i buraya sürükleyin");
  const kutu = el("div", { class: "birak" });
  const dosya = el("input", {
    type: "file", id: `dosya-${b.id}`, accept: "application/pdf,.pdf", required: true,
    onchange: () => {
      const secilen = dosya.files[0];
      ad.textContent = secilen ? secilen.name : "ya da PDF'i buraya sürükleyin";
      kutu.classList.toggle("dolu", !!secilen);
    },
    ondragenter: () => kutu.classList.add("ustunde"),
    ondragleave: () => kutu.classList.remove("ustunde"),
    ondrop: () => kutu.classList.remove("ustunde"),
  });
  const tarih = el("input", { type: "date", id: `tarih-${b.id}`, max: bugunIso(), required: true });
  const gonder = el("button", { class: "dugme ana" }, "Yükle");
  // Dosya girdisi kutunun tamamını kaplar; sürükleyip bırakmayı tarayıcı kendisi yapar.
  kutu.append(el("span", { class: "dugme sade", "aria-hidden": "true" }, "Dosya seç"), ad, dosya);
  return el(
    "form",
    {
      class: "yukleme",
      onsubmit: (olay) => {
        olay.preventDefault();
        gonder.disabled = true;
        gonder.textContent = "Yükleniyor…";
        yap(async () => {
          await belgeYukle(b.id, dosya.files[0], tarih.value);
          if (!b.okuma_acik) return;
          gonder.textContent = "Yüklendi, yapay zekâ okuyor…";
          await belgeOkut(b.id);
        }).finally(() => {
          gonder.disabled = false;
          gonder.textContent = "Yükle";
        });
      },
    },
    el("h4", {}, baslik),
    el("div", { class: "alan" }, el("label", { for: dosya.id }, "Taranmış belge (PDF)"), kutu),
    b.okuma_acik && el("p", { class: "ipucu" }, "Dosyayı Google'ın yapay zekâsı Gemini okur ve Google içeriği kullanabilir. Yalnızca uydurma belge yükleyin."),
    el("div", { class: "yukleme-alt" },
      el("div", { class: "alan" }, el("label", { for: tarih.id }, "Belgeye yazdığınız onay tarihi"), tarih), gonder),
  );
}
