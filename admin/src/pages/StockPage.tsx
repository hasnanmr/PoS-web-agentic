// Wireframe S7 / M5 — Stok & Pergerakan (T-020, T-022, T-069). Owner and staff.
// S7b / M5b — Catat produksi bahan setengah jadi (T-150): "+ Catat produksi" (S7 header, M5 bar) or
// chip Produksi; GET /ops/outlets/{id}/prep-items, POST /ops/outlets/{id}/production-batches.
// Endpoints: GET /ops/outlets/{id}/stock, POST/GET /ops/outlets/{id}/stock-movements
// (?stock_item_id=&type=&from=&to=), GET /owner/outlets/{id}/stock-movements/export (owner only).
// The riwayat filters and "⭳ Unduh CSV" are not drawn on S7; added on request (issue #37).
// T-156 (S7, M5c): a Restock needs "Harga beli per kg/L/pcs" (FR4.16); the price shows in the riwayat.
// Stock is never edited directly: only through append-only movements.
import { useRef, useState, type FormEvent, type ReactNode } from 'react'
import { useSession } from '../app/session'
import { errorMessage } from '../lib/api'
import { displayFactor, formatDelta, formatPrice, formatQty, formatRupiah, formatTime, itemLabel, parsePrice, priceUnit } from '../lib/format'
import type { Movement, OutletPrepItem, StockResponse, StockRow } from '../lib/types'
import { newKey } from '../lib/newKey'
import { useLoad } from '../lib/useLoad'
import { PageHeader } from '../layout/PageHeader'
import { Alert, Button, Card, Field, LinkButton, Loading, Select, TextInput } from '../ui/kit'
import { RangePicker } from '../ui/RangePicker'

type Filter = 'all' | 'low' | 'out'
type MoveType = 'restock' | 'waste' | 'adjustment'
type PanelType = MoveType | 'production'
// "Penjualan" (sale) also covers sale reversals on the server; "Produksi" covers production + pakai.
type HistoryType = MoveType | 'sale' | 'production'

const HISTORY_TYPES: [HistoryType, string][] = [
  ['restock', 'Restock'], ['waste', 'Waste'], ['adjustment', 'Adjustment'], ['sale', 'Penjualan'], ['production', 'Produksi'],
]

const STATUS = {
  ok: { label: '● Aman', className: 'text-success' },
  low: { label: '● Rendah', className: 'text-warning' },
  out: { label: '● Habis', className: 'text-danger' },
} as const

const MOVE_LABEL: Record<Movement['type'], string> = {
  sale: 'sale',
  sale_reversal: 'reversal',
  restock: 'restock',
  waste: 'waste',
  adjustment: 'adjust',
  production: 'produksi',
  production_use: 'pakai',
}

function affectedText(row: StockRow): string {
  if (row.affected_products.length === 0) {
    // A raw item used only through prep items: "lewat Whipped cream" when it runs low (S7b note).
    if (row.status !== 'ok' && row.used_in_prep.length > 0) return `lewat ${row.used_in_prep.join(', ')}`
    return '—'
  }
  return row.affected_products
    .map((a) => `${a.name}${a.kind === 'addon' ? ' add-on' : ''}${a.sold_out && a.kind === 'product' ? ' SOLD OUT' : ''}`)
    .join(', ')
}

interface MovementPage { items: Movement[]; next_cursor: number | null }

