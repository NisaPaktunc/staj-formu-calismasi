import { bugunIso } from "./ortak.js";
import { ayAdi, el, isoTarih, kisaTarih, uzunTarih } from "./arac.js";

const GUNLER = ["Pt", "Sa", "Ça", "Pe", "Cu", "Ct", "Pz"];

// Bir ay gösterir. Güne dokununca `sec(iso)` çağrılır; `sec` yoksa yalnızca gösterir. İş günlerini servis hesaplar.
export function takvimKur(kok, bilgi, sec) {
  const ilkDonem = bilgi.yillar[bilgi.varsayilan_yil];
  let [yil, ay] = ilkDonem.ilk_gun.split("-").map(Number);
  ay -= 1;
  let secim = { baslama: "", bitis: "", isGunleri: new Set() };

  const donem = (y) => bilgi.yillar[y];
  const secilebilir = (iso) => {
    const d = donem(iso.slice(0, 4));
    return !!d && iso >= d.ilk_gun && (!d.son_gun || iso <= d.son_gun);
  };

  function kaydir(fark) {
    const t = new Date(Date.UTC(yil, ay + fark, 1));
    yil = t.getUTCFullYear();
    ay = t.getUTCMonth();
    ciz();
  }

  function gun(no) {
    const iso = isoTarih(yil, ay, no);
    const tatil = donem(yil)?.tatiller[iso];
    const haftaGunu = (new Date(Date.UTC(yil, ay, no)).getUTCDay() + 6) % 7;
    const icinde = secim.baslama && iso >= secim.baslama && iso <= secim.bitis;
    const siniflar = ["gun"];
    if (haftaGunu > 4) siniflar.push("hafta-sonu");
    if (tatil) siniflar.push("tatil");
    if (icinde) siniflar.push(secim.isGunleri.has(iso) ? "is-gunu" : "ara");
    if (iso === secim.baslama || iso === secim.bitis) siniflar.push("uc");
    if (iso === bugunIso()) siniflar.push("bugun");
    if (!sec) return el("span", { class: siniflar.join(" ") + (secilebilir(iso) ? "" : " kapali"), title: tatil }, String(no));
    const ek = [tatil, icinde && secim.isGunleri.has(iso) && "staj iş günü"].filter(Boolean).join(", ");
    return el(
      "button",
      {
        type: "button",
        class: siniflar.join(" "),
        disabled: !secilebilir(iso),
        title: tatil,
        "data-gun": iso,
        "aria-pressed": iso === secim.baslama ? "true" : "false",
        "aria-label": uzunTarih(iso) + (ek ? `, ${ek}` : ""),
        onclick: () => sec(iso),
      },
      String(no),
    );
  }

  function ciz() {
    const odak = kok.contains(document.activeElement) ? document.activeElement.dataset : null;
    const ilkBosluk = (new Date(Date.UTC(yil, ay, 1)).getUTCDay() + 6) % 7;
    const gunSayisi = new Date(Date.UTC(yil, ay + 1, 0)).getUTCDate();
    const d = donem(yil);
    const aylik = Object.entries(d?.tatiller ?? {}).filter(([g]) => g.startsWith(isoTarih(yil, ay, 1).slice(0, 7)));
    kok.replaceChildren(
      el(
        "div",
        { class: "takvim-ust" },
        el("button", { type: "button", class: "ok", "aria-label": "Önceki ay", "data-ok": "-1", onclick: () => kaydir(-1) }, "‹"),
        el("strong", { "aria-live": "polite" }, ayAdi(yil, ay)),
        el("button", { type: "button", class: "ok", "aria-label": "Sonraki ay", "data-ok": "1", onclick: () => kaydir(1) }, "›"),
      ),
      el(
        "div",
        { class: "takvim-gunler" },
        ...GUNLER.map((g) => el("span", { class: "gun-adi", "aria-hidden": "true" }, g)),
        ...Array.from({ length: ilkBosluk }, () => el("span")),
        ...Array.from({ length: gunSayisi }, (_, i) => gun(i + 1)),
      ),
      el(
        "p",
        { class: "takvim-not" },
        aylik.length ? aylik.map(([g, ad]) => `${kisaTarih(g)}: ${ad}`).join(" · ") + ". " : "",
        d
          ? `${yil} yazında staj ${kisaTarih(d.ilk_gun)} gününden ${d.son_gun ? `${kisaTarih(d.son_gun)} gününe kadar` : "itibaren"} yapılabilir.` +
              (d.son_gun ? "" : " Güz yarıyılının başlangıcı henüz açıklanmadı.")
          : `${yil} yazının takvimi sistemde yok.`,
      ),
    );
    if (odak?.gun) kok.querySelector(`[data-gun="${odak.gun}"]`)?.focus();
    if (odak?.ok) kok.querySelector(`[data-ok="${odak.ok}"]`)?.focus();
  }

  ciz();
  return {
    guncelle(yeni) {
      if (yeni.baslama && yeni.baslama !== secim.baslama && donem(yeni.baslama.slice(0, 4))) {
        [yil, ay] = yeni.baslama.split("-").map(Number);
        ay -= 1;
      }
      secim = yeni;
      ciz();
    },
  };
}
