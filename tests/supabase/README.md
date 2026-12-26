# Supabase testleri

`compose.yml`, Supabase'in Postgres ve Storage sunucularını bilgisayarda çalıştırır. Hesap gerekmez.

```
docker compose -f tests/supabase/compose.yml up -d --wait
export EK1_TEST_POSTGRES=postgres://postgres:yerel@127.0.0.1:54322/postgres
export EK1_TEST_STORAGE=http://127.0.0.1:55000
export EK1_TEST_ANAHTAR=$(python tests/supabase/anahtar.py)
pytest
```

Bu ayarlar yoksa Supabase testleri atlanır, diğerleri çalışır. Testler hedefteki bütün kayıtları sildiği için yalnızca `127.0.0.1` ve `localhost` adreslerini kabul eder. Buradaki şifre ve anahtar yalnızca bu yerel kopya içindir.
