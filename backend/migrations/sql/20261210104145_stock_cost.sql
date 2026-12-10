-- T-156: stock cost (harga pokok), PRD v0.27 FR4.15–FR4.18, wireframes O6c, S7, M5c (issue #128).
--
-- Each stock item has a cost per outlet: a moving average in rupiah per base unit (g, ml, pcs)
-- with at most 2 decimals (a rate, not an amount; product owner 2026-12-10). Every movement
-- stores the unit cost it used, so past figures never change. NULL means "belum ada harga".
--
-- Incoming movements with a cost update the average; outgoing movements, upward adjustments and
-- productions without a cost use the current average and leave it unchanged; a sale_reversal
-- comes back at the cost of the sales it reverses. The owner can also set a cost at any time
-- (stock_cost_changes), which replaces the average.

alter table app.outlet_stock
  add column avg_unit_cost    numeric(14,2) check (avg_unit_cost is null or avg_unit_cost >= 0),
  -- Where the current cost came from (O6c "Harga terakhir dari"): one of the two, or neither.
  add column cost_movement_id bigint,
  add column cost_change_id   uuid;

alter table app.stock_movements
  add column unit_cost           numeric(14,2) check (unit_cost is null or unit_cost >= 0),
  -- What was typed on a manual restock (S7 / M5c), per price_unit, e.g. 150000 per kg.
  add column purchase_price      numeric(14,2) check (purchase_price is null or purchase_price > 0),
  add column purchase_price_unit text check (purchase_price_unit is null
                                 or purchase_price_unit in ('g', 'kg', 'ml', 'L', 'pcs')),
  add constraint purchase_price_restock_only check (
    purchase_price is null or (type::text = 'restock' and purchase_price_unit is not null));

-- A manual restock by a person needs a purchase price (FR4.16). PO receipts carry the PO price;
-- system movements (seed) are exempt. NOT VALID: restocks recorded before this rule stay.
alter table app.stock_movements add constraint manual_restock_price check (
  type::text <> 'restock' or purchase_order_id is not null or actor_type::text <> 'user'
  or purchase_price is not null) not valid;

-- Costs set by the owner (O6c "Simpan harga"), append-only, many per item --------------------
create table app.stock_cost_changes (
  id                 uuid primary key default gen_random_uuid(),
  tenant_id          uuid not null,
  outlet_id          uuid not null,
  stock_item_id      uuid not null,
  old_unit_cost      numeric(14,2),                                   -- filled by the trigger
  new_unit_cost      numeric(14,2) not null check (new_unit_cost > 0),
  price              numeric(14,2) not null check (price > 0),        -- as typed, per price_unit
  price_unit         text not null check (price_unit in ('g', 'kg', 'ml', 'L', 'pcs')),
  on_hand_at_change  numeric(14,3),                                   -- filled by the trigger
  actor_type         app.actor_type not null,
  actor_id           uuid,
  created_at         timestamptz not null default now(),
  foreign key (outlet_id, tenant_id)     references app.outlets (id, tenant_id),
  foreign key (stock_item_id, tenant_id) references app.stock_items (id, tenant_id),
  constraint cost_change_actor check (actor_type in ('system', 'agent') or actor_id is not null)
);
create index on app.stock_cost_changes (outlet_id, stock_item_id, created_at desc);
create trigger append_only before update or delete on app.stock_cost_changes
  for each row execute function app.reject_update_delete();

-- The cost of a movement and the moving average, under the outlet_stock row lock ---------------
-- BEFORE insert, so the movement row stores the cost it used. Runs after kind_guard
-- (alphabetical); the AFTER trigger apply_movement still changes on_hand.
create function app.stock_movement_cost() returns trigger
language plpgsql security definer set search_path = '' as $$
declare
  v_on_hand numeric;
  v_avg     numeric;
  v_cost    numeric;
  v_missing boolean;
begin
  insert into app.outlet_stock (outlet_id, stock_item_id, tenant_id, on_hand)
  values (new.outlet_id, new.stock_item_id, new.tenant_id, 0)
  on conflict (outlet_id, stock_item_id) do nothing;
  select on_hand, avg_unit_cost into v_on_hand, v_avg
  from app.outlet_stock
  where outlet_id = new.outlet_id and stock_item_id = new.stock_item_id
  for update;

  if new.quantity < 0 then
    new.unit_cost := v_avg;          -- going out: valued at the current average, which stays
    return new;
  end if;

  v_cost := new.unit_cost;
  if new.type::text = 'sale_reversal' and v_cost is null and new.order_id is not null then
    -- Back at the cost of the sales it reverses (weighted); unknown if any sale had none.
    select bool_or(unit_cost is null),
           round(sum(-quantity * unit_cost) / nullif(sum(-quantity), 0), 2)
      into v_missing, v_cost
    from app.stock_movements
    where order_id = new.order_id and stock_item_id = new.stock_item_id and type::text = 'sale';
    if v_missing then
      v_cost := null;
    end if;
  end if;

  if v_cost is null then
    new.unit_cost := v_avg;          -- no cost of its own: valued at the average, which stays
    return new;
  end if;

  new.unit_cost := v_cost;
  if v_avg is null or v_on_hand <= 0 then
    v_avg := v_cost;
  else
    v_avg := round((v_on_hand * v_avg + new.quantity * v_cost) / (v_on_hand + new.quantity), 2);
  end if;
  update app.outlet_stock
     set avg_unit_cost = v_avg, cost_movement_id = new.id, cost_change_id = null
   where outlet_id = new.outlet_id and stock_item_id = new.stock_item_id;
  return new;
end $$;
create trigger stock_cost before insert on app.stock_movements
  for each row execute function app.stock_movement_cost();

-- A cost set by the owner replaces the average from now on (FR4.17).
create function app.apply_stock_cost_change() returns trigger
language plpgsql security definer set search_path = '' as $$
begin
  insert into app.outlet_stock (outlet_id, stock_item_id, tenant_id, on_hand)
  values (new.outlet_id, new.stock_item_id, new.tenant_id, 0)
  on conflict (outlet_id, stock_item_id) do nothing;
  select avg_unit_cost, on_hand into new.old_unit_cost, new.on_hand_at_change
  from app.outlet_stock
  where outlet_id = new.outlet_id and stock_item_id = new.stock_item_id
  for update;
  update app.outlet_stock
     set avg_unit_cost = new.new_unit_cost, cost_change_id = new.id, cost_movement_id = null
   where outlet_id = new.outlet_id and stock_item_id = new.stock_item_id;
  return new;
end $$;
create trigger apply_change before insert on app.stock_cost_changes
  for each row execute function app.apply_stock_cost_change();

-- RLS and privileges: costs set by hand are owner-only, reading included -----------------------
alter table app.stock_cost_changes enable row level security;
create policy outlet_scope on app.stock_cost_changes to app_backend
  using      (tenant_id = app.current_tenant() and app.can_access_outlet(outlet_id))
  with check (tenant_id = app.current_tenant() and app.can_access_outlet(outlet_id));
create policy owner_only on app.stock_cost_changes as restrictive to app_backend
  using      (app.is_owner())
  with check (app.is_owner());
create policy no_device on app.stock_cost_changes as restrictive to app_backend
  using (app.current_actor() is distinct from 'device')
  with check (app.current_actor() is distinct from 'device');

grant select, insert on app.stock_cost_changes to app_backend;
