import { el, noktali } from "./arac.js";
import { STAJ_TURU } from "./alanlar.js";

// ORN.FR.0001 formunun ekrandaki benzeri. Yalnızca önizlemedir; PDF,
// ek1pdf içindeki boş şablondan üretilir.

const SATIRLAR = {
  ogrenci: [
    ["Adı Soyadı", (d) => d.ogrenci_ad_soyad, "Öğrenci Numarası", (d) => d.ogrenci_no],
    ["Kimlik No / Uyruk", (d) => [d.tc_kimlik_no, d.uyruk].filter(Boolean).join(" / "), "Doğum Tarihi", (d) => noktali(d.dogum_tarihi)],
    ["E-posta / Telefon", (d) => [d.ogrenci_eposta, d.ogrenci_telefon].filter(Boolean).join(" / "), "Önceki stajları", (d) => d.onceki_stajlar],
  ],
  yer: [
    ["Adı", (d) => d.firma_adi, "", () => ""],
    ["Faaliyet Alanı", (d) => d.faaliyet_alani, "Başlama Tarihi", (d) => noktali(d.baslama_tarihi)],
    ["Telefon", (d) => d.firma_telefon, "Bitiş Tarihi", (d) => noktali(d.bitis_tarihi)],
    ["Faks", (d) => d.faks, "Staj Türü ve Gün Sayısı", () => STAJ_TURU],
    ["E-posta", (d) => d.firma_eposta, "Cumartesi çalışılıyor mu? (E/H)", (d) => d.cumartesi],
    ["Çalışan Sayısı", (d) => d.calisan_sayisi, "Ücret alıyor mu? (E/H)", (d) => d.ucret],
    ["Mühendis Sayısı ve Alanı", (d) => d.muhendis_sayisi, "Yurt dışı stajı mı? (E/H)", (d) => d.yurt_disi],
  ],
  yetkili: [
    ["Adı Soyadı", (d) => d.yetkili_ad_soyad],
    ["Görev Unvanı", (d) => d.yetkili_unvan],
    ["E-posta", (d) => d.yetkili_eposta],
    ["Telefon", (d) => d.yetkili_telefon],
  ],
};

export function kagitKur(kok) {
  const guncellenecek = [];
  const deger = (oku) => {
    const td = el("td");
    guncellenecek.push([td, oku]);
    return td;
  };
  const satir = (s, ...ek) => {
    const hucreler = [];
    for (let i = 0; i < s.length; i += 2) hucreler.push(el("th", { scope: s[i] ? "row" : null }, s[i]), deger(s[i + 1]));
    return el("tr", {}, ...hucreler, ...ek);
  };
  const imza = (metin) => el("span", { class: "imza-yeri" }, metin);
  const bolum = (sinif, baslik, tablo) => el("section", { class: `k-bolum ${sinif}` }, el("h3", {}, baslik), tablo);

  kok.replaceChildren(
    el("p", { class: "ornek-yazi", "aria-hidden": "true" }, "ÖRNEK"),
    el(
      "div",
      { class: "k-baslik" },
      el("p", {}, "STAJ KABUL FORMU (Yaz stajı)", el("br"), "Örnek form. Hiçbir kuruma ait değildir."),
      el("strong", {}, "EK-1"),
    ),
    bolum("k0", "ÖĞRENCİNİN", el("table", { class: "dort" }, ...SATIRLAR.ogrenci.map((s) => satir(s)))),
    bolum("k1 k2", "STAJ YAPILAN YERİN", el("table", { class: "dort" }, ...SATIRLAR.yer.map((s) => satir(s)))),
    bolum(
      "k3",
      "İŞVEREN VEYA YETKİLİNİN",
      el("table", { class: "uc-sutun" }, ...SATIRLAR.yetkili.map((s, i) => satir(s, i === 0 && el("td", { rowspan: 4 }, imza("Firma imzası ve kaşesi"))))),
    ),
    el(
      "div",
      { class: "k-onay" },
      el(
        "div",
        {},
        el("h3", {}, "ÖĞRENCİNİN ONAYI"),
        el("p", {}, "Formdaki bilgilerin doğru olduğunu bildiririm."),
        imza("Tarih ve öğrenci imzası"),
      ),
      el("div", {}, el("h3", {}, "STAJ KOMİSYONUNUN ONAYI"), el("p", {}, "Komisyon doldurur.")),
    ),
  );
  return (degerler, bolumNo) => {
    for (const [td, oku] of guncellenecek) td.textContent = oku(degerler) || "";
    for (const b of kok.querySelectorAll(".k-bolum")) b.classList.toggle("etkin", b.classList.contains(`k${bolumNo}`));
  };
}
