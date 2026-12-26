// Küçük yardımcılar: DOM ve tarih. Kullanıcının yazdığı metin yalnızca textContent ile basılır.

export function el(etiket, ozellikler = {}, ...cocuklar) {
  const d = document.createElement(etiket);
  for (const [ad, deger] of Object.entries(ozellikler)) {
    if (deger == null || deger === false) continue;
    if (ad.startsWith("on")) d.addEventListener(ad.slice(2), deger);
    else if (ad === "class") d.className = deger;
    else d.setAttribute(ad, deger === true ? "" : deger);
  }
  d.append(...cocuklar.filter((c) => c != null && c !== false));
  return d;
}

export const isoTarih = (yil, ay, gun) =>
  `${yil}-${String(ay + 1).padStart(2, "0")}-${String(gun).padStart(2, "0")}`;

export const noktali = (iso) => (iso ? iso.split("-").reverse().join(".") : "");

const uzunBicim = new Intl.DateTimeFormat("tr-TR", { day: "numeric", month: "long", year: "numeric", weekday: "long", timeZone: "UTC" });
export const uzunTarih = (iso) => uzunBicim.format(new Date(`${iso}T00:00:00Z`));

const kisaBicim = new Intl.DateTimeFormat("tr-TR", { day: "numeric", month: "long", timeZone: "UTC" });
export const kisaTarih = (iso) => kisaBicim.format(new Date(`${iso}T00:00:00Z`));

const ayBicim = new Intl.DateTimeFormat("tr-TR", { month: "long", year: "numeric", timeZone: "UTC" });
export const ayAdi = (yil, ay) => ayBicim.format(new Date(Date.UTC(yil, ay, 1)));
