// Wireframe O6 — Resep & Bahan (T-019, T-021, T-022, T-066), O6b — Bahan setengah jadi (T-150).
// Tabs: Resep menu (GET/PUT /owner/products/{id}/recipe, add-on deltas via
// /owner/addon-options/{id}/recipe, GET /owner/products/{id}/availability; picker labels prep items
// "· setengah jadi"),
// Bahan setengah jadi (O6b: GET /owner/prep-items, GET/PUT /owner/prep-items/{id}/recipe,
// GET /owner/prep-items/{id}/production-capacity, "+ Bahan setengah jadi baru" = POST /owner/stock-items kind prep),
// Daftar bahan (GET/POST/PATCH/DELETE /owner/stock-items; Edit nama + satuan dasar, Hapus = arsip), Threshold per outlet
// (PUT /owner/stock-items/{id}/thresholds),
// Harga bahan (O6c, T-156: GET/POST /owner/outlets/{id}/stock-costs; the owner sets a cost any time).
import { useState } from 'react'
import { useSession } from '../app/session'
import { errorMessage } from '../lib/api'
import {
  displayFactor, formatDay, formatDelta, formatPrice, formatQty, itemLabel, localDay, parsePrice, plainQuantity,
} from '../lib/format'
import type {
  AddonOption, Availability, DisplayUnit, PrepItemRow, PrepRecipe, ProductDetail, ProductRow, ProductionCapacity,
  RecipeLine, StockCostRow, StockCostsResponse, StockItem, Unit,
} from '../lib/types'
import { newKey } from '../lib/newKey'
import { useLoad } from '../lib/useLoad'
import { PageHeader } from '../layout/PageHeader'
import { Dialog } from './po/ui'
import { Alert, Button, Card, Field, LinkButton, Loading, Select, TextInput } from '../ui/kit'

type Tab = 'recipe' | 'prep' | 'items' | 'costs' | 'thresholds'

export default function RecipesPage() {
  const [tab, setTab] = useState<Tab>('recipe')
  const { api } = useSession()
  const stockItems = useLoad(() => api.get<StockItem[]>('/owner/stock-items'), 'stock-items')
  const tabButton = (value: Tab, label: string) => (
    <button type="button" role="tab" aria-selected={tab === value} onClick={() => setTab(value)}
      className={`px-2 py-1 text-[13px] ${tab === value ? 'font-semibold text-primary' : 'text-primary/80 hover:text-primary'}`}>
      {tab === value ? `[ ${label} ]` : label}
    </button>
  )
  return (
    <>
      <PageHeader title="Resep & Bahan" />
      <div role="tablist" className="flex flex-wrap gap-2 border-b border-border bg-surface px-4 py-2 md:px-6">
        {tabButton('recipe', 'Resep menu')}
        {tabButton('prep', 'Bahan setengah jadi')}
        {tabButton('items', 'Daftar bahan')}
        {tabButton('costs', 'Harga bahan')}
        {tabButton('thresholds', 'Threshold per outlet')}
      </div>
      <div className="p-4 md:p-6">
        {stockItems.error ? <Alert>{errorMessage(stockItems.error)}</Alert> : null}
        {tab === 'recipe' && <RecipeTab stockItems={stockItems.data ?? []} />}
        {tab === 'prep' && <PrepTab stockItems={stockItems.data ?? []} reloadItems={stockItems.reload} />}
        {tab === 'items' && <ItemsTab items={stockItems.data} reload={stockItems.reload} />}
        {tab === 'costs' && <CostTab />}
        {tab === 'thresholds' && <ThresholdTab items={stockItems.data} reload={stockItems.reload} />}
      </div>
    </>
  )
}

interface LineDraft { stock_item_id: string; amount: string }

function toDrafts(lines: RecipeLine[]): LineDraft[] {
  return lines.map((l) => ({ stock_item_id: l.stock_item_id, amount: plainQuantity(l.quantity) }))
}

function toBody(lines: LineDraft[]) {
  return lines.filter((l) => l.stock_item_id && l.amount !== '')
    .map((l) => ({ stock_item_id: l.stock_item_id, quantity: l.amount.replace(',', '.') }))
}

function RecipeTab({ stockItems }: { stockItems: StockItem[] }) {
  const { api } = useSession()
  const products = useLoad(() => api.get<ProductRow[]>('/owner/products'), 'recipe-products')
  const [selected, setSelected] = useState<string>()
  const current = selected ?? products.data?.[0]?.id
  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-[260px_1fr]">
      <Card title="Pilih menu">
        {products.loading && !products.data ? <Loading /> : (
          <ul>
            {(products.data ?? []).map((p) => (
              <li key={p.id}>
                <button type="button" onClick={() => setSelected(p.id)}
                  className={`w-full rounded-md px-2 py-2 text-left text-[12px] ${current === p.id ? 'bg-primary-soft' : 'hover:bg-page'}`}>
                  {p.name} · {p.ingredient_count ? `${p.ingredient_count} bahan` : <span className="text-danger">belum ada resep</span>}
                </button>
              </li>
            ))}
          </ul>
        )}
      </Card>
      {current && (
        <RecipeEditor key={current} productId={current} stockItems={stockItems}
          onSaved={() => void products.reload()} />
      )}
    </div>
  )
}

