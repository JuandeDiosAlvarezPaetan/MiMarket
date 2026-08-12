-- Datos base sin credenciales. Es seguro ejecutar este archivo varias veces.
insert into public.categorias(nombre, descripcion) values
 ('Bebidas', 'Bebidas frías y calientes'), ('Abarrotes', 'Productos de despensa'),
 ('Lácteos', 'Leche y derivados'), ('Snacks', 'Dulces y bocadillos'),
 ('Limpieza', 'Productos para limpieza'), ('Higiene personal', 'Cuidado e higiene personal')
on conflict (nombre) do nothing;

