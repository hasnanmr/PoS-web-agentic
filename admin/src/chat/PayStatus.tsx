// C6 payment (static QRIS, exact total, deadline, "Saya sudah bayar", cancel) and C7 live
// status + Pesanan Saya. Canvas rules: the status refreshes by itself (≤ 10 s, polled every 5 s)
// while the chat is open; nothing is sent outside the chat; a rejected payment shows the reason;
// the customer can cancel only until "Saya sudah bayar".
// C7b / C7c (PRD v0.24): a table QR order on the open bill has no payment step. It waits for staff
// ("Menunggu staf menerima pesananmu…", Batalkan until accepted), then joins the table's bill; the
// phone can read that bill (BillCard: items, PB1, total, paid, left; pay at the counter).
import { useState } from 'react'
import { formatRupiah, formatTime } from '../lib/format'
import { isActive, statusWord } from './status'
import type { OrderOverview, OrderStatus, TableBill } from './types'
import { Action, Bubble, TextLink } from './ui'

const FULFILLMENT_WORD: Record<OrderStatus['fulfillment'], string> = {
  dine_in: 'dine-in', takeaway: 'takeaway', pickup: 'pickup', delivery: 'delivery',
}

// C6 ----------------------------------------------------------------------------------------------

export function PayCard({ order, qrisUrl, busy, error, onClaim, onCancel }: {
  order: OrderStatus; qrisUrl: string | null; busy: boolean; error: string | null
  onClaim: () => void; onCancel: () => void
}) {
  const count = order.items.reduce((s, i) => s + i.quantity, 0)
  const minutes = Math.max(1, Math.round((new Date(order.pay_by).getTime() - new Date(order.created_at).getTime()) / 60000))
  return (
    <div className="max-w-[92%] space-y-2">
      <Bubble tone="success">✓ Pesanan {order.order_no} dibuat · {count} item · {FULFILLMENT_WORD[order.fulfillment]}</Bubble>
      <Bubble>
        <div className="text-center">
          <p className="text-[12px] text-text-muted">Total bayar (tepat)</p>
          <p className="text-[22px] font-bold">{formatRupiah(order.total)}</p>
          {qrisUrl ? (
            <img src={qrisUrl} alt="QRIS outlet" className="mx-auto my-2 w-48 rounded border border-border" />
          ) : (
            <div className="mx-auto my-2 flex h-48 w-48 items-center justify-center rounded border border-border bg-page text-[11px] text-text-muted">
              Memuat QRIS…
            </div>
          )}
        </div>
        <p className="text-[12px]">1. Scan dengan e-wallet / m-banking  2. Bayar tepat {formatRupiah(order.total)}  3. Tekan &quot;Saya sudah bayar&quot;</p>
        <p className="mt-2 rounded-lg bg-warning-soft px-2 py-1.5 text-[12px] text-warning">
          ⏱ Bayar sebelum {formatTime(order.pay_by, order.timezone)} ({minutes} menit). Lewat dari itu pesanan batal otomatis.
        </p>
        <Action tone="action" className="mt-2" disabled={busy} onClick={onClaim}>Saya sudah bayar</Action>
        <p className="mt-2 text-center">
          {qrisUrl && <a href={qrisUrl} download="qris.png" className="text-[12px] font-semibold text-primary">↓ Simpan gambar QRIS</a>}
          {qrisUrl && <span className="text-text-muted">  ·  </span>}
          <TextLink disabled={busy} onClick={onCancel}>Batalkan pesanan</TextLink>
        </p>
      </Bubble>
      {error && <Bubble tone="danger">{error}</Bubble>}
    </div>
  )
}

// C7 ----------------------------------------------------------------------------------------------

function timeline(order: OrderStatus): { label: string; at: string | null; state: 'done' | 'now' | 'next' }[] {
  const at = (status: string) => order.events.find((e) => e.status === status)?.at ?? null
  if (order.flow === 'open_bill') {
    return mark([
      { label: 'Pesanan dikirim', at: order.created_at },
      { label: 'Diterima staf · masuk bill', at: order.accepted_at ?? null },
      { label: 'Sedang disiapkan', at: at('preparing') },
      { label: 'Siap diantar ke meja', at: at('ready') },
      { label: 'Diantar · bayar di kasir saat selesai', at: at('served') },
      { label: 'Selesai', at: at('completed') },
    ])
  }
  const steps: { key: string; label: string; at: string | null }[] = [
    { key: 'pending_payment', label: 'Pesanan dibuat', at: order.created_at },
  ]
  if (order.claimed_at) steps.push({ key: 'claimed', label: 'Kamu bilang sudah bayar', at: order.claimed_at })
  steps.push({ key: 'confirmed', label: 'Pembayaran dikonfirmasi staf', at: at('confirmed') })
  steps.push({ key: 'preparing', label: 'Sedang disiapkan', at: at('preparing') })
  if (order.fulfillment === 'delivery') steps.push({ key: 'out_for_delivery', label: 'Dalam pengantaran', at: at('out_for_delivery') })
  else steps.push({ key: 'ready', label: order.fulfillment === 'dine_in' ? 'Siap diantar ke meja' : 'Siap diambil', at: at('ready') })
  steps.push({ key: 'completed', label: 'Selesai', at: at('completed') })
  return mark(steps)
}

