// Order steps of the web chat: C2 menu cards, C3/C3b sheet detail menu (choices, add-ons, kitchen
// note, quantity), C3c sheet to repeat or vary a menu already in the cart, C4 cart + pickup /
// delivery + summary, C5 customer details + privacy notice (outlet link), C8 name (table QR).
// Canvas rules: required add-on groups must be answered before the item goes in the cart,
// optional ones can be skipped; the kitchen note is per item; amounts in the summary come from
// the server quote; nothing is ordered before "Pesan & bayar".
import { type ReactNode, useEffect, useMemo, useRef, useState } from 'react'
import { formatRupiah } from '../lib/format'
import { Photo } from '../ui/Photo'
import { addonNames, lineUnitPrice } from './cart'
import type { CartLine, ChatMenuItem, ChatQuote } from './types'
import { Action, Bubble, Chip, Choice, Field, FromPhone, TextLink, inputClass } from './ui'

// C2 ------------------------------------------------------------------------------------------------

export function MenuCards({ outletName, menu, cart, webOrdering, canBook = false, onAdd, onStep }: {
  outletName: string; menu: ChatMenuItem[]; cart: CartLine[]; webOrdering: boolean; canBook?: boolean
  onAdd: (item: ChatMenuItem) => void; onStep: (item: ChatMenuItem, delta: 1 | -1) => void
}) {
  const [category, setCategory] = useState<string | null>(null)
  const categories = useMemo(() => [...new Set(menu.map((m) => m.category).filter((c): c is string => Boolean(c)))], [menu])
  const shown = category ? menu.filter((m) => m.category === category) : menu
  const inCart = (id: string) => cart.filter((l) => l.product_id === id).reduce((s, l) => s + l.quantity, 0)
  return (
    <div className="space-y-2">
      <Bubble>
        <p>Ini menu {outletName}. Pilih kategori:</p>
        {categories.length > 0 && (
          <div className="mt-2 flex flex-wrap gap-1.5">
            <Chip selected={category === null} onClick={() => setCategory(null)}>Semua</Chip>
            {categories.map((c) => <Chip key={c} selected={category === c} onClick={() => setCategory(c)}>{c}</Chip>)}
          </div>
        )}
      </Bubble>
      {!webOrdering && (
        <Bubble tone="warning">
          🧾 Untuk outlet ini, pesanan dilayani langsung di kasir ya. Menunya bisa kamu lihat dulu di sini{canBook ? ', dan reservasi meja tetap bisa.' : '.'}
        </Bubble>
      )}
      <ul className="space-y-2" aria-label="Menu">
        {shown.map((item) => {
          const count = inCart(item.product_id)
          const choices = item.addon_groups.length > 0
          const hint = [item.description, choices ? 'ada pilihan' : ''].filter(Boolean).join(' · ')
          const open = webOrdering && !item.sold_out
          return (
            // C2: tapping anywhere on the card opens the sheet too (a big target on a 360 px phone);
            // "+ Tambah" / the stepper stay the accessible controls.
            <li key={item.product_id} onClick={open ? () => onAdd(item) : undefined}
              className={`flex items-center gap-3 rounded-xl border border-border bg-surface p-2.5 ${open ? 'cursor-pointer active:bg-page' : ''} ${item.sold_out ? 'opacity-60' : ''}`}>
              {item.photo_url ? (
                <Photo src={item.photo_url} className="h-14 w-14 shrink-0 rounded-lg" />
              ) : (
                <span aria-hidden="true" className="flex h-14 w-14 shrink-0 items-center justify-center rounded-lg bg-page text-[20px]">🍽</span>
              )}
              <div className="min-w-0 flex-1 text-[13px]">
                <p className="font-semibold">{item.name}</p>
                {hint && <p className="truncate text-[11px] text-text-muted">{hint}</p>}
                <p className={item.sold_out ? 'text-[12px] text-text-muted' : 'font-semibold'}>{formatRupiah(item.price)}</p>
              </div>
              {item.sold_out ? (
                <span className="shrink-0 rounded-full bg-danger-soft px-2 py-1 text-[11px] font-semibold text-danger">Habis</span>
              ) : webOrdering ? (
                count > 0 ? (
                  <div onClick={(e) => e.stopPropagation()}>
                    <Stepper value={count} name={item.name} onMinus={() => onStep(item, -1)} onPlus={() => onStep(item, 1)} />
                  </div>
                ) : (
                  <button type="button" onClick={(e) => { e.stopPropagation(); onAdd(item) }} aria-label={`Tambah ${item.name}`}
                    className="shrink-0 rounded-lg border border-primary px-2.5 py-1.5 text-[12px] font-semibold text-primary transition-opacity active:opacity-70">
                    + Tambah
                  </button>
                )
              ) : null}
            </li>
          )
        })}
      </ul>
    </div>
  )
}

