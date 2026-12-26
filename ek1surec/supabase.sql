-- Supabase veritabanının kurulumu. Yeniden çalıştırmak güvenlidir, kayıtları silmez.
-- `flask yayin-kur` komutu çalıştırır.
--
-- Tablolar `ek1` şemasındadır. Supabase'in dışarı açtığı API yalnızca `public` şemasını
-- görür; kayıtlara yalnızca uygulamanın sunucusu ulaşır.

create schema if not exists ek1;
revoke all on schema ek1 from public;

create table if not exists ek1.kullanici (
  id uuid primary key, ad text not null unique, gorunen_ad text not null,
  rol text not null check (rol in ('ogrenci', 'komisyon')), sifre_ozeti text
);
create table if not exists ek1.belge (
  id uuid primary key, sahip_id uuid not null references ek1.kullanici(id),
  durum text not null, degerler jsonb not null, guncelleme timestamptz not null
);
create table if not exists ek1.yukleme (
  sira bigint generated always as identity primary key, id uuid not null unique,
  belge_id uuid not null references ek1.belge(id) on delete cascade,
  zaman timestamptz not null, onay_tarihi text not null,
  degerler jsonb not null, on_denetim jsonb not null
);
-- Sonradan eklendi; var olan kayıtlarda boş kalır.
alter table ek1.yukleme add column if not exists izler jsonb not null default '{}';
alter table ek1.yukleme add column if not exists okuma jsonb;
create table if not exists ek1.karar (
  sira bigint generated always as identity primary key, id uuid not null unique,
  belge_id uuid not null references ek1.belge(id) on delete cascade,
  yukleme_id uuid not null references ek1.yukleme(id) on delete cascade,
  uye_id uuid not null references ek1.kullanici(id),
  onaylandi boolean not null, maddeler jsonb not null, isyeri_uygun boolean not null,
  aciklama text not null, zaman timestamptz not null
);
create table if not exists ek1.giris_denemesi (
  ad text not null, zaman timestamptz not null default now()
);
alter table ek1.giris_denemesi add column if not exists kaynak text not null default '';
create index if not exists belge_sahip on ek1.belge (sahip_id);
create index if not exists yukleme_belge on ek1.yukleme (belge_id);
create index if not exists karar_belge on ek1.karar (belge_id);
create index if not exists giris_denemesi_ad on ek1.giris_denemesi (ad, zaman);

-- Görme yetkisi: uygulama, kayıtları okurken bu role geçer ve kimin adına okuduğunu
-- `ek1.kullanici` ayarına yazar. Aşağıdaki kurallar yetkisiz satırları hiç vermez.
do $$ begin
  if not exists (select from pg_roles where rolname = 'ek1_okur') then
    create role ek1_okur nologin;
  end if;
  execute format('grant ek1_okur to %I', current_user);
end $$;

create or replace function ek1.ben() returns uuid language sql stable
  as $$ select nullif(current_setting('ek1.kullanici', true), '')::uuid $$;

-- Kuralların birbirini sonsuza dek çağırmaması için tablo sahibinin yetkisiyle çalışır.
create or replace function ek1.gorebilir(aranan uuid) returns boolean
  language sql stable security definer set search_path = ''
  as $$
    select exists (
      select from ek1.belge b join ek1.kullanici k on k.id = ek1.ben()
      where b.id = aranan and case k.rol
        when 'ogrenci' then b.sahip_id = k.id
        when 'komisyon' then exists (select from ek1.yukleme y where y.belge_id = b.id)
        else false
      end
    )
  $$;
revoke all on function ek1.ben(), ek1.gorebilir(uuid) from public;

alter table ek1.kullanici enable row level security;
alter table ek1.belge enable row level security;
alter table ek1.yukleme enable row level security;
alter table ek1.karar enable row level security;
alter table ek1.giris_denemesi enable row level security;

drop policy if exists okur on ek1.kullanici;
drop policy if exists okur on ek1.belge;
drop policy if exists okur on ek1.yukleme;
drop policy if exists okur on ek1.karar;
-- Kararın yanında üyenin adı görünür; şifre özeti hiçbir okuyana açık değildir.
create policy okur on ek1.kullanici for select to ek1_okur using (id = ek1.ben() or rol = 'komisyon');
create policy okur on ek1.belge for select to ek1_okur using (ek1.gorebilir(id));
create policy okur on ek1.yukleme for select to ek1_okur using (ek1.gorebilir(belge_id));
create policy okur on ek1.karar for select to ek1_okur using (ek1.gorebilir(belge_id));

grant usage on schema ek1 to ek1_okur;
grant execute on function ek1.ben(), ek1.gorebilir(uuid) to ek1_okur;
grant select (id, ad, gorunen_ad, rol) on ek1.kullanici to ek1_okur;
grant select on ek1.belge, ek1.yukleme, ek1.karar to ek1_okur;