function mark(steps: { label: string; at: string | null }[]): { label: string; at: string | null; state: 'done' | 'now' | 'next' }[] {
  const reached = steps.map((s) => s.at !== null)
  const lastDone = reached.lastIndexOf(true)
  return steps.map((s, i) => ({
    label: s.label,
    at: s.at,
    state: i <= lastDone ? 'done' : i === lastDone + 1 ? 'now' : 'next',
  }))
}

export function StatusCard({ order, link, tableName, busy = false, onCancel }: {
  order: OrderStatus; link: string; tableName?: string | null; busy?: boolean; onCancel?: () => void
}) {
  const openBill = order.flow === 'open_bill'
  const [copied, setCopied] = useState(false)
  const count = order.items.reduce((s, i) => s + i.quantity, 0)
  const fulfillment = { dine_in: 'Dine-in', takeaway: 'Takeaway', pickup: 'Pickup', delivery: 'Delivery' }[order.fulfillment]
  async function copy() {
    try {
      await navigator.clipboard.writeText(link)
      setCopied(true)
    } catch {
      setCopied(false)
    }
  }
  if (order.status === 'cancelled') {
    return (
      <Bubble tone="danger">
        {openBill && order.reject_reason ? (
          <p>
            Maaf, pesanan {order.order_no} tidak bisa kami terima (alasan staf: &quot;{order.reject_reason}&quot;).
            Kalau kamu memang di {tableName ?? 'meja ini'}, panggil staf ya.
          </p>
        ) : openBill && order.cancel_reason?.startsWith('Batal otomatis') ? (
          <p>Pesanan {order.order_no} batal otomatis karena belum diterima staf. Coba panggil staf atau pesan lagi ya.</p>
        ) : order.reject_reason ? (
          <>
            <p>
              Maaf, pembayaranmu belum kami temukan, jadi pesanan {order.order_no} kami batalkan. Kalau kamu sudah transfer,
              hubungi outlet ya, nanti dibantu cek.
            </p>
            <p className="mt-1 text-[12px]">Catatan dari staf: {order.reject_reason}</p>
          </>
        ) : order.cancel_reason?.startsWith('Batal otomatis') ? (
          <p>Pesanan {order.order_no} batal otomatis karena belum dibayar sampai batas waktu. Kalau masih mau, pesan lagi ya.</p>
        ) : (
          <p>Pesanan {order.order_no} sudah dibatalkan.</p>
        )}
      </Bubble>
    )
  }
  return (
    <Bubble>
      <div className="flex items-center justify-between">
        <p className="font-semibold">Pesanan {order.order_no}</p>
        {isActive(order) && <span className="rounded-full bg-teal-soft px-2 py-0.5 text-[11px] font-semibold text-teal">● Live</span>}
      </div>
      <p className="text-[11px] text-text-muted">
        {openBill
          ? `Makan di sini${tableName ? ` · ${tableName}` : ''} · ${count} item · ${formatRupiah(order.subtotal)} · masuk bill`
          : `${fulfillment} · ${count} item · ${formatRupiah(order.total)} · QRIS`}
      </p>
      <ol className="mt-2 space-y-1 text-[12px]" aria-label="Status pesanan">
        {timeline(order).map((s) => (
          <li key={s.label} className={`flex gap-2 ${s.state === 'next' ? 'text-text-muted' : ''}`}>
            <span className="w-14 shrink-0">
              {s.state === 'done' ? `✓ ${s.at ? formatTime(s.at, order.timezone) : ''}` : s.state === 'now' ? '●' : '○'}
            </span>
            <span className={s.state === 'now' ? 'font-semibold' : ''}>{s.label}</span>
          </li>
        ))}
      </ol>
      {openBill && order.status === 'pending_acceptance' && (
        <p className="mt-2 rounded-lg bg-warning-soft px-2 py-1.5 text-[12px] text-warning">
          ⏳ Menunggu staf menerima pesananmu… Setelah diterima, pesanan masuk bill meja dan langsung disiapkan.
          {onCancel && (
            <>
              {' '}
              <TextLink className="text-[12px]" disabled={busy} onClick={onCancel}>Batalkan pesanan</TextLink>
            </>
          )}
        </p>
      )}
      <p className="mt-2 rounded-lg bg-page px-2 py-1.5 text-[11px] text-primary">
        🔗 Simpan link pesanan — untuk buka lagi kalau data browser terhapus.{' '}
        <TextLink className="text-[11px]" onClick={copy}>{copied ? 'Link tersalin ✓' : 'Salin link'}</TextLink>
      </p>
    </Bubble>
  )
}