function LinesEditor({ lines, onChange, stockItems, allowNegative, rawOnly }: {
  lines: LineDraft[]
  onChange: (lines: LineDraft[]) => void
  stockItems: StockItem[]
  allowNegative?: boolean
  /** O6b batch recipe: raw ingredients only (one level). */
  rawOnly?: boolean
}) {
  const choices = rawOnly ? stockItems.filter((s) => s.kind !== 'prep') : stockItems
  const unitOf = (id: string) => stockItems.find((s) => s.id === id)?.unit ?? ''
  const update = (i: number, patch: Partial<LineDraft>) => onChange(lines.map((l, j) => (j === i ? { ...l, ...patch } : l)))
  return (
    <div>
      <div className="grid grid-cols-[1fr_90px_40px_24px] gap-2 pb-1 text-[11px] tracking-wide text-text-muted uppercase">
        <span>{rawOnly ? 'Bahan baku' : 'Bahan'}</span><span>Jumlah</span><span>Satuan</span><span />
      </div>
      {lines.map((l, i) => (
        <div key={i} className="grid grid-cols-[1fr_90px_40px_24px] items-center gap-2 py-1">
          <Select aria-label={`Bahan ${i + 1}`} className="h-8" value={l.stock_item_id} onChange={(e) => update(i, { stock_item_id: e.target.value })}>
            <option value="">Pilih bahan</option>
            {choices.map((s) => <option key={s.id} value={s.id}>{itemLabel(s)}</option>)}
          </Select>
          <TextInput aria-label={`Jumlah ${i + 1}`} inputMode="decimal" className="h-8" value={l.amount}
            placeholder={allowNegative ? '±' : ''}
            onChange={(e) => update(i, { amount: e.target.value.replace(allowNegative ? /[^\d.,-]/g : /[^\d.,]/g, '') })} />
          <span className="text-[12px]">{unitOf(l.stock_item_id)}</span>
          <button type="button" aria-label={`Hapus bahan ${i + 1}`} className="text-text-muted hover:text-danger"
            onClick={() => onChange(lines.filter((_, j) => j !== i))}>✕</button>
        </div>
      ))}
      <LinkButton className="mt-1" onClick={() => onChange([...lines, { stock_item_id: '', amount: '' }])}>
        {rawOnly ? '+ Tambah bahan baku' : '+ Tambah bahan'}
      </LinkButton>
      {!rawOnly && !allowNegative && <span className="ml-1 text-[12px] text-text-muted">(bahan baku atau setengah jadi)</span>}
    </div>
  )
}

