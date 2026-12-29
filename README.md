# Staj formu denetim sistemi

Öğrencinin yaz stajı kabul formunu doldurduğu, imzalı belgeyi yüklediği ve staj komisyonunun belgeyi inceleyip karar verdiği bir web sitesi. Sistem her belgeyi 25 maddeye göre denetleyip gerekçeli bir ön karar hazırlar. Son kararı her zaman komisyon verir.

> **Bu proje bir ders ödevidir.** Hiçbir kurumun resmî sistemi değildir ve resmî işlemde kullanılamaz.
>
> - Depoda gerçek öğrenci, firma, imza, kaşe ya da belge yoktur. Kişiler, firmalar ve belgeler uydurmadır.
> - Form, belge numarası, öğrenci numarası düzeni, staj dönemleri ve başvuru günleri de bu proje için hazırlanmış örneklerdir.
> - Çalıştırırsanız siz de gerçek bilgi ya da belge girmeyin.

| Öğrencinin ana sayfası | Komisyonun inceleme ekranı |
|---|---|
| ![Öğrencinin ana sayfası: sıradaki iş, belge yükleme ve staj takvimi](docs/ekran/ogrenci.png) | ![İnceleme ekranı: solda yüklenen belge, sağda maddeler ve ön kararlar](docs/ekran/komisyon.png) |

## Neler yapıyor?

**Öğrenci**

- Formu bölüm bölüm doldurur, hataları yazarken görür.
- Staj takviminde iş günlerini, tatilleri ve son yükleme gününü görür.
- Doldurulmuş PDF'i indirir, imzalatıp kaşeletir ve taranmış halini yükler.
- Belgesinin durumunu izler, karar verilince denetim raporunu indirir.

**Komisyon**

- Gelen belgeleri listeler; belgeyi ve maddelerin ön kararlarını yan yana inceler.
- Belgeyi onaylar ya da açıklama yazarak düzeltme ister.
- En sık yapılan hataları ve ön kararlarla ne kadar uyuştuğunu istatistik sayfasında görür.

**Sistem**

- Kimlik numarası, telefon, tarih ve iş günü gibi bilgileri kodla denetler.
- Belge hiç basılmadan yüklenmişse ya da üzerine sonradan resim eklenmişse komisyonu uyarır.
- İstenirse yapay zekâyla belgedeki yazıları okur ve sistemdeki kayıtla karşılaştırır. Okumanın doğruluğu gerçek bir modelle henüz ölçülmedi.

Python, Flask ve düz JavaScript ile yazıldı. Kod, Claude Code yardımıyla geliştirildi.

## Klasörler

| Klasör | İş |
|---|---|
| `ek1denetim` | Kural motoru |
| `ek1pdf` | Boş şablonu dolduran kod ve şablon |
| `ek1surec` | Belgenin durumları, ön denetim, kayıtların saklanması, örnek belgeler |
| `ek1web` | Ekranlar ve servis |

## Çalıştırma

Python 3.12 ya da üstü gerekir.

```
pip install -e .
flask kur
flask run
```

`flask kur` üç deneme hesabı (`ogrenci`, `komisyon1`, `komisyon2`) ve örnek belgeler kurar. Şifreler rastgele üretilir ve **yalnızca o anda ekrana yazılır**. Komut yeniden çalışırsa belgeler sıfırlanır, şifreler değişmez. Şifreleri baştan almak için `veri/` klasörünü silip komutu yeniden çalıştırın.

Sonra http://127.0.0.1:5000 açılır. Kayıtlar `veri/` klasöründe durur ve GitHub'a gitmez. Yalnızca uydurma belge kullanın.

## Akış

Taslak → İmza bekliyor → Yüklendi → Komisyonda → Onaylandı ya da Düzeltme istendi

