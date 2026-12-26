// Çizgi simgeler. Hepsi süs amaçlıdır; anlam yanlarındaki yazıdadır.
const YOLLAR = {
  ev: "M3 11 12 4l9 7M5.5 9.5V20h13V9.5M10 20v-6h4v6",
  belge: "M6 3h8l4 4v14H6zM14 3v4h4M9 12h6M9 16h6",
  takvim: "M4 6h16v14H4zM4 10.5h16M8 3v5M16 3v5M8 14.5h3",
  soru: "M12 21a9 9 0 1 1 0-18a9 9 0 0 1 0 18zM9.5 9.5a2.5 2.5 0 1 1 3.6 2.3c-.8.4-1.1.9-1.1 1.7M12 16.6v.1",
  giris: "M14 4h5v16h-5M4 12h11M11 8l4 4-4 4",
  kalem: "M4 20l1-4.5L16 4.5l3.5 3.5L8.5 19zM14 6.5l3.5 3.5",
  gelen: "M4 13 7 5h10l3 8v6H4zM4 13h5l1.5 2.5h3L15 13h5",
  gunes: "M12 16.5a4.5 4.5 0 1 1 0-9a4.5 4.5 0 0 1 0 9zM12 2v2.5M12 19.5V22M2 12h2.5M19.5 12H22M5 5l1.7 1.7M17.3 17.3 19 19M19 5l-1.7 1.7M6.7 17.3 5 19",
  ay: "M20 14.5A8.5 8.5 0 0 1 9.5 4a8.5 8.5 0 1 0 10.5 10.5z",
  bulut: "M7 18.5a4.5 4.5 0 0 1-.5-9a6 6 0 0 1 11.6 1.3A3.9 3.9 0 0 1 17.5 18.5H16M12 20v-8M8.8 15l3.2-3.2 3.2 3.2",
  kum: "M6 3h12M6 21h12M7.5 3v3.5L12 12l4.5-5.5V3M7.5 21v-3.5L12 12l4.5 5.5V21",
  tamam: "M12 21a9 9 0 1 1 0-18a9 9 0 0 1 0 18zM8 12.3l2.8 2.8L16 9.5",
  geri: "M9 7 4 12l5 5M4 12h11a5 5 0 0 1 0 10",
  liste: "M9 6h11M9 12h11M9 18h11M4.5 6h.1M4.5 12h.1M4.5 18h.1",
};

export function simge(ad) {
  const NS = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(NS, "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("class", "simge");
  svg.setAttribute("aria-hidden", "true");
  const yol = document.createElementNS(NS, "path");
  yol.setAttribute("d", YOLLAR[ad]);
  svg.append(yol);
  return svg;
}