function RecipeEditor({ productId, stockItems, onSaved }: { productId: string; stockItems: StockItem[]; onSaved: () => void }) {
  const { api } = useSession()
  const product = useLoad(() => api.get<ProductDetail>(`/owner/products/${productId}`), productId)
  const recipe = useLoad(() => api.get<RecipeLine[]>(`/owner/products/${productId}/recipe`), productId)
  const availability = useLoad(() => api.get<Availability[]>(`/owner/products/${productId}/availability`), productId)
  const [lines, setLines] = useState<LineDraft[]>()
  const [shown, setShown] = useState<RecipeLine[]>()
  const [message, setMessage] = useState<{ tone: 'success' | 'danger'; text: string }>()
  const [editingOption, setEditingOption] = useState<string>()
  if (recipe.data !== shown) {
    setShown(recipe.data)
    setLines(recipe.data ? toDrafts(recipe.data) : undefined)
  }
  const loadError = product.error ?? recipe.error
  if (loadError) return <Alert>{errorMessage(loadError)}</Alert>
  if (!product.data || !lines) return <Loading />

  async function save() {
    try {
      await api.put(`/owner/products/${productId}/recipe`, toBody(lines ?? []))
      await Promise.all([recipe.reload(), availability.reload()])
      setMessage({ tone: 'success', text: 'Resep disimpan.' })
      onSaved()
    } catch (e) {
      setMessage({ tone: 'danger', text: errorMessage(e) })
    }
  }

  const options: { group: string; option: AddonOption }[] = product.data.addon_groups.flatMap((g) =>
    g.options.map((option) => ({ group: g.name, option })))

  return (
    <Card title={`Resep: ${product.data.name} (1 porsi)`}>
      <LinesEditor lines={lines} onChange={setLines} stockItems={stockItems} />

      <h3 className="mt-5 mb-2 text-[13px] font-semibold">Delta resep dari add-on</h3>
      {options.length === 0 && <p className="text-[12px] text-text-muted">Item ini tidak punya add-on.</p>}
      <ul className="space-y-1.5 text-[12px]">
        {options.map(({ group, option }) => (
          <li key={option.id}>
            {editingOption === option.id ? (
              <OptionDeltaEditor option={option} stockItems={stockItems}
                onDone={async () => { setEditingOption(undefined); await Promise.all([product.reload(), availability.reload()]) }} />
            ) : (
              <div className="flex gap-2">
                <span className="w-44 shrink-0">{group} › {option.name}</span>
                <span className="flex-1 text-text-muted">
                  {option.recipe.length ? option.recipe.map((r) => `${formatDelta(r.quantity, r.unit)} ${r.stock_item.toLowerCase()}`).join('   ·   ') : '—'}
                </span>
                <button type="button" aria-label={`Ubah delta ${option.name}`} className="text-text-muted hover:text-text"
                  onClick={() => setEditingOption(option.id)}>✎</button>
              </div>
            )}
          </li>
        ))}
      </ul>

      <div className="mt-5 rounded-md bg-page p-3 text-[12px]">
        <p className="font-semibold">Simulasi ketersediaan per outlet (1 porsi Regular)</p>
        {availability.error ? <div className="mt-1"><Alert>{errorMessage(availability.error)}</Alert></div> : null}
        <p className="mt-1">
          {(availability.data ?? []).map((a) => (
            <span key={a.outlet_id} className={a.sold_out ? 'text-danger' : ''}>
              {a.outlet_name}: {a.sold_out ? `SOLD OUT${a.limiting_stock_item ? ` (${a.limiting_stock_item.toLowerCase()} habis)` : ''}` : `tersedia ${a.portions_available} porsi`}
              {' · '}
            </span>
          ))}
        </p>
        <p className="mt-1 text-text-muted">Item sold out jika salah satu bahan tidak cukup untuk 1 porsi; add-on unavailable jika bahannya kurang.</p>
      </div>
      <p className="mt-3 text-[11px] text-text-muted">Setiap menu wajib punya min. 1 bahan (produk as-is pun dicatat sebagai bahan).</p>
      {message && <div className="mt-3"><Alert tone={message.tone}>{message.text}</Alert></div>}
      <div className="mt-3 flex justify-end">
        <Button variant="action" onClick={save} disabled={toBody(lines).length === 0}>Simpan resep</Button>
      </div>
    </Card>
  )
}

function OptionDeltaEditor({ option, stockItems, onDone }: { option: AddonOption; stockItems: StockItem[]; onDone: () => Promise<void> }) {
  const { api } = useSession()
  const [lines, setLines] = useState<LineDraft[]>(toDrafts(option.recipe))
  const [error, setError] = useState<string>()
  return (
    <div className="rounded-md border border-primary p-2">
      <p className="mb-1 font-semibold">{option.name}: delta per porsi (negatif = mengurangi)</p>
      <LinesEditor lines={lines} onChange={setLines} stockItems={stockItems} allowNegative />
      {error && <div className="mt-2"><Alert>{error}</Alert></div>}
      <div className="mt-2 flex gap-3">
        <Button className="h-8" onClick={async () => {
          try {
            await api.put(`/owner/addon-options/${option.id}/recipe`, toBody(lines))
            await onDone()
          } catch (e) {
            setError(errorMessage(e))
          }
        }}>Simpan delta</Button>
        <LinkButton onClick={() => void onDone()}>Batal</LinkButton>
      </div>
    </div>
  )
}

// O6b · Bahan setengah jadi -----------------------------------------------------------------

function PrepTab({ stockItems, reloadItems }: { stockItems: StockItem[]; reloadItems: () => Promise<void> }) {
  const { api } = useSession()
  const prepItems = useLoad(() => api.get<PrepItemRow[]>('/owner/prep-items'), 'prep-items')
  const [selected, setSelected] = useState<string>()
  const [creating, setCreating] = useState(false)
  const current = selected ?? prepItems.data?.[0]?.stock_item_id
  const yieldText = (p: PrepItemRow) => (p.batch_yield ? ` · hasil ${formatQty(p.batch_yield, p.unit, p.display_unit)}` : '')
  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-[260px_1fr]">
      <Card title="Pilih bahan setengah jadi">
        {prepItems.error ? <Alert>{errorMessage(prepItems.error)}</Alert> : null}
        {prepItems.loading && !prepItems.data ? <Loading /> : (
          <ul>
            {(prepItems.data ?? []).map((p) => (
              <li key={p.stock_item_id}>
                <button type="button" onClick={() => setSelected(p.stock_item_id)}
                  className={`w-full rounded-md px-2 py-2 text-left text-[12px] ${current === p.stock_item_id ? 'bg-primary-soft' : 'hover:bg-page'}`}>
                  {p.name} · {p.ingredient_count ? `${p.ingredient_count} bahan${yieldText(p)}` : <span className="text-danger">belum ada resep</span>}
                </button>
              </li>
            ))}
            <li>
              <LinkButton className="mt-1 px-2" onClick={() => setCreating(true)}>+ Bahan setengah jadi baru</LinkButton>
            </li>
          </ul>
        )}
      </Card>
      {current ? (
        <PrepEditor key={current} itemId={current} stockItems={stockItems}
          onSaved={() => void prepItems.reload()} />
      ) : prepItems.data ? (
        <Card title="Bahan setengah jadi">
          <p className="text-[12px] text-text-muted">
            Belum ada bahan setengah jadi. Buat dulu (mis. whipped cream, milk base), lalu isi resep 1 batch dari bahan baku.
          </p>
        </Card>
      ) : null}
      {creating && (
        <NewPrepItemDialog onClose={() => setCreating(false)}
          onSave={async (body) => {
            const created = await api.post<{ id: string }>('/owner/stock-items', { ...body, kind: 'prep' })
            setCreating(false)
            await Promise.all([prepItems.reload(), reloadItems()])
            setSelected(created.id)
          }} />
      )}
    </div>
  )
}