/** "− 2 +" (C2 card, C3 sheet footer). */
export function Stepper({ value, name, min = 0, onMinus, onPlus, size = 'sm' }: {
  value: number; name: string; min?: number; onMinus: () => void; onPlus: () => void; size?: 'sm' | 'md'
}) {
  const box = size === 'md' ? 'h-10 w-9 text-[18px]' : 'h-8 w-8 text-[16px]'
  return (
    <div className="flex shrink-0 items-center rounded-lg border border-primary bg-surface" role="group" aria-label={`Jumlah ${name}`}>
      <button type="button" onClick={onMinus} disabled={value <= min} aria-label={`Kurangi ${name}`}
        className={`${box} flex items-center justify-center font-semibold text-primary transition-opacity active:opacity-60 disabled:text-text-muted disabled:opacity-50`}>−</button>
      <span className="min-w-6 text-center text-[13px] font-semibold" aria-live="polite">{value}</span>
      <button type="button" onClick={onPlus} disabled={value >= 99} aria-label={`Tambah lagi ${name}`}
        className={`${box} flex items-center justify-center font-semibold text-primary transition-opacity active:opacity-60 disabled:opacity-50`}>+</button>
    </div>
  )
}

// C3 / C3b --------------------------------------------------------------------------------------------

/** Bottom sheet over the chat (C3, C3b, C3c): grabber, item header with ✕, body and footer. */
function SheetFrame({ item, subtitle, onClose, children, footer }: {
  item: ChatMenuItem; subtitle?: string | null; onClose: () => void; children: ReactNode; footer: ReactNode
}) {
  const close = useRef<HTMLButtonElement>(null)
  useEffect(() => {
    close.current?.focus({ preventScroll: true })
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') onClose() }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])
  return (
    <div className="fixed inset-0 z-30 mx-auto flex max-w-[480px] flex-col justify-end">
      <button type="button" aria-label="Tutup detail menu" tabIndex={-1} onClick={onClose}
        className="absolute inset-0 animate-fade-in bg-text/45" />
      <section role="dialog" aria-modal="true" aria-label={item.name}
        className="relative flex max-h-[88%] animate-sheet-in flex-col rounded-t-2xl bg-surface shadow-[0_-4px_16px_rgba(0,0,0,0.18)]">
        <div className="flex justify-center pt-2"><span aria-hidden="true" className="h-1 w-10 rounded-full bg-border" /></div>
        <div className="flex items-start gap-3 px-4 pt-2 pb-3">
          {item.photo_url ? (
            <Photo src={item.photo_url} className="h-16 w-16 shrink-0 rounded-xl" />
          ) : (
            <span aria-hidden="true" className="flex h-16 w-16 shrink-0 items-center justify-center rounded-xl bg-page text-[24px]">🍽</span>
          )}
          <div className="min-w-0 flex-1">
            <h2 className="text-[16px] font-bold leading-tight">{item.name}</h2>
            {subtitle && <p className="mt-0.5 text-[11px] text-text-muted">{subtitle}</p>}
            <p className="mt-0.5 text-[13px] font-semibold">{formatRupiah(item.price)}</p>
          </div>
          <button ref={close} type="button" onClick={onClose} aria-label="Tutup"
            className="-mr-1 flex h-8 w-8 shrink-0 items-center justify-center rounded-full text-[16px] text-text-muted active:bg-page">✕</button>
        </div>
        {children}
        <div className="flex items-center gap-2.5 border-t border-border px-4 pt-2.5 pb-[max(0.75rem,env(safe-area-inset-bottom))]">
          {footer}
        </div>
      </section>
    </div>
  )
}

/** The sheet detail menu: slides up over the chat; closing it changes nothing in the cart. */
export function MenuSheet({ item, onAdd, onClose }: {
  item: ChatMenuItem
  onAdd: (optionIds: string[], note: string | null, quantity: number) => void
  onClose: () => void
}) {
  // A required group starts empty: the customer must answer it (AC2.3).
  const [picked, setPicked] = useState<Record<string, string[]>>(() => Object.fromEntries(item.addon_groups.map((g) => [g.id, []])))
  const [note, setNote] = useState('')
  const [quantity, setQuantity] = useState(1)

  const missing = item.addon_groups.find((g) => g.is_required && (picked[g.id] ?? []).length === 0)
  const optionIds = Object.values(picked).flat()
  const total = lineUnitPrice(item, optionIds) * quantity
  function toggle(groupId: string, optionId: string, single: boolean) {
    setPicked((p) => {
      const cur = p[groupId] ?? []
      if (single) return { ...p, [groupId]: cur[0] === optionId ? [] : [optionId] }
      if (cur.includes(optionId)) return { ...p, [groupId]: cur.filter((o) => o !== optionId) }
      const max = item.addon_groups.find((g) => g.id === groupId)?.max_select
      return max && cur.length >= max ? p : { ...p, [groupId]: [...cur, optionId] }
    })
  }

  return (
    <SheetFrame item={item} subtitle={item.description} onClose={onClose} footer={<>
      <Stepper size="md" value={quantity} min={1} name={item.name}
        onMinus={() => setQuantity((q) => Math.max(1, q - 1))} onPlus={() => setQuantity((q) => Math.min(99, q + 1))} />
      <Action tone="action" disabled={Boolean(missing)} className="py-3"
        onClick={() => onAdd(optionIds, note.trim().slice(0, 200) || null, quantity)}>
        {missing ? `Pilih ${missing.name.toLowerCase().replace(/^pilih(an)?\s+/, '')} dulu` : `Tambah ke keranjang · ${formatRupiah(total)}`}
      </Action>
    </>}>
        <div className="min-h-0 flex-1 space-y-4 overflow-y-auto overscroll-contain px-4 pb-3 text-[13px]">
          {item.addon_groups.map((g) => {
            const single = g.selection === 'single'
            const limit = single ? 'pilih 1' : g.max_select ? `maks ${g.max_select}` : ''
            const chosen = picked[g.id] ?? []
            const full = !single && !!g.max_select && chosen.length >= g.max_select
            return (
              <fieldset key={g.id} className="space-y-1.5">
                <legend className="mb-1.5 flex w-full items-center justify-between gap-2">
                  <span className="font-semibold">{g.name}</span>
                  <span className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ${
                    g.is_required ? 'bg-danger-soft text-danger' : 'bg-page text-text-muted'}`}>
                    {[g.is_required ? 'Wajib' : 'Opsional', limit].filter(Boolean).join(' · ')}
                  </span>
                </legend>
                <div role={single ? 'radiogroup' : 'group'} aria-label={g.name} className="space-y-1.5">
                  {g.options.map((o) => {
                    const on = chosen.includes(o.id)
                    return (
                      <button key={o.id} type="button" role={single ? 'radio' : 'checkbox'} aria-checked={on}
                        disabled={!o.available || (full && !on)} onClick={() => toggle(g.id, o.id, single)}
                        className={`flex w-full items-center justify-between gap-2 rounded-lg border px-3 py-2.5 text-left transition-colors disabled:opacity-45 ${
                          on ? 'border-primary bg-primary-soft font-semibold text-primary' : 'border-border bg-surface text-text'}`}>
                        <span className="flex items-center gap-2.5">
                          <span aria-hidden="true" className={`flex h-4 w-4 shrink-0 items-center justify-center border text-[10px] text-white ${
                            single ? 'rounded-full' : 'rounded'} ${on ? 'border-primary bg-primary' : 'border-text-muted bg-surface'}`}>
                            {on ? (single ? '●' : '✓') : ''}
                          </span>
                          {o.name}{!o.available ? ' · habis' : ''}
                        </span>
                        <span className="shrink-0 text-[12px] font-normal text-text-muted">+{formatRupiah(o.price)}</span>
                      </button>
                    )
                  })}
                </div>
              </fieldset>
            )
          })}
          {item.addon_groups.length === 0 && (
            // C3b: a menu without add-ons still opens the sheet; the placeholder is text only.
            <div className="space-y-1.5">
              <div className="flex items-center justify-between">
                <span className="font-semibold">Add on</span>
                <span className="rounded-full bg-page px-2 py-0.5 text-[11px] font-semibold text-text-muted">Opsional</span>
              </div>
              <p className="rounded-lg border border-dashed border-border bg-page px-3 py-3 text-[12px] text-text-muted">
                Belum ada add-on untuk menu ini. Mau request? Tulis di catatan ya.
              </p>
            </div>
          )}
          <label className="block">
            <span className="mb-1.5 block font-semibold">Catatan untuk dapur (opsional)</span>
            <input aria-label="Catatan untuk dapur" value={note} onChange={(e) => setNote(e.target.value)}
              placeholder={item.addon_groups.length ? 'Mis. tanpa saus pedas, potong kecil' : 'Mis. kurang manis, tanpa es'}
              maxLength={200} enterKeyHint="done" autoComplete="off" className={`${inputClass} py-2.5`} />
            <span className="mt-1 block text-[11px] text-text-muted">Untuk item ini saja · maks 200 karakter.</span>
          </label>
        </div>
    </SheetFrame>
  )
}

/** C3c: "+" / "−" on a C2 card when the menu has add-ons (or several lines): each line of this menu
 *  in the cart with its own stepper, and "+ Pesan dengan pilihan lain" for a new line (C3). */
export function RepeatSheet({ item, lines, onQuantity, onNew, onClose }: {
  item: ChatMenuItem; lines: { index: number; line: CartLine }[]
  onQuantity: (index: number, quantity: number) => void; onNew: () => void; onClose: () => void
}) {
  const count = lines.reduce((s, l) => s + l.line.quantity, 0)
  return (
    <SheetFrame item={item} subtitle={`Sudah ${count} di keranjang`} onClose={onClose} footer={
      <Action tone="ghost" className="py-3" onClick={onNew}>+ Pesan dengan pilihan lain</Action>
    }>
      <div className="min-h-0 flex-1 space-y-1.5 overflow-y-auto overscroll-contain px-4 pb-3 text-[13px]">
        <div className="mb-1.5 flex items-center justify-between gap-2">
          <span className="font-semibold">Sudah di keranjang</span>
          <span className="rounded-full bg-page px-2 py-0.5 text-[11px] font-semibold text-text-muted">{lines.length} kombinasi</span>
        </div>
        <ul className="space-y-1.5" aria-label="Sudah di keranjang">
          {lines.map(({ index, line }) => {
            const addons = addonNames(item, line.addon_option_ids)
            const label = addons.length ? addons.join(', ') : 'Tanpa add-on'
            return (
              <li key={`${line.addon_option_ids.join()}|${line.note ?? ''}`}
                className="flex items-center gap-2 rounded-lg border border-border bg-surface px-3 py-2.5">
                <div className="min-w-0 flex-1">
                  <p className="font-semibold">{label}</p>
                  {line.note && <p className="text-[11px] text-text-muted">✎ {line.note}</p>}
                  <p className="text-[12px]">{formatRupiah(lineUnitPrice(item, line.addon_option_ids))} / porsi</p>
                </div>
                <Stepper value={line.quantity} name={`${item.name} (${label})`}
                  onMinus={() => onQuantity(index, line.quantity - 1)} onPlus={() => onQuantity(index, line.quantity + 1)} />
              </li>
            )
          })}
        </ul>
      </div>
    </SheetFrame>
  )
}

// C4 ------------------------------------------------------------------------------------------------

export function CartCard({ cart, byId, onQuantity, onNote, onAddMore, onEmpty }: {
  cart: CartLine[]; byId: Map<string, ChatMenuItem>; onQuantity: (index: number, quantity: number) => void
  onNote?: (index: number, note: string | null) => void; onAddMore: () => void; onEmpty: () => void
}) {
  const [editing, setEditing] = useState<number | null>(null)
  return (
    <Bubble>
      <p className="mb-2 font-semibold">Keranjang kamu</p>
      {cart.length === 0 ? (
        <p className="text-text-muted">Keranjangmu masih kosong.</p>
      ) : (
        <ul className="space-y-2">
          {cart.map((l, i) => {
            const item = byId.get(l.product_id)
            const addons = item ? addonNames(item, l.addon_option_ids) : []
            return (
              <li key={`${l.product_id}-${i}`} className="flex items-start gap-2">
                <div className="min-w-0 flex-1">
                  <p>{l.quantity}× {item?.name ?? 'Item'}</p>
                  {addons.length > 0 && <p className="text-[11px] text-text-muted">+ {addons.join(', ')}</p>}
                  {/* Q3: "✎ kurang manis" / "✎ + Catatan" on every line, editable in place. */}
                  {onNote && editing === i ? (
                    <NoteEditor initial={l.note ?? ''} name={item?.name ?? 'item'}
                      onSave={(note) => { onNote(i, note); setEditing(null) }} onCancel={() => setEditing(null)} />
                  ) : onNote ? (
                    <button type="button" onClick={() => setEditing(i)}
                      aria-label={l.note ? `Ubah catatan ${item?.name ?? 'item'}: ${l.note}` : `Tambah catatan ${item?.name ?? 'item'}`}
                      className={`-mx-1 mt-0.5 rounded px-1 py-0.5 text-left text-[11px] active:bg-primary-soft ${l.note ? 'text-text-muted' : 'font-semibold text-primary'}`}>
                      ✎ {l.note ?? '+ Catatan'}
                    </button>
                  ) : l.note && <p className="text-[11px] text-text-muted">✎ {l.note}</p>}
                </div>
                {/* Same "− 1 +" as the wireframe, with a finger-sized tap area around each sign. */}
                <div className="-my-2 flex shrink-0 items-center font-semibold text-primary">
                  <button type="button" aria-label={`Kurangi ${item?.name ?? 'item'}`} onClick={() => onQuantity(i, l.quantity - 1)}
                    className="flex h-9 w-8 items-center justify-center rounded-lg text-[16px] active:bg-primary-soft">−</button>
                  <span className="min-w-4 text-center text-text">{l.quantity}</span>
                  <button type="button" aria-label={`Tambah ${item?.name ?? 'item'}`} onClick={() => onQuantity(i, l.quantity + 1)}
                    className="flex h-9 w-8 items-center justify-center rounded-lg text-[16px] active:bg-primary-soft">+</button>
                </div>
                <span className="w-20 shrink-0 text-right">{item ? formatRupiah(lineUnitPrice(item, l.addon_option_ids) * l.quantity) : ''}</span>
              </li>
            )
          })}
        </ul>
      )}
      <p className="mt-2">
        <TextLink onClick={onAddMore}>+ Tambah menu</TextLink>
        {cart.length > 0 && <> <span className="text-text-muted">·</span> <TextLink onClick={onEmpty}>Kosongkan keranjang</TextLink></>}
      </p>
    </Bubble>
  )
}

function NoteEditor({ initial, name, onSave, onCancel }: {
  initial: string; name: string; onSave: (note: string | null) => void; onCancel: () => void
}) {
  const [note, setNote] = useState(initial)
  return (
    <form className="mt-1 space-y-1.5" onSubmit={(e) => { e.preventDefault(); onSave(note.trim() || null) }}>
      <input aria-label={`Catatan untuk dapur · ${name}`} value={note} onChange={(e) => setNote(e.target.value)} autoFocus
        placeholder="Mis. kurang manis, tanpa es" maxLength={200} enterKeyHint="done" autoComplete="off"
        className={`${inputClass} py-1.5 text-[12px]`} />
      <div className="flex gap-3">
        <TextLink type="submit">Simpan catatan</TextLink>
        <TextLink className="text-text-muted" onClick={onCancel}>Batal</TextLink>
      </div>
    </form>
  )
}

export function FulfillmentChoice({ value, deliveryFee, onPick }: {
  value: 'pickup' | 'delivery' | null; deliveryFee: number; onPick: (v: 'pickup' | 'delivery') => void
}) {
  return (
    <Bubble>
      <p className="mb-2">Mau diambil atau diantar?</p>
      <div className="grid grid-cols-2 gap-2">
        <Choice className="text-center" selected={value === 'pickup'} onClick={() => onPick('pickup')}>🛍 Ambil di outlet</Choice>
        <Choice className="text-center" selected={value === 'delivery'} onClick={() => onPick('delivery')}>
          🛵 Diantar{deliveryFee > 0 ? ` +${formatRupiah(deliveryFee)}` : ''}
        </Choice>
      </div>
    </Bubble>
  )
}

/** C8 table QR: eat here or take away; a takeaway order still carries the table. */
export function TableChoice({ value, takeaway = true, onPick }: {
  value: 'dine_in' | 'takeaway' | null; takeaway?: boolean; onPick: (v: 'dine_in' | 'takeaway') => void
}) {
  // C8b: an outlet without a static QRIS takes dine-in on the open bill only ("Bawa pulang" is paid first).
  return (
    <Bubble>
      <p className="mb-2">{takeaway ? 'Makan di sini atau dibawa pulang?' : 'Pesanan untuk makan di sini ya.'}</p>
      <div className={`grid gap-2 ${takeaway ? 'grid-cols-2' : 'grid-cols-1'}`}>
        <Choice className="text-center" selected={value === 'dine_in'} onClick={() => onPick('dine_in')}>🍽 Makan di sini</Choice>
        {takeaway && <Choice className="text-center" selected={value === 'takeaway'} onClick={() => onPick('takeaway')}>🛍 Bawa pulang</Choice>}
      </div>
    </Bubble>
  )
}

// C5 / C8 --------------------------------------------------------------------------------------------

export interface Details {
  name: string
  phone: string
  address: string
}

export function DetailsForm({ mode, initial, typedAddress, prefilled, remember, privacyUrl, error, onRemember, onClearSaved, onSubmit }: {
  mode: 'pickup' | 'delivery' | 'table'
  initial: Details
  /** C5: an address typed in the bottom text box ("Ketik alamat…") fills the address field. */
  typedAddress?: { text: string; seq: number }
  prefilled: boolean
  remember: boolean
  privacyUrl: string
  error: string | null
  onRemember: (on: boolean) => void
  onClearSaved: () => void
  onSubmit: (d: Details) => void
}) {
  const [d, setD] = useState<Details>(initial)
  const [touched, setTouched] = useState(false)
  const [addressSeq, setAddressSeq] = useState(typedAddress?.seq ?? 0)
  if (typedAddress && typedAddress.seq !== addressSeq) {
    setAddressSeq(typedAddress.seq)
    setD({ ...d, address: typedAddress.text.slice(0, 300) })
  }
  const needPhone = mode !== 'table'
  const needAddress = mode === 'delivery'
  const ok = d.name.trim() && (!needPhone || d.phone.trim()) && (!needAddress || d.address.trim())
  const fromPhone = (v: string, key: keyof Details) => prefilled && v === initial[key] && v !== ''
  if (mode === 'table') {
    return (
      <form className="max-w-[92%] space-y-2" onSubmit={(e) => { e.preventDefault(); setTouched(true); if (ok) onSubmit(d) }}>
        <Bubble>
          <Field label="Nama untuk dipanggil staf? (no HP tidak perlu)" hint={fromPhone(d.name, 'name') ? <FromPhone /> : undefined}>
            <input className={inputClass} value={d.name} maxLength={40} autoComplete="given-name"
              onChange={(e) => setD({ ...d, name: e.target.value })} />
          </Field>
          {touched && !d.name.trim() && <p className="mt-1 text-[12px] text-danger">Isi nama dulu ya, biar staf bisa memanggilmu.</p>}
          <p className="mt-2 text-[11px] text-primary">
            🔒 Nama hanya untuk pesanan ini dan dihapus setelah selesai.{' '}
            <a href={privacyUrl} target="_blank" rel="noreferrer" className="font-semibold text-primary">Kebijakan privasi ›</a>
          </p>
          {prefilled && <TextLink className="mt-1" onClick={onClearSaved}>Hapus data tersimpan</TextLink>}
        </Bubble>
        {error && <Bubble tone="danger">{error}</Bubble>}
        <Action type="submit">Lanjut ke ringkasan</Action>
      </form>
    )
  }
  return (
    <div className="max-w-[92%] space-y-2">
      <Bubble><p>Biar staf bisa menghubungi kamu, isi data di bawah ya.</p></Bubble>
      <Bubble tone="info">
        <p className="font-semibold">🔒 Privasi</p>
        <p className="mt-1 text-[12px]">
          Nama, no HP{needAddress ? ', dan alamat' : ''} dipakai hanya untuk pesanan ini, disimpan di server (Singapura), dan
          dihapus otomatis setelah pesanan selesai atau batal.
        </p>
        <a href={privacyUrl} target="_blank" rel="noreferrer" className="mt-1 inline-block text-[12px] font-semibold text-primary">
          Kebijakan privasi lengkap ›
        </a>
      </Bubble>
      <form className="space-y-2" onSubmit={(e) => { e.preventDefault(); setTouched(true); if (ok) onSubmit(d) }}>
        <Bubble>
          <div className="space-y-2.5">
            <Field label="Nama *" hint={fromPhone(d.name, 'name') ? <FromPhone /> : undefined}>
              <input className={inputClass} value={d.name} maxLength={60} autoComplete="name"
                onChange={(e) => setD({ ...d, name: e.target.value })} />
            </Field>
            <Field label="No HP * (tanpa OTP)" hint={fromPhone(d.phone, 'phone') ? <FromPhone /> : undefined}>
              <input className={inputClass} value={d.phone} inputMode="tel" autoComplete="tel" maxLength={20}
                onChange={(e) => setD({ ...d, phone: e.target.value })} />
            </Field>
            {needAddress && (
              <Field label="Alamat antar * (hanya delivery)" hint={fromPhone(d.address, 'address') ? <FromPhone /> : undefined}>
                <textarea className={inputClass} rows={2} value={d.address} maxLength={300} autoComplete="street-address"
                  onChange={(e) => setD({ ...d, address: e.target.value })} />
              </Field>
            )}
            {touched && !ok && <p className="text-[12px] text-danger">Lengkapi data yang bertanda * dulu ya.</p>}
            <label className="flex items-center gap-2 text-[12px]">
              <input type="checkbox" checked={remember} onChange={(e) => onRemember(e.target.checked)} />
              Ingat data di HP ini (tidak disimpan di server)
            </label>
            {prefilled && <TextLink onClick={onClearSaved}>Hapus data tersimpan</TextLink>}
          </div>
        </Bubble>
        {error && <Bubble tone="danger">{error}</Bubble>}
        <Action type="submit">Lanjut ke ringkasan</Action>
      </form>
    </div>
  )
}

function maskPhone(phone: string): string {
  const digits = phone.replace(/\D/g, '')
  return digits.length >= 8 ? `${digits.slice(0, 4)}-xxxx-${digits.slice(-3)}` : phone
}

export function SummaryCard({ quote, mode, details, tableName, tableType = 'dine_in', openBill = false, items, onEdit }: {
  quote: ChatQuote | null; mode: 'pickup' | 'delivery' | 'table'; details: Details; tableName: string | null
  tableType?: 'dine_in' | 'takeaway'
  /** C8b: the order goes on the table's open bill; PB1 is counted once on the bill, paid at the counter. */
  openBill?: boolean
  items: string[]; onEdit: () => void
}) {
  if (openBill) {
    return (
      <Bubble>
        <p className="mb-1 font-semibold">Ringkasan pesanan</p>
        <p className="mb-1">Makan di sini · {tableName} · a.n. {details.name}</p>
        <ul className="mb-2 text-[12px] text-text-muted">{items.map((t, i) => <li key={i}>{t}</li>)}</ul>
        {quote ? (
          <p className="text-[12px]">Subtotal {formatRupiah(quote.subtotal)} · masuk bill {tableName}</p>
        ) : (
          <p className="text-[12px] text-text-muted">Menghitung total…</p>
        )}
        <p className="mt-2 rounded-lg bg-page px-2 py-1.5 text-[12px]">🧾 Bayar di kasir setelah selesai — tidak perlu bayar sekarang</p>
      </Bubble>
    )
  }
  return (
    <Bubble>
      <p className="mb-1 font-semibold">Ringkasan pesanan</p>
      {mode === 'table' && (
        <p className="mb-1">{tableType === 'takeaway' ? 'Takeaway' : 'Dine-in'} · {tableName} · a.n. {details.name}</p>
      )}
      <ul className="mb-2 text-[12px] text-text-muted">{items.map((t, i) => <li key={i}>{t}</li>)}</ul>
      {quote ? (
        <dl className="space-y-0.5 text-[12px]">
          <Row label="Subtotal" value={formatRupiah(quote.subtotal)} />
          {quote.pb1_amount > 0 && <Row label={`PB1 ${(quote.pb1_rate_bps ?? 0) / 100}%`} value={formatRupiah(quote.pb1_amount)} />}
          {quote.delivery_fee > 0 && <Row label="Ongkir (tidak kena PB1)" value={formatRupiah(quote.delivery_fee)} />}
          <div className="flex justify-between pt-1 text-[14px] font-bold"><dt>Total</dt><dd>{formatRupiah(quote.total)}</dd></div>
        </dl>
      ) : (
        <p className="text-[12px] text-text-muted">Menghitung total…</p>
      )}
      {mode !== 'table' && (
        <p className="mt-2 text-[11px] text-text-muted">
          {mode === 'delivery' ? `Delivery → ${details.address} · ` : 'Ambil di outlet · '}
          {details.name} · {maskPhone(details.phone)}{' '}
          <TextLink className="text-[11px]" onClick={onEdit}>(ubah)</TextLink>
        </p>
      )}
    </Bubble>
  )
}

function Row({ label, value }: { label: string; value: string }) {
  return <div className="flex justify-between"><dt>{label}</dt><dd>{value}</dd></div>
}
