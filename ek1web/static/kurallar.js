import { kabuk, oturum } from "./ortak.js";

kabuk("Denetim kuralları", await oturum());

// /kurallar#m19 gibi bir adres o maddeyi açık getirir.
function maddeyiAc() {
  const madde = location.hash && document.getElementById(location.hash.slice(1));
  if (!madde) return;
  madde.open = true;
  madde.scrollIntoView();
}
window.addEventListener("hashchange", maddeyiAc);
maddeyiAc();