- PDF indirilince belge imza bekler. Bilgiler sonradan değişirse eski çıktı geçersizdir, belge taslağa döner.
- Komisyon üyesi belgeyi açana kadar öğrenci dosyayı değiştirebilir.
- Onay için 25 maddenin hepsi "doğru" ve işyeri uygun olmalı. Düzeltme istemek için açıklama gerekir.
- İki üyeden hangisi önce karar verirse o geçerlidir.
- **Yapay zekâ okuması:** `GEMINI_API_KEY` tanımlıysa belge yüklenince okunur, kurallar belgede yazanlara uygulanır ve bunlar kayıtla karşılaştırılır. Model yalnızca gördüğünü yazar; 9, 10, 19, 20 ve 22 dışında kararı kod verir. Kaşe ve imza ön kararları toplu onaylanmaz.
- Anahtar yoksa, kota dolduysa ya da yanıt bozuksa belge yine komisyona gider. Ön karar kayda göre verilir; belge türü, kaşe, imza ve başlık kutusu "ön karar yok" görünür. Komisyon belgeyi açınca okuma yeniden denenir.
- Yüklenen dosya taranmamışsa, yani yazıları hâlâ metinse komisyon ve öğrenci uyarılır. Bu durumda imza kutuları boşsa 19, 20, 21 ve 22 "yanlış" olur, hücreler kayıtla karşılaştırılır.
- İmza ya da kaşe kutusunun üzerine PDF'e ayrıca eklenmiş resim ve çizimler komisyona not olarak gösterilir. Aynı görüntü başka belgede de varsa bu da yazar. Karar değiştirmezler.
- Bilgiler değiştikten sonra eski dosya, düzeltme istendikten sonra aynı dosya yeniden yüklenemez. Yalnızca onay tarihi yanlış bildirildiyse aynı dosya kabul edilir.
- Komisyon şu durumlarda ayrıca uyarılır: öğrencinin tarihleri çakışan başka belgesi var, belge başvuruların son gününden sonra yüklenmiş, aynı dosya başka belgede de var.
- Karar verilince öğrenci ve komisyon denetim raporunu PDF olarak indirebilir (`ek1surec/rapor.py`). Raporda kimlik numarası, telefon ve e-posta yoktur.
- Kurallar sayfası (`ek1web/static/kurallar.html`) maddeleri kısaca anlatır. Kural ya da ayar değişirse sayfa da elle güncellenir; test, sayfadaki sabit değerleri kodla karşılaştırır.
- "Ön karara katıl" düğmesi, sistemin emin olmadığı kararları kapsamaz.

## Görünüm

Renkler `ek1web/static/stil.css` başındaki değişkenlerdedir; koyu tema aynı adları `data-tema="koyu"` altında yeniden tanımlar. Yeni bir renk iki temaya da eklenir. Temayı `tema.js` seçer ve stil dosyasından önce yüklenir. Üst çubuk, menü, sayfa başlığı ve alt bilgi `ortak.js` içindeki `kabuk` işlevindedir. Çizim ve süs simgesi kullanılmaz. Girişteki ve ana sayfadaki form resmi, `kagit.js` önizlemesidir; ana sayfada öğrencinin kendi bilgilerini gösterir. Önizlenen kâğıt her temada beyaz kalır.

## Vercel ve Supabase

Yayın adımları, nasıl çalıştığı ve neyin henüz denenmediği [docs/yayin.md](docs/yayin.md) dosyasındadır. Kayıtlar yerelde `YerelDepo`, Vercel'de `SupabaseDepo` ile saklanır; ikisi de `ek1surec/depo.py` içindeki `Depo` arayüzüne uyar.

## Güvenlik

- Giriş sınırı: 15 dakikada aynı yerden aynı hesaba 10, her yerden aynı hesaba 100 deneme. Adresin kendisi değil özeti saklanır. Yerelde sınır yoktur.
- Oturum 12 saat sonra ya da şifre değişince kapanır. Çıkış yalnızca o tarayıcıdaki çerezi siler.
- Yüklenen PDF açılmadan önce ölçülür; açılınca çok büyüyen dosya reddedilir.
- Yetkiyi sunucu denetler, okumalarda veritabanının satır güvenliği de uygulanır. Dosya alanı dışarıya kapalıdır.
- Bu önlemler gösterim içindir. Gerçek belgeyle kullanmadan önce ayrı bir güvenlik ve KVKK incelemesi gerekir.

## Belge okuma

`ek1surec/okuma.py` sayfanın resmini modele gönderir; `on_denetim.py` yanıttan kararları çıkarır. Model `EK1_MODEL` ile değişir, varsayılanı `gemini-3.5-flash-lite`. Başka bir okuyucu (örneğin kurum içi model) için sayfa resmini alıp `SEMA` biçiminde sözlük döndüren bir işlev `uygulama_kur(..., okuyucu=...)` ile verilir.

