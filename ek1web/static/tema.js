// Açık ve koyu tema. Sayfa çizilmeden çalışsın diye modül değildir.
// Kullanıcı seçim yapmadıysa cihazın ayarı geçerlidir.
(() => {
  const ANAHTAR = "ek1-tema";
  const sistem = matchMedia("(prefers-color-scheme: dark)");
  let secilen = null;

  function oku() {
    try {
      const kayit = localStorage.getItem(ANAHTAR);
      secilen = ["acik", "koyu"].includes(kayit) ? kayit : null;
    } catch {
      // Depolama kapalıysa seçim yalnızca bu sayfada geçerlidir.
    }
  }

  function uygula() {
    const tema = secilen ?? (sistem.matches ? "koyu" : "acik");
    document.documentElement.dataset.tema = tema;
    document.querySelector('meta[name="theme-color"]').content = tema === "koyu" ? "#10262d" : "#0f4a5a";
    document.dispatchEvent(new Event("tema"));
  }

  window.temaSec = (tema) => {
    secilen = tema;
    try {
      localStorage.setItem(ANAHTAR, tema);
    } catch {
      // Bkz. oku()
    }
    uygula();
  };
  sistem.addEventListener("change", uygula);
  window.addEventListener("storage", () => {
    oku();
    uygula();
  });
  oku();
  uygula();
})();
