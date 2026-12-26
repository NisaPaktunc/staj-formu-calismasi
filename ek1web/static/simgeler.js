// Tema düğmesinin simgeleri. Süs amaçlıdır; anlam düğmenin adındadır.
const YOLLAR = {
  gunes: "M12 16.5a4.5 4.5 0 1 1 0-9a4.5 4.5 0 0 1 0 9zM12 2v2.5M12 19.5V22M2 12h2.5M19.5 12H22M5 5l1.7 1.7M17.3 17.3 19 19M19 5l-1.7 1.7M6.7 17.3 5 19",
  ay: "M20 14.5A8.5 8.5 0 0 1 9.5 4a8.5 8.5 0 1 0 10.5 10.5z",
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
