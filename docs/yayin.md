# Vercel ve Supabase'de yayınlama

Her şey ücretsiz planlarla yapılır. Bir adım kart isterse eklemeyin, orada durun.

## İlk kurulum

1. Vercel'de **Add New → Project** ile bu depoyu seçin. **Deploy**'a basmadan önce **Environment Variables** bölümüne üç şifre yazın. Her biri en az 10 karakter olsun, başka yerde kullandığınız bir şifre olmasın:

   | Ad | Hangi hesap |
   |---|---|
   | `EK1_SIFRE_OGRENCI` | `ogrenci` |
   | `EK1_SIFRE_KOMISYON1` | `komisyon1` |
   | `EK1_SIFRE_KOMISYON2` | `komisyon2` |

2. **Deploy**'a basın. Supabase henüz bağlı olmadığından yalnızca form denemesi açılır.
3. Projenin **Storage** sekmesinden Supabase'i ekleyin: ücretsiz plan, bölge **Frankfurt (eu-central-1)**. Bağlantı ayarlarını Vercel kendisi yazar; ad öneki (prefix) istenirse boş bırakın.
4. **Deployments** sekmesinde son yayının menüsünden **Redeploy** deyin. Bu yayın tabloları, dosya alanını, hesapları ve örnek belgeleri kurar.

Şifreler yalnızca Vercel ayarlarında durur; sohbete ya da depoya yazılmaz. Değiştirmek için ayarı değiştirip yeniden yayınlayın.

## Yapay zekâ okumasını açma

1. [Google AI Studio](https://aistudio.google.com/apikey)'da ücretsiz anahtar oluşturun. Faturalandırma hesabı bağlamayın; kart istenirse durun.
2. Vercel'de **Settings → Environment Variables** bölümüne `GEMINI_API_KEY` adıyla ekleyin. Sohbete ya da depoya yazmayın.
3. **Deployments** sekmesinden **Redeploy** deyin; ayar ancak yeni yayında geçerli olur.

Kapatmak için ayarı silip yeniden yayınlayın. Gerçek modelin okuma doğruluğu henüz ölçülmedi.

## Nasıl çalışır?

- Vercel her yayında `flask yayin-kur` komutunu çalıştırır (`pyproject.toml`). Komut yeniden çalışabilir, var olan belgeleri silmez. Dal ve pull request yayınlarında veritabanına dokunmaz, ama o yayınlar da aynı veritabanını kullanır.
- Uygulama şu ayarları okur: `POSTGRES_URL`, `SUPABASE_URL`, `SUPABASE_SECRET_KEY`. Üçünü de Supabase bağlantısı yazar. Biri yoksa Vercel'de yalnızca `/deneme` açılır.
- Tablolar `ek1` şemasındadır, Supabase'in dışarı açtığı API'den görünmez. Kimin hangi belgeyi görebileceği `ek1surec/supabase.sql` içindeki satır güvenliği kurallarıyla belirlenir. Kayıt değiştirme yetkisini uygulama denetler.
- İmzalı PDF tarayıcıdan doğrudan Supabase'deki özel alana gider, çünkü Vercel 4,5 MB'tan büyük isteği kabul etmez. Sunucu dosyayı oradan alıp denetler ve kalıcı yerine yazar. İndirme adresi 60 saniye geçerlidir.
- 15 dakikada aynı yerden aynı hesaba en çok 10, her yerden aynı hesaba en çok 100 şifre denenebilir. Şifre değiştirilip yeniden yayınlanınca o hesabın açık oturumları kapanır.

## Sunumdan bir gün önce

- Ücretsiz Supabase projesi bir hafta kullanılmazsa durur. Siteye girip bir belge açın; açılmıyorsa Supabase panelinden projeyi yeniden başlatın.
- Komisyon panelindeki sıfırlama düğmesiyle örnek belgeleri yenileyin.

## Neler denendi, neler denenmedi?

Denendi (25.12.2026, uydurma verilerle):

- Supabase'in yayımladığı Postgres 17 ve Storage kopyalarıyla bütün akış testleri, görme kuralları ve işlem kipinde bir bağlantı havuzu (PgBouncer)
- Tarayıcıda giriş, büyük dosyanın reddi, doğrudan yükleme, inceleme ve indirme
- `vercel build` ile paketleme; oluşan Python 3.12 ortamında kurulum komutu ve giriş

Buradan denenemez, yalnızca yayındaki sitede görülür:

- Vercel'deki gerçek yayın ve Supabase bağlantısının yazdığı ayarlar
- Supabase'in kendi bağlantı havuzu (Supavisor) ve API ağ geçidi. Yeni tür gizli anahtar (`sb_secret_...`) burada küçük bir taklitle denendi.
- Vercel ile Supabase arasındaki gerçek hız