export default function StockPage() {
  const { api, outlet, me } = useSession()
  const outletId = outlet?.id ?? ''
  const [filter, setFilter] = useState<Filter>('all')
  const [q, setQ] = useState('')
  const [histItem, setHistItem] = useState('')
  const [histType, setHistType] = useState<HistoryType | ''>('')
  const [histRange, setHistRange] = useState<{ from: string; to: string }>()
  const filters = new URLSearchParams()
  if (histItem) filters.set('stock_item_id', histItem)
  if (histType) filters.set('type', histType)
  if (histRange) {
    filters.set('from', histRange.from)
    filters.set('to', histRange.to)
  }
  const filterQuery = filters.toString()
  const historyPath = `/ops/outlets/${outletId}/stock-movements?limit=20${filterQuery ? `&${filterQuery}` : ''}`
  const stock = useLoad(() => api.get<StockResponse>(`/ops/outlets/${outletId}/stock`), outletId)
  const history = useLoad(() => api.get<MovementPage>(historyPath), historyPath)
  // Older pages appended after the first 20 ("Muat lagi"); reset when the outlet, filters, or newest page change.
  const [older, setOlder] = useState<{ key: string; items: Movement[]; cursor: number | null }>()
  const [loadingMore, setLoadingMore] = useState(false)
  const [moreError, setMoreError] = useState<string>()
  const [exportError, setExportError] = useState<string>()
  const formRef = useRef<HTMLDivElement>(null)
  const [preselect, setPreselect] = useState<string>()
  const [panel, setPanel] = useState<PanelType>('restock')
  // M5 / M5b: on a phone the form opens as its own screen from the bottom bars.
  const [mobileForm, setMobileForm] = useState(false)
  function openPanel(type: PanelType) {
    setPanel(type)
    setMobileForm(true)
    formRef.current?.scrollIntoView?.({ behavior: 'smooth' })
  }

  if (!outlet) return <PageHeader title="Stok Bahan" />
  const items = (stock.data?.items ?? []).filter(
    (i) => (filter === 'all' || i.status === filter) && i.name.toLowerCase().includes(q.trim().toLowerCase()),
  )
  const counts = stock.data?.counts ?? { low: 0, out: 0 }
  // Pages loaded for another outlet or filter are dropped, so A → B → A starts again from the newest page.
  if (older && older.key !== historyPath) setOlder(undefined)
  const extra = older?.key === historyPath ? older : undefined
  const movements = [...(history.data?.items ?? []), ...(extra?.items ?? [])]
  const nextCursor = extra ? extra.cursor : (history.data?.next_cursor ?? null)
  async function loadMore() {
    if (nextCursor == null) return
    setLoadingMore(true)
    setMoreError(undefined)
    try {
      const page = await api.get<MovementPage>(`${historyPath}&cursor=${nextCursor}`)
      setOlder({ key: historyPath, items: [...(extra?.items ?? []), ...page.items], cursor: page.next_cursor })
    } catch (e) {
      setMoreError(errorMessage(e))
    } finally {
      setLoadingMore(false)
    }
  }
  async function exportCsv() {
    setExportError(undefined)
    try {
      const blob = await api.blob(
        `/owner/outlets/${outletId}/stock-movements/export?${filterQuery ? `${filterQuery}&` : ''}format=csv`,
      )
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `stok-movement-${histRange?.from ?? 'awal'}-${histRange?.to ?? 'sekarang'}.csv`
      a.click()
      URL.revokeObjectURL(url)
    } catch (e) {
      setExportError(errorMessage(e))
    }
  }
  const chip = (value: Filter, label: string) => (
    <button type="button" onClick={() => setFilter(value)} aria-pressed={filter === value}
      className={`rounded-full px-2.5 py-1 text-[12px] ${filter === value ? 'bg-primary-soft font-semibold text-primary' : 'text-text-muted hover:text-text'}`}>
      {label}
    </button>
  )

  return (
    <>
      <PageHeader
        title={mobileForm && panel === 'production' ? 'Catat produksi' : 'Stok Bahan'}
        actions={
          <span className="hidden gap-2 md:flex">
            <Button variant="ghost" onClick={() => openPanel('production')}>+ Catat produksi</Button>
            <Button onClick={() => openPanel(panel === 'production' ? 'restock' : panel)}>+ Catat pergerakan</Button>
          </span>
        }
      />
      {mobileForm && (
        <div className="border-b border-border bg-surface px-4 py-2 md:hidden">
          <LinkButton className="text-[12px]" onClick={() => setMobileForm(false)}>← Kembali ke stok</LinkButton>
        </div>
      )}
      <div className={`flex-wrap items-center gap-2 border-b border-border bg-surface px-4 py-2 md:flex md:px-6 ${mobileForm ? 'hidden' : 'flex'}`}>
        {chip('all', 'Semua')}
        {chip('low', `Stok rendah (${counts.low})`)}
        {chip('out', `Habis (${counts.out})`)}
        <TextInput aria-label="Cari bahan" placeholder="⌕ Cari bahan" className="ml-auto h-8 w-full sm:w-48"
          value={q} onChange={(e) => setQ(e.target.value)} />
      </div>
      <div className="grid gap-4 p-4 md:p-6 lg:grid-cols-[1fr_340px]">
        <Card className={`min-w-0 ${mobileForm ? 'hidden md:block' : ''}`}>
          {stock.error ? <Alert>{errorMessage(stock.error)}</Alert> : null}
          {stock.loading && !stock.data ? <Loading /> : (
            <div className="overflow-x-auto">
              <table className="w-full min-w-[520px] text-left text-[12px]">
                <thead className="text-[11px] tracking-wide text-text-muted uppercase">
                  <tr>
                    <th className="pb-2 font-medium">Bahan</th>
                    <th className="pb-2 font-medium">Stok</th>
                    <th className="pb-2 font-medium">Min</th>
                    <th className="pb-2 font-medium">Status</th>
                    <th className="pb-2 font-medium">Menu terdampak</th>
                  </tr>
                </thead>
                <tbody>
                  {items.map((i) => (
                    <tr key={i.stock_item_id} className="cursor-pointer border-t border-border hover:bg-page"
                      onClick={() => setPreselect(i.stock_item_id)}>
                      <td className="py-2.5">{itemLabel(i)}</td>
                      <td className="py-2.5">{formatQty(i.on_hand, i.unit, i.display_unit)}</td>
                      <td className="py-2.5 text-text-muted">{formatQty(i.low_threshold, i.unit, i.display_unit)}</td>
                      <td className={`py-2.5 ${STATUS[i.status].className}`}>{STATUS[i.status].label}</td>
                      <td className="py-2.5 text-text-muted">{affectedText(i)}</td>
                    </tr>
                  ))}
                  {items.length === 0 && (
                    <tr><td colSpan={5} className="py-4 text-text-muted">Tidak ada bahan.</td></tr>
                  )}
                </tbody>
              </table>
            </div>
          )}
        </Card>

        <div className="space-y-4" ref={formRef}>
          <div className={mobileForm ? '' : 'hidden md:block'}>
            <StockForm key={preselect ?? 'none'} items={stock.data?.items ?? []} preselect={preselect}
              type={panel} onType={setPanel}
              onSaved={async () => { setOlder(undefined); await Promise.all([stock.reload(), history.reload()]) }} />
          </div>
          <Card title="Riwayat movement (append-only)" className={mobileForm ? 'hidden md:block' : ''}>
            <div className="mb-3 space-y-2 text-[12px]">
              <div className="flex gap-2">
                <Select aria-label="Filter bahan" className="h-8 min-w-0 flex-1" value={histItem}
                  onChange={(e) => setHistItem(e.target.value)}>
                  <option value="">Bahan: Semua</option>
                  {(stock.data?.items ?? []).map((i) => <option key={i.stock_item_id} value={i.stock_item_id}>{itemLabel(i)}</option>)}
                </Select>
                <Select aria-label="Filter tipe" className="h-8 w-auto" value={histType}
                  onChange={(e) => setHistType(e.target.value as HistoryType | '')}>
                  <option value="">Tipe: Semua</option>
                  {HISTORY_TYPES.map(([v, label]) => <option key={v} value={v}>{label}</option>)}
                </Select>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <RangePicker value={histRange} onChange={setHistRange} />
                {histRange && <LinkButton className="text-[12px]" onClick={() => setHistRange(undefined)}>Semua tanggal</LinkButton>}
                {me.role === 'owner' && (
                  <Button variant="ghost" className="ml-auto h-8" onClick={() => void exportCsv()}>⭳ Unduh CSV</Button>
                )}
              </div>
              {exportError && <Alert>{exportError}</Alert>}
            </div>
            {history.error ? <Alert>{errorMessage(history.error)}</Alert> : null}
            <ul className="space-y-1.5 text-[12px]">
              {movements.map((m) => (
                <li key={m.id} className="flex gap-2">
                  <span className="w-10 shrink-0 text-text-muted">{formatTime(m.at, outlet.timezone)}</span>
                  <span className="w-14 shrink-0">{MOVE_LABEL[m.type]}</span>
                  <span className="min-w-0">
                    {formatDelta(m.quantity, m.unit, m.display_unit)} {m.stock_item.toLowerCase()}
                    {m.order_no ? ` · ${m.order_no}` : ''}
                    {m.purchase_price ? ` · @ ${formatPrice(m.purchase_price.price)}/${m.purchase_price.unit}` : ''}
                    {m.note ? ` · ${m.note}` : ''} · {m.actor}
                  </span>
                </li>
              ))}
              {history.data && movements.length === 0 && (
              <li className="text-text-muted">{filterQuery ? 'Tidak ada movement untuk filter ini.' : 'Belum ada movement.'}</li>
            )}
              {history.loading && !history.data && !history.error && <li className="text-text-muted">Memuat…</li>}
            </ul>
            {moreError ? <Alert>{moreError}</Alert> : null}
            {nextCursor != null && (
              <LinkButton className="mt-2 text-[12px]" disabled={loadingMore} onClick={() => void loadMore()}>
                {loadingMore ? 'Memuat…' : 'Muat lagi'}
              </LinkButton>
            )}
            <p className="mt-3 text-[11px] text-text-muted">
              Stok tidak bisa diedit langsung — hanya lewat movement. Movement tidak bisa diubah/dihapus.
            </p>
          </Card>
        </div>
      </div>
      {!mobileForm && (
        // M5: "+ Catat produksi" above the "+ Catat pergerakan" bar, both over the bottom nav.
        <div className="sticky bottom-[calc(3.5rem+env(safe-area-inset-bottom))] z-10 md:hidden">
          <button type="button" onClick={() => openPanel('production')}
            className="h-12 w-full border-t border-border bg-surface text-[13px] font-semibold text-primary">
            + Catat produksi
          </button>
          <button type="button" onClick={() => openPanel(panel === 'production' ? 'restock' : panel)}
            className="h-12 w-full bg-action text-[13px] font-semibold text-white">
            + Catat pergerakan
          </button>
        </div>
      )}
    </>
  )
}