function PrepEditor({ itemId, stockItems, onSaved }: { itemId: string; stockItems: StockItem[]; onSaved: () => void }) {
  const { api } = useSession()
  const recipe = useLoad(() => api.get<PrepRecipe>(`/owner/prep-items/${itemId}/recipe`), itemId)
  const capacity = useLoad(() => api.get<ProductionCapacity[]>(`/owner/prep-items/${itemId}/production-capacity`), itemId)
  const [lines, setLines] = useState<LineDraft[]>()
  const [yieldDraft, setYieldDraft] = useState('')
  const [shown, setShown] = useState<PrepRecipe>()
  const [message, setMessage] = useState<{ tone: 'success' | 'danger'; text: string }>()
  if (recipe.data !== shown) {
    setShown(recipe.data)
    if (recipe.data) {
      setLines(recipe.data.lines.map((l) => ({ stock_item_id: l.stock_item_id, amount: plainQuantity(l.quantity) })))
      setYieldDraft(recipe.data.batch_yield ? plainQuantity(recipe.data.batch_yield) : '')
    }
  }
  if (recipe.error) return <Alert>{errorMessage(recipe.error)}</Alert>
  if (!recipe.data || !lines) return <Loading />
  const item = recipe.data
  const yieldNumber = Number(yieldDraft.replace(',', '.'))
  const canSave = toBody(lines).length > 0 && yieldNumber > 0

  async function save() {
    try {
      await api.put(`/owner/prep-items/${itemId}/recipe`, {
        batch_yield: yieldDraft.replace(',', '.'),
        lines: toBody(lines ?? []),
      })
      await Promise.all([recipe.reload(), capacity.reload()])
      setMessage({ tone: 'success', text: 'Resep disimpan. Berlaku untuk produksi berikutnya.' })
      onSaved()
    } catch (e) {
      setMessage({ tone: 'danger', text: errorMessage(e) })
    }
  }

  return (
    <Card title={`Resep: ${item.name} (1 batch)`}>
      <LinesEditor lines={lines} onChange={setLines} stockItems={stockItems} rawOnly />

      <h3 className="mt-5 mb-2 text-[13px] font-semibold">Hasil per batch</h3>
      <div className="grid grid-cols-[110px_1fr] items-center gap-x-3 gap-y-3 text-[12px]">
        <label htmlFor="batch-yield">Hasil 1 batch</label>
        <span className="flex items-center gap-2">
          <TextInput id="batch-yield" inputMode="decimal" className="h-8 w-24" value={yieldDraft}
            onChange={(e) => setYieldDraft(e.target.value.replace(/[^\d.,]/g, ''))} />
          {item.unit}
          {yieldNumber > 0 && item.display_unit && item.display_unit !== item.unit && (
            <span className="text-text-muted">· tampil sebagai {formatQty(yieldNumber, item.unit, item.display_unit)}</span>
          )}
        </span>
        <span>Satuan</span>
        <span>{item.unit} <span className="text-text-muted">(satuan dasar {item.name} di Daftar bahan)</span></span>
        <span>Dipakai di menu</span>
        <span>
          {item.used_in.length
            ? item.used_in.map((u) => `${u.name} · ${formatQty(u.quantity, item.unit)}`).join('   ·   ')
            : <span className="text-text-muted">Belum dipakai di resep menu.</span>}
        </span>
      </div>
      <p className="mt-3 text-[12px]">Hanya bahan baku yang bisa dipilih (satu level).</p>

      <div className="mt-5 rounded-md bg-page p-3 text-[12px]">
        <p className="font-semibold">Simulasi produksi per outlet (dari stok bahan baku saat ini)</p>
        {capacity.error ? <div className="mt-1"><Alert>{errorMessage(capacity.error)}</Alert></div> : null}
        <p className="mt-1">
          {item.lines.length === 0
            ? <span className="text-text-muted">Isi resep dulu untuk melihat simulasi.</span>
            : (capacity.data ?? []).map((c, i) => (
              <span key={c.outlet_id} className={c.batches_possible === 0 ? 'text-danger' : ''}>
                {i > 0 && ' · '}
                {c.outlet}: {c.batches_possible === 0
                  ? `0 batch${c.limiting_stock_item ? ` (${c.limiting_stock_item.toLowerCase()} habis)` : ''}`
                  : `bisa ${c.batches_possible} batch`}
              </span>
            ))}
        </p>
        <p className="mt-1 text-text-muted">Produksi dicatat di Stok → “+ Catat produksi”; bahan baku dipotong saat produksi.</p>
      </div>
      <p className="mt-3 text-[11px] text-text-muted">Min. 1 bahan baku, hasil per batch &gt; 0. Perubahan resep berlaku untuk produksi berikutnya.</p>
      {message && <div className="mt-3"><Alert tone={message.tone}>{message.text}</Alert></div>}
      <div className="mt-3 flex justify-end">
        <Button variant="action" onClick={save} disabled={!canSave}>Simpan resep</Button>
      </div>
    </Card>
  )
}