Ücretsiz Gemini'ye giden içeriği Google kullanabilir. **Yalnızca uydurma belge gönderilir**; yükleme alanında da bu yazar. Testler `tests/sahte_model.py` içindeki taklidi kullanır, bu yüzden okuma başarısını ölçmezler.

## Doldurulmuş PDF

`ek1pdf`, `sablon_ciz.py` ile çizilmiş örnek formun (ORN.FR.0001) üzerine yazar. İmza, kaşe ve onay yerleri boş kalır. Her PDF'te "ÖRNEK" yazar; gerçek kullanımda `pdf_uret(..., ornek=False)` ile kaldırılır.

Başka bir form kullanmak için:

1. PDF'i `ek1pdf/sablonlar/` klasörüne koyun.
2. Aynı adla bir JSON yazın: hücrelerin yerleri, boş kalacak yerler, tanınma yazıları.
3. `ek1pdf/__init__.py` içindeki `ETKIN_SABLON` değerini değiştirip testleri çalıştırın.

Uzun değerler küçültülür, gerekirse satırlara bölünür. Yine sığmayan değer kırpılmaz, öğrenciye hangi alan olduğu söylenir.

## Kural motoru

EK-1 yaz stajı kabul formunun (ORN.FR.0001) kodla karar verilen 18 maddesini denetler: 1-8, 11-18, 21, 26.
Yoruma açık noktalardaki seçimler `ek1denetim/ayarlar.py` dosyasındadır.
0, 9, 10 ve 25'e model, 19, 20 ve 22'ye model ve PDF incelemesi karar verir (`ek1surec/on_denetim.py`).

Python 3.12 ve üstü gerekir. Motorun kendisi başka paket kullanmaz, ekran için Flask kurulur.

### Kullanım

```python
from ek1denetim import Asama, Belge, denetle

belge = Belge.sozlukten({"ogrenci_no": "202310203045", "yukleme_tarihi": "2026-07-02"})

for s in denetle(belge, Asama.BELGE):
    print(s.madde, s.karar.value, s.gerekce)
```

- `Asama.GIRIS`: öğrenci formu doldururken. Madde 21 yoktur, 9 ve 10 basit bir ön kontroldür. 7, 8, 17 ve 18 boşsa sonuç "bekliyor" olur, çünkü bilgi kaşede yazabilir.
- `Asama.BELGE`: imzalı belge yüklenince. Her madde "doğru" ya da "yanlış" olur. `emin=False` olan karara komisyon özellikle bakmalıdır.
- Değerler formda göründüğü gibi verilir. Tarih seçici ISO biçimi (2026-08-03) üretirse önce 03.08.2026 biçimine çevrilmelidir.
- Alanın içine basılmış kaşenin yazısı o alanın değeridir. Bölümdeki diğer kaşeler `firma_kasesi` ve `yetkili_kasesi` ile verilir.
- Takvimde `onerilen_bitis`, `son_yukleme_gunu` ve `staj_donemi` öğrenci ekranı için hazırdır.

## Testler

```
pip install -e ".[test]"
pytest
```

Supabase testleri ayrı bir kurulum ister: [tests/supabase](tests/supabase/README.md). Yoksa atlanırlar.

Testlerdeki bütün bilgiler uydurmadır. Gerçek belge ya da kişisel bilgi eklenmez.

## Dosyalar

| Dosya | İçerik |
|---|---|
| `ayarlar.py` | Komisyon kararıyla değişebilecek bütün seçimler |
| `takvim.json` | Bütünleme ve güz tarihleri, tatiller |
| `bicimler.py` | Ortak tanımlar: boş değer, E/H, tarih, e-posta, telefon |
| `kurallar.py` | Maddeler |
| `takvim.py` | İş günü ve staj dönemi hesabı |

`takvim.json` içindeki staj dönemleri uydurmadır, bayramlar gerçektir. Kendi kurumunuzda kullanacaksanız dönemleri, `ayarlar.py` içindeki başvuru günlerini ve `kurallar.py` içindeki bölüm kodunu değiştirin.
