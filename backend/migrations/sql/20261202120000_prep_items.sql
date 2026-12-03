-- T-150: prep items (bahan setengah jadi), PRD v0.23 FR4.12–FR4.14, wireframes O6b, S7b, M5b.
--
-- A stock item is either raw (bahan baku) or prep (bahan setengah jadi). A prep item has a batch
-- recipe of raw items (one level) and a yield per batch. Its stock goes up only through a
-- production, which deducts the raw items of the batch recipe in the same transaction; the only
-- other increase is a sale_reversal (cancelled order). recipe_items is unchanged: a menu or add-on
-- recipe line may point to a prep item, so order deduction and sold-out logic need no change.
--
-- New enum values cannot be used inside the transaction that adds them, so the checks below
-- compare `type::text`.

create type app.stock_item_kind as enum ('raw', 'prep');

alter table app.stock_items
  add column kind app.stock_item_kind not null default 'raw',
  -- Yield of one batch in the item's base unit; prep items only, set with the batch recipe.
  add column batch_yield numeric(14,3) check (batch_yield is null or batch_yield > 0),
  add constraint batch_yield_prep_only check (batch_yield is null or kind = 'prep');

alter type app.stock_movement_type add value if not exists 'production';
alter type app.stock_movement_type add value if not exists 'production_use';

-- Batch recipe lines: raw ingredients for one batch of a prep item -----------------------------
create table app.prep_recipe_items (
  id             uuid primary key default gen_random_uuid(),
  tenant_id      uuid not null,
  prep_item_id   uuid not null,
  stock_item_id  uuid not null,
  quantity       numeric(14,3) not null check (quantity > 0),
  unique (prep_item_id, stock_item_id),
  check (prep_item_id <> stock_item_id),
  foreign key (prep_item_id, tenant_id)  references app.stock_items (id, tenant_id) on delete cascade,
  foreign key (stock_item_id, tenant_id) references app.stock_items (id, tenant_id)
);
create index on app.prep_recipe_items (stock_item_id);

-- One level: the owner must be a prep item and every line a raw item, so there are no cycles.
create function app.prep_recipe_kinds() returns trigger
language plpgsql as $$
begin
  if (select kind::text from app.stock_items where id = new.prep_item_id) is distinct from 'prep' then
    raise exception 'prep_recipe_owner_not_prep' using errcode = 'check_violation';
  end if;
  if (select kind::text from app.stock_items where id = new.stock_item_id) is distinct from 'raw' then
    raise exception 'prep_ingredient_not_raw' using errcode = 'check_violation';
  end if;
  return new;
end $$;
create trigger kinds before insert or update on app.prep_recipe_items
  for each row execute function app.prep_recipe_kinds();

-- Productions (S7b / M5b "Simpan produksi"), append-only ----------------------------------------
create table app.production_batches (
  id              uuid primary key default gen_random_uuid(),
  tenant_id       uuid not null,
  outlet_id       uuid not null,
  prep_item_id    uuid not null,
  batches         numeric(10,3) not null check (batches > 0),
  yield_quantity  numeric(14,3) not null check (yield_quantity > 0),   -- base unit
  note            text check (note is null or length(note) <= 200),
  actor_type      app.actor_type not null,
  actor_id        uuid,
  created_at      timestamptz not null default now(),
  unique (id, outlet_id),
  foreign key (outlet_id, tenant_id)    references app.outlets (id, tenant_id),
  foreign key (prep_item_id, tenant_id) references app.stock_items (id, tenant_id),
  constraint production_actor check (actor_type in ('system', 'agent') or actor_id is not null)
);
create index on app.production_batches (outlet_id, created_at desc);
create trigger append_only before update or delete on app.production_batches
  for each row execute function app.reject_update_delete();

alter table app.stock_movements add column production_batch_id uuid;
alter table app.stock_movements
  add foreign key (production_batch_id, outlet_id) references app.production_batches (id, outlet_id);