function NewPrepItemDialog({ onClose, onSave }: {
  onClose: () => void
  onSave: (body: { name: string; unit: Unit }) => Promise<void>
}) {
  const [name, setName] = useState('')
  const [unit, setUnit] = useState<Unit>('g')
  const [error, setError] = useState<string>()
  return (
    <Dialog label="Bahan setengah jadi baru" onClose={onClose}>
      <form onSubmit={async (e) => {
        e.preventDefault()
        try {
          await onSave({ name: name.trim(), unit })
        } catch (err) {
          setError(errorMessage(err))
        }
      }}>
        <h3 className="text-[16px] font-semibold">Bahan setengah jadi baru</h3>
        <div className="mt-3 flex flex-col gap-3">
          <Field label="Nama bahan" htmlFor="new-prep-name">
            <TextInput id="new-prep-name" placeholder="mis. Whipped cream" value={name} onChange={(e) => setName(e.target.value)} />
          </Field>
          <Field label="Satuan dasar" htmlFor="new-prep-unit"
            hint="Jenis bahan tidak bisa diubah setelah bahan punya movement atau dipakai di resep.">
            <Select id="new-prep-unit" value={unit} onChange={(e) => setUnit(e.target.value as Unit)}>
              <option value="g">g</option><option value="ml">ml</option><option value="pcs">pcs</option>
            </Select>
          </Field>
        </div>
        {error && <div className="mt-3"><Alert>{error}</Alert></div>}
        <div className="mt-4 flex gap-3">
          <Button type="submit" className="h-8" disabled={!name.trim()}>Simpan</Button>
          <LinkButton type="button" onClick={onClose}>Batal</LinkButton>
        </div>
      </form>
    </Dialog>
  )
}

const DISPLAY_OPTIONS: Record<Unit, DisplayUnit[]> = { g: ['g', 'kg'], ml: ['ml', 'L'], pcs: ['pcs'] }

