begin;

-- Fija el search_path para impedir resolución de objetos desde esquemas
-- manipulables durante la ejecución de funciones auxiliares.
create or replace function public.set_updated_at()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
  new.updated_at = now();
  return new;
end;
$$;

create or replace function public.proteger_logs()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
  raise exception 'Los logs son inmutables';
end;
$$;

-- El bucket sigue siendo público para servir imágenes por URL, pero se quita
-- la política SELECT que permitía enumerar todos sus objetos mediante la API.
drop policy if exists "Lectura pública de imágenes de productos" on storage.objects;

commit;