create index on app.stock_movements (production_batch_id) where production_batch_id is not null;

alter table app.stock_movements drop constraint movement_sign;
alter table app.stock_movements add constraint movement_sign check (
  (type::text in ('sale', 'waste', 'production_use') and quantity < 0) or
  (type::text in ('sale_reversal', 'restock', 'production') and quantity > 0) or
  type::text = 'adjustment');
alter table app.stock_movements add constraint production_link check (
  (type::text in ('production', 'production_use')) = (production_batch_id is not null));

-- A prep item only goes up through a production (or a sale reversal); production adds prep
-- items only and production_use takes raw items only.
create function app.stock_movement_kind_guard() returns trigger
language plpgsql as $$
declare
  v_kind text;
begin
  select kind::text into v_kind from app.stock_items where id = new.stock_item_id;
  if new.type::text = 'production' and v_kind <> 'prep' then
    raise exception 'production_needs_prep_item' using errcode = 'check_violation';
  end if;
  if new.type::text = 'production_use' and v_kind <> 'raw' then
    raise exception 'production_use_needs_raw_item' using errcode = 'check_violation';
  end if;
  if v_kind = 'prep' and new.quantity > 0 and new.type::text not in ('production', 'sale_reversal') then
    raise exception 'prep_item_needs_production' using errcode = 'check_violation';
  end if;
  return new;
end $$;
create trigger kind_guard before insert on app.stock_movements
  for each row execute function app.stock_movement_kind_guard();

-- Prep items are never bought through a PO (FR4.10, FR4.14).
create function app.purchase_order_line_kind_guard() returns trigger
language plpgsql as $$
begin
  if new.stock_item_id is not null
     and (select kind::text from app.stock_items where id = new.stock_item_id) = 'prep' then
    raise exception 'prep_item_needs_production' using errcode = 'check_violation';
  end if;
  return new;
end $$;
create trigger kind_guard before insert on app.purchase_order_lines
  for each row execute function app.purchase_order_line_kind_guard();

-- The kind is fixed once the item has movements, recipe lines (either side) or PO lines.
create function app.stock_item_kind_lock() returns trigger
language plpgsql as $$
begin
  if new.kind is distinct from old.kind and (
       exists (select 1 from app.stock_movements where stock_item_id = old.id)
    or exists (select 1 from app.recipe_items where stock_item_id = old.id)
    or exists (select 1 from app.prep_recipe_items
               where stock_item_id = old.id or prep_item_id = old.id)
    or exists (select 1 from app.purchase_order_lines where stock_item_id = old.id)) then
    raise exception 'stock_item_kind_locked' using errcode = 'check_violation';
  end if;
  return new;
end $$;
create trigger kind_lock before update of kind on app.stock_items
  for each row execute function app.stock_item_kind_lock();

-- RLS and privileges ------------------------------------------------------------------------------
alter table app.prep_recipe_items enable row level security;
create policy tenant_scope on app.prep_recipe_items to app_backend
  using      (tenant_id = app.current_tenant())
  with check (tenant_id = app.current_tenant());

alter table app.production_batches enable row level security;
create policy outlet_scope on app.production_batches to app_backend
  using      (tenant_id = app.current_tenant() and app.can_access_outlet(outlet_id))
  with check (tenant_id = app.current_tenant() and app.can_access_outlet(outlet_id));

-- The attendance tablet (device actor) reads neither table.
create policy no_device on app.prep_recipe_items as restrictive to app_backend
  using (app.current_actor() is distinct from 'device')
  with check (app.current_actor() is distinct from 'device');
create policy no_device on app.production_batches as restrictive to app_backend
  using (app.current_actor() is distinct from 'device')
  with check (app.current_actor() is distinct from 'device');

grant select, insert, update, delete on app.prep_recipe_items to app_backend;
grant select, insert on app.production_batches to app_backend;