function ItemsTab({ items, reload }: { items?: StockItem[]; reload: () => Promise<void> }) {
  const { api } = useSession()
  const [name, setName] = useState('')
  const [unit, setUnit] = useState<Unit>('g')
  const [editing, setEditing] = useState<StockItem>()
  const [deleting, setDeleting] = useState<StockItem>()
  const [message, setMessage] = useState<{ tone: 'success' | 'danger'; text: string }>()
  async function run(action: () => Promise<unknown>, text: string) {
    try {
      await action()
      setMessage({ tone: 'success', text })
      await reload()
    } catch (e) {
      setMessage({ tone: 'danger', text: errorMessage(e) })
    }
  }
  if (!items) return <Loading />
  return (
    <Card title="Daftar bahan">
      <table className="w-full text-left text-[12px]">
        <thead className="text-[11px] tracking-wide text-text-muted uppercase">
          <tr><th className="pb-2 font-medium">Bahan</th><th className="pb-2 font-medium">Satuan dasar</th><th className="pb-2 font-medium">Tampilan</th><th className="pb-2" /></tr>
        </thead>
        <tbody>
          {items.map((i) => (
            <tr key={i.id} className="border-t border-border">
              <td className="py-2">{itemLabel(i)}</td>
              <td className="py-2">{i.unit}</td>
              <td className="py-2">
                <Select aria-label={`Tampilan ${i.name}`} className="h-8 w-auto" value={i.display_unit ?? i.unit}
                  onChange={(e) => void run(() => api.patch(`/owner/stock-items/${i.id}`, { display_unit: e.target.value }), 'Satuan tampilan disimpan.')}>
                  {DISPLAY_OPTIONS[i.unit].map((u) => <option key={u} value={u}>{u}</option>)}
                </Select>
              </td>
              <td className="py-2 text-right whitespace-nowrap">
                <LinkButton aria-label={`Edit ${i.name}`} onClick={() => setEditing(i)}>Edit</LinkButton>
                <LinkButton aria-label={`Hapus ${i.name}`} className="ml-3 text-danger" onClick={() => setDeleting(i)}>Hapus</LinkButton>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <form className="mt-4 flex flex-wrap items-center gap-2 border-t border-border pt-3"
        onSubmit={(e) => {
          e.preventDefault()
          void run(async () => {
            await api.post('/owner/stock-items', { name: name.trim(), unit })
            setName('')
          }, 'Bahan ditambahkan.')
        }}>
        <TextInput aria-label="Nama bahan baru" placeholder="Nama bahan" className="h-8 max-w-[220px]" value={name} onChange={(e) => setName(e.target.value)} />
        <Select aria-label="Satuan dasar" className="h-8 w-auto" value={unit} onChange={(e) => setUnit(e.target.value as Unit)}>
          <option value="g">g</option><option value="ml">ml</option><option value="pcs">pcs</option>
        </Select>
        <Button type="submit" className="h-8" disabled={!name.trim()}>+ Tambah bahan</Button>
      </form>
      {message && <div className="mt-3"><Alert tone={message.tone}>{message.text}</Alert></div>}
      {editing && (
        <EditItemDialog item={editing} onClose={() => setEditing(undefined)}
          onSave={async (patch) => {
            await api.patch(`/owner/stock-items/${editing.id}`, patch)
            setEditing(undefined)
            setMessage({ tone: 'success', text: 'Bahan diperbarui.' })
            await reload()
          }} />
      )}
      {deleting && (
        <Dialog label="Hapus bahan" onClose={() => setDeleting(undefined)}>
          <h3 className="text-[16px] font-semibold">Hapus &quot;{deleting.name}&quot;?</h3>
          <p className="mt-2 text-[12px] text-text-muted">
            Bahan hilang dari daftar, stok, dan pilihan resep/PO. Riwayat stok dan PO lama tetap tersimpan. Bahan yang masih dipakai di resep (menu, add-on, atau resep bahan setengah jadi) tidak bisa dihapus.
          </p>
          <div className="mt-4 flex gap-3">
            <Button variant="danger" className="h-8" onClick={() => {
              const target = deleting
              setDeleting(undefined)
              void run(() => api.del(`/owner/stock-items/${target.id}`), `${target.name} dihapus.`)
            }}>Ya, hapus</Button>
            <LinkButton onClick={() => setDeleting(undefined)}>Batal</LinkButton>
          </div>
        </Dialog>
      )}
    </Card>
  )
}

function EditItemDialog({ item, onClose, onSave }: {
  item: StockItem
  onClose: () => void
  onSave: (patch: { name?: string; unit?: Unit }) => Promise<void>
}) {
  const [name, setName] = useState(item.name)
  const [unit, setUnit] = useState<Unit>(item.unit)
  const [error, setError] = useState<string>()
  const changed = name.trim() !== item.name || unit !== item.unit
  async function submit() {
    const patch: { name?: string; unit?: Unit } = {}
    if (name.trim() !== item.name) patch.name = name.trim()
    if (unit !== item.unit) patch.unit = unit
    try {
      await onSave(patch)
    } catch (e) {
      setError(errorMessage(e))
    }
  }
  return (
    <Dialog label="Edit bahan" onClose={onClose}>
      <form onSubmit={(e) => { e.preventDefault(); void submit() }}>
        <h3 className="text-[16px] font-semibold">Edit bahan</h3>
        <div className="mt-3 flex flex-col gap-3">
          <Field label="Nama bahan" htmlFor="edit-item-name">
            <TextInput id="edit-item-name" value={name} onChange={(e) => setName(e.target.value)} />
          </Field>
          <Field label="Satuan dasar" htmlFor="edit-item-unit"
            hint="Satuan dasar hanya bisa diubah jika bahan belum punya stok, resep, atau PO.">
            <Select id="edit-item-unit" value={unit} onChange={(e) => setUnit(e.target.value as Unit)}>
              <option value="g">g</option><option value="ml">ml</option><option value="pcs">pcs</option>
            </Select>
          </Field>
        </div>
        {error && <div className="mt-3"><Alert>{error}</Alert></div>}
        <div className="mt-4 flex gap-3">
          <Button type="submit" className="h-8" disabled={!name.trim() || !changed}>Simpan</Button>
          <LinkButton type="button" onClick={onClose}>Batal</LinkButton>
        </div>
      </form>
    </Dialog>
  )
}

function ThresholdTab({ items, reload }: { items?: StockItem[]; reload: () => Promise<void> }) {
  const { api, me, outlet } = useSession()
  const [outletId, setOutletId] = useState(outlet?.id ?? '')
  const [values, setValues] = useState<Record<string, string>>({})
  const [message, setMessage] = useState<{ tone: 'success' | 'danger'; text: string }>()
  if (!items) return <Loading />
  const current = (i: StockItem) => {
    const t = i.thresholds.find((x) => x.outlet_id === outletId)?.low_threshold ?? '0'
    return plainQuantity(String(Number(t) / displayFactor(i.display_unit)))
  }
  async function save() {
    try {
      for (const [id, value] of Object.entries(values)) {
        const item = items!.find((i) => i.id === id)!
        const base = Number(value.replace(',', '.')) * displayFactor(item.display_unit)
        await api.put(`/owner/stock-items/${id}/thresholds`, [{ outlet_id: outletId, low_threshold: String(Math.round(base * 1000) / 1000) }])
      }
      setValues({})
      setMessage({ tone: 'success', text: 'Threshold disimpan.' })
      await reload()
    } catch (e) {
      setMessage({ tone: 'danger', text: errorMessage(e) })
    }
  }
  return (
    <Card title="Threshold per outlet" actions={
      <Select aria-label="Outlet threshold" className="h-8 w-auto" value={outletId} onChange={(e) => { setOutletId(e.target.value); setValues({}) }}>
        {me.outlets.map((o) => <option key={o.id} value={o.id}>{o.name}</option>)}
      </Select>
    }>
      <table className="w-full text-left text-[12px]">
        <thead className="text-[11px] tracking-wide text-text-muted uppercase">
          <tr><th className="pb-2 font-medium">Bahan</th><th className="pb-2 font-medium">Stok rendah jika ≤</th></tr>
        </thead>
        <tbody>
          {items.map((i) => (
            <tr key={i.id} className="border-t border-border">
              <td className="py-2">{itemLabel(i)}</td>
              <td className="py-2">
                <span className="flex items-center gap-2">
                  <TextInput aria-label={`Threshold ${i.name}`} inputMode="decimal" className="h-8 w-24"
                    value={values[i.id] ?? current(i)}
                    onChange={(e) => setValues({ ...values, [i.id]: e.target.value.replace(/[^\d.,]/g, '') })} />
                  {i.display_unit ?? i.unit}
                </span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {message && <div className="mt-3"><Alert tone={message.tone}>{message.text}</Alert></div>}
      <div className="mt-3 flex justify-end">
        <Button variant="action" onClick={save} disabled={Object.keys(values).length === 0}>Simpan threshold</Button>
      </div>
    </Card>
  )
}

const SOURCE_LABEL: Record<NonNullable<StockCostRow['cost_source']>['type'], string> = {
  purchase_order: 'PO',
  restock: 'Restock manual',
  production: 'Produksi',
  owner: 'Diatur owner',
  sale_reversal: 'Retur penjualan',
}

/** O6c — Harga bahan: cost per item at one outlet; the owner sets any cost at any time (FR4.17). */
function CostTab() {
  const { api, me, outlet } = useSession()
  const [outletId, setOutletId] = useState(outlet?.id ?? me.outlets[0]?.id ?? '')
  const [onlyMissing, setOnlyMissing] = useState(false)
  const [drafts, setDrafts] = useState<Record<string, string>>({})
  const [editing, setEditing] = useState<Record<string, boolean>>({})
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState<{ tone: 'success' | 'danger'; text: string }>()
  const [key, setKey] = useState(newKey)
  const costs = useLoad(() => api.get<StockCostsResponse>(`/owner/outlets/${outletId}/stock-costs`), `costs-${outletId}`)
  const tz = me.outlets.find((o) => o.id === outletId)?.timezone ?? 'Asia/Jakarta'
  const outletName = me.outlets.find((o) => o.id === outletId)?.name ?? ''
  const all = costs.data?.items ?? []
  const rows = onlyMissing ? all.filter((r) => r.avg_unit_cost == null) : all
  const changed = Object.entries(drafts).filter(([, v]) => v.trim() !== '')

  function source(r: StockCostRow): string {
    const s = r.cost_source
    if (!s) return r.avg_unit_cost == null ? (Number(r.on_hand) > 0 ? '● Belum ada harga' : 'Belum ada harga · stok 0') : '—'
    const label = s.type === 'purchase_order' && s.purchase_order_number ? s.purchase_order_number : SOURCE_LABEL[s.type]
    return [label, formatDay(localDay(s.at, tz)), s.type !== 'owner' && s.actor ? s.actor.name : null].filter(Boolean).join(' · ')
  }

  async function save() {
    const next: Record<string, string> = {}
    const lines = []
    for (const [id, value] of changed) {
      const row = all.find((r) => r.stock_item_id === id)
      const price = parsePrice(value)
      if (!row) continue
      if (!price) next[id] = 'Tulis harga lebih dari 0, contoh 150.000 atau 1.450,50.'
      else lines.push({ stock_item_id: id, price, unit: row.price_unit })
    }
    setErrors(next)
    if (Object.keys(next).length > 0 || lines.length === 0) return
    setBusy(true)
    setMessage(undefined)
    try {
      await api.post(`/owner/outlets/${outletId}/stock-costs`, { lines }, { 'Idempotency-Key': key })
      setKey(newKey())
      setDrafts({})
      setEditing({})
      setMessage({ tone: 'success', text: `Harga disimpan untuk ${lines.length} bahan.` })
      await costs.reload()
    } catch (e) {
      setMessage({ tone: 'danger', text: errorMessage(e) })
    } finally {
      setBusy(false)
    }
  }

  function switchOutlet(id: string) {
    setOutletId(id)
    setDrafts({})
    setEditing({})
    setErrors({})
    setMessage(undefined)
  }

  const chip = (value: boolean, label: string) => (
    <button type="button" aria-pressed={onlyMissing === value} onClick={() => setOnlyMissing(value)}
      className={`rounded-full px-2.5 py-1 text-[12px] ${onlyMissing === value ? 'bg-primary-soft font-semibold text-primary' : 'text-text-muted hover:text-text'}`}>
      {label}
    </button>
  )

  return (
    <Card title={`Harga pokok bahan · ${outletName}`} actions={
      <span className="flex flex-wrap items-center gap-2">
        <Select aria-label="Outlet harga bahan" className="h-8 w-auto" value={outletId} onChange={(e) => switchOutlet(e.target.value)}>
          {me.outlets.map((o) => <option key={o.id} value={o.id}>Outlet: {o.name}</option>)}
        </Select>
        {chip(false, `Semua (${all.length})`)}
        {chip(true, `Belum ada harga (${costs.data?.missing_count ?? 0})`)}
      </span>
    }>
      {costs.error ? <Alert>{errorMessage(costs.error)}</Alert> : null}
      {costs.data && costs.data.missing_with_stock_count > 0 && (
        <div className="mb-3"><Alert tone="warning">
          ⚠ {costs.data.missing_with_stock_count} bahan masih ada stoknya tapi belum ada harga. Isi harganya di bawah — sampai diisi, bahan ini tidak dihitung di nilai stok dan HPP.
        </Alert></div>
      )}
      {costs.loading && !costs.data ? <Loading /> : (
        <div className="overflow-x-auto">
          <table className="w-full min-w-[640px] text-left text-[12px]">
            <thead className="text-[11px] tracking-wide text-text-muted uppercase">
              <tr>
                <th className="pb-2 font-medium">Bahan</th>
                <th className="pb-2 font-medium">Stok sekarang</th>
                <th className="pb-2 font-medium">Harga pokok (rata-rata)</th>
                <th className="pb-2 font-medium">Harga terakhir dari</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => {
                const id = r.stock_item_id
                const open = r.avg_unit_cost == null || editing[id]
                return (
                  <tr key={id} className="border-t border-border align-top">
                    <td className="py-2.5">{itemLabel(r)}</td>
                    <td className="py-2.5">{formatQty(r.on_hand, r.unit, r.display_unit)}</td>
                    <td className="py-2.5">
                      {open ? (
                        <span className="flex flex-wrap items-center gap-1.5">
                          Rp
                          <TextInput aria-label={`Harga ${r.name}`} inputMode="decimal"
                            className={`h-8 w-28 ${errors[id] ? 'border-danger' : ''}`} value={drafts[id] ?? ''}
                            onChange={(e) => { setDrafts({ ...drafts, [id]: e.target.value }); setErrors({ ...errors, [id]: '' }) }} />
                          / {r.price_unit}
                          {r.cost_per_display_unit != null && (
                            <span className="text-text-muted">(tadinya {formatPrice(r.cost_per_display_unit)})</span>
                          )}
                        </span>
                      ) : (
                        <span className="flex items-center gap-3">
                          {formatPrice(r.cost_per_display_unit ?? 0)} / {r.price_unit}
                          <LinkButton className="text-[12px]" onClick={() => setEditing({ ...editing, [id]: true })}>✎ Ubah</LinkButton>
                        </span>
                      )}
                      {errors[id] ? <p className="mt-1 text-[12px] text-danger">{errors[id]}</p> : null}
                    </td>
                    <td className={`py-2.5 ${r.avg_unit_cost == null ? 'text-warning' : 'text-text-muted'}`}>{source(r)}</td>
                  </tr>
                )
              })}
              {costs.data && rows.length === 0 && (
                <tr><td colSpan={4} className="py-4 text-text-muted">{onlyMissing ? 'Semua bahan sudah punya harga.' : 'Belum ada bahan di outlet ini.'}</td></tr>
              )}
            </tbody>
          </table>
        </div>
      )}
      <p className="mt-3 text-[12px] text-text-muted">
        Atur harga: tekan ✎ Ubah atau isi kolom kosong, lalu Simpan harga. Bisa kapan saja, misalnya saat harga pasar berubah; harga baru
        menggantikan rata-rata untuk stok yang ada sekarang. Setiap perubahan dicatat; pergerakan stok yang sudah lewat tetap memakai harganya sendiri.
        Selain itu harga pokok berubah otomatis dari PO yang diterima, restock manual, dan produksi. Desimal boleh (maks. 2 angka).
      </p>
      {message && <div className="mt-3"><Alert tone={message.tone}>{message.text}</Alert></div>}
      <div className="mt-3 flex justify-end">
        <Button variant="action" onClick={() => void save()} disabled={busy || changed.length === 0}>
          {busy ? 'Menyimpan…' : 'Simpan harga'}
        </Button>
      </div>
    </Card>
  )
}
