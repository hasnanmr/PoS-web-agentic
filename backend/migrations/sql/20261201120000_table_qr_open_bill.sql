-- Table QR orders on the open bill (PRD v0.24, FR10.10, T-151).
--
-- `outlets.table_qr_mode` ("Order QR meja", O3): `pay_first` (default) keeps every table QR
-- order paid first; `open_bill` makes a dine-in table QR order wait for staff acceptance
-- (`pending_acceptance`) and then join the table's open bill. It applies only while the outlet's
-- `payment_mode` is `open_bill`; the application decides that, the column just stores the choice.
--
-- `order_status` gains `pending_acceptance`: not on a bill, not in the kitchen, stock deducted.
-- The channel_type check now allows a dine-in `web_table` order with payment_mode `open_bill`
-- (bill_id null while pending, set when staff accept). Takeaway from a table stays pay first.

create type app.table_qr_mode as enum ('pay_first', 'open_bill');

alter table app.outlets
  add column table_qr_mode app.table_qr_mode not null default 'pay_first';

alter type app.order_status add value if not exists 'pending_acceptance' after 'pending_payment';

alter table app.orders drop constraint channel_type;
alter table app.orders add constraint channel_type check (
  (channel = 'whatsapp_online' and type in ('delivery', 'pickup') and payment_mode = 'pay_first') or
  (channel = 'whatsapp_table'  and type = 'dine_in' and table_id is not null) or
  (channel = 'web_table'       and type in ('dine_in', 'takeaway') and table_id is not null
                               and payment_mode = 'pay_first' and bill_id is null) or
  (channel = 'web_table'       and type = 'dine_in' and table_id is not null
                               and payment_mode = 'open_bill') or
  (channel = 'web_online'      and type in ('delivery', 'pickup') and table_id is null
                               and payment_mode = 'pay_first' and bill_id is null) or
  (channel = 'counter'         and type in ('dine_in', 'takeaway')));
