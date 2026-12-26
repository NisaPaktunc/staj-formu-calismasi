// Ekrandaki bölümler ve alanlar. Alan adları kural motorundaki Belge ile aynıdır.
// `denetlenmez` olanlar formda vardır ama 25 kuralda geçmez; yalnızca PDF'e yazılır.

export const STAJ_TURU = "Yaz stajı, 20 gün";

export const BOLUMLER = [
  {
    ad: "Öğrenci",
    baslik: "Öğrenci bilgileri",
    alanlar: [
      { ad: "ogrenci_no", etiket: "Öğrenci numarası", tus: "numeric", maddeler: [1], ipucu: "12 hane" },
      { ad: "ogrenci_ad_soyad", etiket: "Ad soyad", maddeler: [2] },
      { ad: "tc_kimlik_no", etiket: "T.C. kimlik numarası", tus: "numeric", maddeler: [3], ipucu: "Yabancı öğrenciler 99 ile başlayan numarayı yazar" },
      { ad: "uyruk", etiket: "Uyruk", denetleyen: "tc_kimlik_no", goster: (d) => d.tc_kimlik_no?.trim().startsWith("99") },
      { ad: "dogum_tarihi", etiket: "Doğum tarihi", tur: "date", denetlenmez: true },
      { ad: "ogrenci_eposta", etiket: "E-posta", tur: "email", maddeler: [4] },
      { ad: "ogrenci_telefon", etiket: "Cep telefonu", tur: "tel", maddeler: [4] },
      { ad: "onceki_stajlar", etiket: "Daha önce kabul edilen stajlar", denetlenmez: true, istege: true, genis: true, ipucu: "Gün sayısı ve türü, örneğin: 20 gün, yaz stajı" },
    ],
  },
  {
    ad: "Staj yeri",
    baslik: "Staj yapılacak yer",
    alanlar: [
      { ad: "firma_adi", etiket: "Firma adı", maddeler: [5], genis: true },
      { ad: "faaliyet_alani", etiket: "Faaliyet alanı", maddeler: [6], genis: true },
      { ad: "firma_telefon", etiket: "Telefon", tur: "tel", maddeler: [7], ipucu: "Alan koduyla birlikte" },
      { ad: "faks", etiket: "Faks", tur: "tel", denetlenmez: true, istege: true },
      { ad: "firma_eposta", etiket: "E-posta", tur: "email", maddeler: [8], genis: true },
      { ad: "calisan_sayisi", etiket: "Çalışan sayısı", maddeler: [9] },
      { ad: "muhendis_sayisi", etiket: "Mühendis sayısı ve alanı", maddeler: [10], ipucu: "Örneğin: 2 (Bilgisayar)" },
      { ad: "yurt_disi", etiket: "Staj yurt dışında mı?", tur: "eh", maddeler: [11], genis: true, ipucu: "Evet ise SGK işlemini öğrenci kendisi yaptırır" },
    ],
  },
  {
    ad: "Tarihler",
    baslik: "Staj tarihleri",
    takvim: true,
    alanlar: [
      { ad: "cumartesi", etiket: "Cumartesi çalışılıyor mu?", tur: "eh", maddeler: [13] },
      { ad: "ucret", etiket: "Ücret alıyor musunuz?", tur: "eh", maddeler: [14] },
      { ad: "baslama_tarihi", etiket: "Başlama tarihi", tur: "date", maddeler: [12] },
      { ad: "bitis_tarihi", etiket: "Bitiş tarihi", tur: "date", maddeler: [12] },
    ],
  },
  {
    ad: "Yetkili",
    baslik: "İşveren veya yetkili",
    alanlar: [
      { ad: "yetkili_ad_soyad", etiket: "Ad soyad", maddeler: [15] },
      { ad: "yetkili_unvan", etiket: "Görev unvanı", maddeler: [16] },
      { ad: "yetkili_eposta", etiket: "E-posta", tur: "email", maddeler: [17] },
      { ad: "yetkili_telefon", etiket: "Telefon", tur: "tel", maddeler: [18], ipucu: "Firma numarası yazılıysa dahili de olur" },
    ],
  },
  { ad: "Kontrol", baslik: "Son kontrol", alanlar: [] },
];

export const ALANLAR = BOLUMLER.flatMap((b, bolum) => b.alanlar.map((a) => ({ ...a, bolum })));

// Bütün bilgiler uydurmadır; kimlik numarası yaygın test numarasıdır.
export const ORNEK = {
  ogrenci_no: "202310203045",
  ogrenci_ad_soyad: "Deneme Öğrenci",
  tc_kimlik_no: "10000000146",
  dogum_tarihi: "2005-01-01",
  ogrenci_eposta: "ogrenci@example.com",
  ogrenci_telefon: "0555 000 00 00",
  firma_adi: "Örnek Yazılım A.Ş.",
  faaliyet_alani: "Yazılım geliştirme",
  firma_telefon: "0200 000 00 00",
  firma_eposta: "bilgi@example.com",
  calisan_sayisi: "25",
  muhendis_sayisi: "4 (Bilgisayar)",
  yurt_disi: "H",
  cumartesi: "H",
  ucret: "E",
  yetkili_ad_soyad: "Örnek Yetkili",
  yetkili_unvan: "Yazılım Müdürü",
  yetkili_eposta: "yetkili@example.com",
  yetkili_telefon: "0555 000 00 01",
};