export function MyOrders({ orders, timezone, onOpen }: {
  orders: OrderOverview[]; timezone: string; onOpen: (id: string) => void
}) {
  return (
    <Bubble>
      <p className="mb-1 font-semibold">🧾 Pesanan Saya (dari HP ini)</p>
      {orders.length === 0 ? (
        <p className="text-[12px] text-text-muted">Belum ada pesanan dari HP ini.</p>
      ) : (
        <ul className="space-y-1">
          {orders.map((o) => (
            <li key={o.order_id}>
              <TextLink className="text-left" onClick={() => onOpen(o.order_id)}>
                {o.order_no} · {FULFILLMENT_WORD[o.fulfillment]} · {statusWord(o.status, o.payment_status, o.flow)}
                {o.status === 'completed' ? ` ${formatTime(o.created_at, timezone)}` : ''}  ›
              </TextLink>
            </li>
          ))}
        </ul>
      )}
    </Bubble>
  )
}

// C7c -----------------------------------------------------------------------------------------------

/** The table's open bill (PRD v0.24): every item on it (counter and QR), PB1 once, paid and left. */
export function BillCard({ bill, tableName, waiting }: {
  bill: TableBill; tableName: string | null; waiting: OrderOverview[]
}) {
  if (bill.status === 'closed') {
    return (
      <Bubble tone="success">
        ✅ Bill {tableName ?? 'meja'} sudah lunas. Terima kasih sudah mampir!
      </Bubble>
    )
  }
  const tz = bill.timezone ?? 'Asia/Jakarta'
  return (
    <Bubble>
      <div className="flex items-center justify-between">
        <p className="font-semibold">🧾 Bill {tableName ?? 'meja'}</p>
        <span className="rounded-full bg-teal-soft px-2 py-0.5 text-[11px] font-semibold text-teal">● Buka</span>
      </div>
      <p className="text-[11px] text-text-muted">
        {bill.opened_at ? `Dibuka ${formatTime(bill.opened_at, tz)} · ` : ''}{bill.order_count ?? 0} pesanan · dari kasir &amp; QR meja ini
      </p>
      <ul className="mt-2 space-y-0.5 text-[12px]" aria-label="Isi bill meja">
        {bill.items.map((i, idx) => (
          <li key={idx} className="flex justify-between gap-2">
            <span>{i.quantity}× {i.name}{i.addons.length ? ` + ${i.addons.join(', ')}` : ''}</span>
            <span className="shrink-0">{formatRupiah(i.line_total)}</span>
          </li>
        ))}
      </ul>
      <dl className="mt-2 space-y-0.5 border-t border-border pt-1 text-[12px]">
        <BillRow label="Subtotal" value={bill.subtotal ?? 0} />
        {(bill.pb1_amount ?? 0) > 0 && <BillRow label="PB1" value={bill.pb1_amount ?? 0} />}
        <BillRow label="Total" value={bill.total ?? 0} bold />
        <BillRow label="Sudah dibayar" value={bill.paid_amount ?? 0} />
        <BillRow label="Sisa" value={bill.remaining ?? 0} bold />
      </dl>
      <p className="mt-2 rounded-lg bg-page px-2 py-1.5 text-[11px] text-primary">
        💳 Bayar di kasir setelah selesai (cash atau QRIS). Mau bayar sendiri-sendiri? Minta split per item ke kasir.
      </p>
      {waiting.length > 0 && (
        <div className="mt-2 text-[12px]">
          <p className="font-semibold">⏳ Menunggu diterima staf (belum masuk bill)</p>
          {waiting.map((o) => <p key={o.order_id} className="text-text-muted">{o.order_no} · {formatRupiah(o.total)}</p>)}
        </div>
      )}
    </Bubble>
  )
}

function BillRow({ label, value, bold = false }: { label: string; value: number; bold?: boolean }) {
  return (
    <div className={`flex justify-between ${bold ? 'font-bold' : ''}`}><dt>{label}</dt><dd>{formatRupiah(value)}</dd></div>
  )
}
