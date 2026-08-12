-- Bucket público exclusivo para imágenes no sensibles del catálogo.
insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('productos', 'productos', true, 2097152, array['image/jpeg', 'image/png', 'image/webp'])
on conflict (id) do update set
  public = excluded.public,
  file_size_limit = excluded.file_size_limit,
  allowed_mime_types = excluded.allowed_mime_types;

drop policy if exists "Lectura pública de imágenes de productos" on storage.objects;

-- Un bucket marcado como público ya permite servir cada archivo mediante su
-- URL pública. No se crea una política SELECT para public/anon, evitando que
-- la API de Storage permita enumerar los objetos. Las escrituras y listados
-- administrativos se realizan exclusivamente desde Flask con service_role.