/** S7 "Catat pergerakan" and S7b "Catat produksi" share the Tipe chips; Produksi swaps the form. */
function StockForm({ items, preselect, type, onType, onSaved }: {
  items: StockRow[]
  preselect?: string
  type: PanelType
  onType: (type: PanelType) => void
  onSaved: () => Promise<void>
}) {
  const typeButton = (value: PanelType, label: string) => (
    <button type="button" aria-pressed={type === value} onClick={() => onType(value)}
      className={`h-8 flex-1 rounded-md border text-[12px] ${type === value ? 'border-primary bg-primary-soft font-semibold text-primary' : 'border-border'}`}>
      {label}
    </button>
  )
  const chips = (
    <div className="mb-3">
      <div className="mb-1 text-[13px] font-semibold">Tipe</div>
      <div className="flex gap-2">
        {typeButton('restock', 'Restock')}
        {typeButton('waste', 'Waste')}
        {typeButton('adjustment', 'Adjustment')}
        {typeButton('production', 'Produksi')}
      </div>
    </div>
  )
  if (type === 'production') return <ProductionForm chips={chips} onSaved={onSaved} />
  return <MovementForm chips={chips} type={type} items={items} preselect={preselect} onSaved={onSaved} />
}

/** S7b / M5b: batches of a prep item; raw items used are recomputed as the number changes. */
function ProductionForm({ chips, onSaved }: { chips: ReactNode; onSaved: () => Promise<void> }) {
  const { api, outlet } = useSession()
  const outletId = outlet?.id ?? ''
  const prepItems = useLoad(() => api.get<OutletPrepItem[]>(`/ops/outlets/${outletId}/prep-items`), `prep-${outletId}`)
  const [itemId, setItemId] = useState('')
  const [batches, setBatches] = useState('1')
  const [note, setNote] = useState('')
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState<{ tone: 'success' | 'danger'; text: string }>()
  const [key, setKey] = useState(newKey)
  const list = prepItems.data ?? []
  const item = list.find((p) => p.stock_item_id === itemId) ?? list[0]
  const count = Number(batches.replace(',', '.'))
  const valid = Number.isFinite(count) && count > 0 && /^\d+([.,]\d{1,3})?$/.test(batches.trim())

  async function submit(event: FormEvent) {
    event.preventDefault()
    if (!item || !outlet) return
    if (!valid) return setMessage({ tone: 'danger', text: 'Isi jumlah batch lebih dari 0 (maks. 3 desimal).' })
    setBusy(true)
    setMessage(undefined)
    try {
      await api.post(`/ops/outlets/${outlet.id}/production-batches`, {
        prep_item_id: item.stock_item_id,
        batches: batches.trim().replace(',', '.'),
        note: note.trim() || null,
      }, { 'Idempotency-Key': key })
      setKey(newKey())
      setNote('')
      setMessage({ tone: 'success', text: `Produksi disimpan: + ${formatQty(Number(item.batch_yield) * count, item.unit, item.display_unit)} ${item.name.toLowerCase()}.` })
      await Promise.all([onSaved(), prepItems.reload()])
    } catch (e) {
      setMessage({ tone: 'danger', text: errorMessage(e) })
    } finally {
      setBusy(false)
    }
  }

  return (
    <Card title="Catat produksi bahan setengah jadi">
      <form onSubmit={submit} noValidate>
        {chips}
        {prepItems.error ? <Alert>{errorMessage(prepItems.error)}</Alert> : null}
        {prepItems.loading && !prepItems.data ? <Loading /> : list.length === 0 ? (
          <p className="mb-3 text-[12px] text-text-muted">
            Belum ada bahan setengah jadi yang punya resep. Owner mengisi resep 1 batch di Resep &amp; Bahan → Bahan setengah jadi.
          </p>
        ) : item && (
          <>
            <Field label="Bahan setengah jadi" htmlFor="prod-item">
              <div className="flex items-center gap-2">
                <Select id="prod-item" className="min-w-0 flex-1" value={item.stock_item_id}
                  onChange={(e) => { setItemId(e.target.value); setMessage(undefined) }}>
                  {list.map((p) => <option key={p.stock_item_id} value={p.stock_item_id}>{p.name}</option>)}
                </Select>
                <span className="shrink-0 text-[12px] text-text-muted">(1 batch = {formatQty(item.batch_yield, item.unit, item.display_unit)})</span>
              </div>
            </Field>
            <Field label="Jumlah batch" htmlFor="prod-batches">
              <div className="flex items-center gap-2">
                <TextInput id="prod-batches" inputMode="decimal" className="w-20" value={batches}
                  onChange={(e) => setBatches(e.target.value.replace(/[^\d.,]/g, ''))} />
                <span>batch</span>
                {valid && (
                  <span className="text-[12px]">→ + {formatQty(Number(item.batch_yield) * count, item.unit, item.display_unit)} {item.name.toLowerCase()}</span>
                )}
              </div>
            </Field>
            <div className="mb-3">
              <div className="mb-1 text-[13px] font-semibold">Bahan baku terpakai (dari resep)</div>
              <ul className="text-[12px]">
                {item.lines.map((l) => {
                  const need = Number(l.quantity) * (valid ? count : 0)
                  const short = need > Number(l.on_hand)
                  return (
                    <li key={l.stock_item_id} className={short ? 'text-danger' : ''}>
                      − {formatQty(need, l.unit, l.display_unit)} {l.name.toLowerCase()}
                      {short && ` · stok ${formatQty(l.on_hand, l.unit, l.display_unit)}`}
                    </li>
                  )
                })}
              </ul>
            </div>
            <Field label="Catatan" htmlFor="prod-note">
              <TextInput id="prod-note" placeholder="Kocok pagi" value={note} onChange={(e) => setNote(e.target.value)} />
            </Field>
          </>
        )}
        {message && <div className="mb-3"><Alert tone={message.tone}>{message.text}</Alert></div>}
        <Button type="submit" variant="action" className="w-full" disabled={busy || !item || !valid}>
          {busy ? 'Menyimpan…' : 'Simpan produksi'}
        </Button>
      </form>
    </Card>
  )
}

function MovementForm({ chips, type, items, preselect, onSaved }: {
  chips: ReactNode
  type: MoveType
  items: StockRow[]
  preselect?: string
  onSaved: () => Promise<void>
}) {
  const { api, outlet } = useSession()
  const [itemId, setItemId] = useState(preselect ?? '')
  const [amount, setAmount] = useState('')
  const [sign, setSign] = useState<1 | -1>(1)
  const [note, setNote] = useState('')
  const [price, setPrice] = useState('')
  const [priceError, setPriceError] = useState<string>()
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState<{ tone: 'success' | 'danger'; text: string }>()
  // A prep item only goes up through Produksi, so Restock lists raw items only (S7b note).
  const choices = type === 'restock' ? items.filter((i) => i.kind !== 'prep') : items
  const item = choices.find((i) => i.stock_item_id === itemId)
  const displayUnit = item?.display_unit ?? item?.unit ?? ''
  // M5c / S7: the price is per kg / L / pcs; the total follows the amount typed.
  const perUnit = item ? priceUnit(item.unit) : 'kg'
  const typedQty = Number(amount.replace(',', '.'))
  const parsedPrice = parsePrice(price)
  const total = item && parsedPrice && Number.isFinite(typedQty) && typedQty > 0
    ? Math.round(((typedQty * displayFactor(item.display_unit)) / (perUnit === 'pcs' ? 1 : 1000)) * Number(parsedPrice))
    : null

  async function submit(event: FormEvent) {
    event.preventDefault()
    if (!item || !outlet) return
    const typed = Number(amount.replace(',', '.'))
    if (!Number.isFinite(typed) || typed <= 0) return setMessage({ tone: 'danger', text: 'Isi jumlah lebih dari 0.' })
    const base = Math.round(typed * displayFactor(item.display_unit) * 1000) / 1000
    if (type === 'restock' && !parsedPrice) {
      return setPriceError(price.trim() ? 'Tulis harga seperti 150.000 atau 1.450,50.' : 'Isi harga beli dulu, ya.')
    }
    setPriceError(undefined)
    setBusy(true)
    setMessage(undefined)
    try {
      await api.post(`/ops/outlets/${outlet.id}/stock-movements`, {
        type,
        stock_item_id: item.stock_item_id,
        quantity: String(type === 'adjustment' ? sign * base : base),
        note: note.trim() || null,
        ...(type === 'restock' ? { unit_price: parsedPrice, price_unit: perUnit } : {}),
      })
      setAmount('')
      setNote('')
      setPrice('')
      setMessage({ tone: 'success', text: 'Movement disimpan.' })
      await onSaved()
    } catch (e) {
      setMessage({ tone: 'danger', text: errorMessage(e) })
    } finally {
      setBusy(false)
    }
  }

  return (
    <Card title="Catat pergerakan stok">
      <form onSubmit={submit} noValidate>
        {chips}
        <Field label="Bahan" htmlFor="move-item">
          <Select id="move-item" value={itemId} onChange={(e) => {
            // The price is per kg / L / pcs of the item: a price typed for another unit must not carry over.
            const next = choices.find((i) => i.stock_item_id === e.target.value)
            if (!next || priceUnit(next.unit) !== perUnit) { setPrice(''); setPriceError(undefined) }
            setItemId(e.target.value)
          }}>
            <option value="">Pilih bahan</option>
            {choices.map((i) => <option key={i.stock_item_id} value={i.stock_item_id}>{itemLabel(i)}</option>)}
          </Select>
        </Field>
        <Field label="Jumlah & satuan" htmlFor="move-qty">
          <div className="flex items-center gap-2">
            {type === 'adjustment' ? (
              <Button variant="ghost" className="w-10" aria-label="Ganti tanda" onClick={() => setSign(sign === 1 ? -1 : 1)}>
                {sign === 1 ? '+' : '−'}
              </Button>
            ) : (
              <span className="w-4 text-center">{type === 'waste' ? '−' : '+'}</span>
            )}
            <TextInput id="move-qty" inputMode="decimal" className="w-28" value={amount}
              onChange={(e) => setAmount(e.target.value)} />
            <span>{displayUnit}</span>
          </div>
        </Field>
        {type === 'restock' && (
          <Field label={`Harga beli per ${perUnit} *`} htmlFor="move-price">
            <div className="flex flex-wrap items-center gap-2">
              <span>Rp</span>
              <TextInput id="move-price" inputMode="decimal" className={`w-32 ${priceError ? 'border-danger' : ''}`}
                aria-invalid={priceError ? true : undefined} value={price}
                onChange={(e) => { setPrice(e.target.value); setPriceError(undefined) }} />
              <span>/ {perUnit}</span>
              {total != null && <span className="text-[12px]">· Total {formatRupiah(total)}</span>}
            </div>
            {priceError
              ? <p className="mt-1 text-[12px] text-danger">{priceError}</p>
              : <p className="mt-1 text-[11px] text-text-muted">Wajib untuk Restock. Belanja ke supplier: pakai PO.</p>}
          </Field>
        )}
        <Field label="Catatan" htmlFor="move-note">
          <TextInput id="move-note" placeholder={type === 'restock' ? 'Toko Kopi Priangan, nota #2231' : 'Kiriman supplier pagi'}
            value={note} onChange={(e) => setNote(e.target.value)} />
        </Field>
        {message && <div className="mb-3"><Alert tone={message.tone}>{message.text}</Alert></div>}
        <Button type="submit" variant="action" className="w-full" disabled={busy || !item || !amount}>
          {busy ? 'Menyimpan…' : 'Simpan movement'}
        </Button>
      </form>
    </Card>
  )
}
