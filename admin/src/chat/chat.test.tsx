import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '../lib/api'
import { todayIn } from '../lib/format'
import { fakeApi } from '../test/fakes'
import { ChatScreens, type HashLocation } from './ChatApp'
import type { ChatMenuItem, OrderStatus } from './types'

const SLUG = 'kopi-senja-dago'
const O = `/public/o/${SLUG}`
const TOKEN = 'tok_m05_0123456789abcdef'
const T = `/public/t/${TOKEN}`
const TODAY = todayIn('Asia/Jakarta')

const OUTLET = {
  name: 'Kopi Senja – Dago', short_name: 'KS', timezone: 'Asia/Jakarta',
  opening_hours: [1, 2, 3, 4, 5, 6, 7].map((weekday) => ({ weekday, opens_at: '08:00', closes_at: '22:00' })),
  is_open_now: true,
}
const PRIVACY = { version: '2026-11-20', url: '/privasi' }
const PAGE_O = { outlet: OUTLET, reservations_enabled: true, web_ordering: true, delivery_fee: 10000, agent_enabled: false, privacy_notice: PRIVACY }
const PAGE_T = { outlet: OUTLET, table: { name: 'M05', area: 'Indoor' }, web_ordering: true, agent_enabled: false, privacy_notice: PRIVACY }
const SESSION = { step: 'main_menu', cart: { lines: [] }, fulfillment: null, last_activity_at: null, cart_expired: false }

const KOPI: ChatMenuItem = {
  product_id: 'p-kopi', name: 'Es Kopi Susu Senja', category: 'Kopi', description: 'Espresso, susu, gula aren',
  is_owner_pick: true, price: 25000, photo_url: null, sold_out: false, sold_out_reason: null,
  addon_groups: [{
    id: 'g-susu', name: 'Pilih susu', selection: 'single', is_required: true,
    options: [
      { id: 'o-segar', name: 'Susu segar', price: 0, available: true },
      { id: 'o-oat', name: 'Oat milk', price: 5000, available: true },
    ],
  }],
}
const AMERICANO: ChatMenuItem = { ...KOPI, product_id: 'p-americano', name: 'Americano', description: null, addon_groups: [], price: 22000, is_owner_pick: false }
const CROISSANT: ChatMenuItem = { ...AMERICANO, product_id: 'p-cro', name: 'Croissant Butter', category: 'Makanan', sold_out: true }
const MENU = [KOPI, AMERICANO, CROISSANT]
const QUOTE = { lines: [], subtotal: 30000, pb1_rate_bps: 1000, pb1_amount: 3000, delivery_fee: 0, total: 33000 }

function status(over: Partial<OrderStatus> = {}): OrderStatus {
  return {
    id: 'ord-1', order_no: '#A-1050', created_at: '2026-11-21T05:41:00Z', fulfillment: 'pickup', customer_name: 'Rina',
    delivery_address: null, note: null, status: 'pending_payment', payment_status: 'unpaid', claimed_at: null,
    pay_by: '2026-11-21T05:56:00Z', items: [{ name: 'Es Kopi Susu Senja', quantity: 1, addons: ['Oat milk'], note: 'kurang manis', line_total: 30000 }],
    subtotal: 30000, pb1_amount: 3000, delivery_fee: 0, total: 33000, reject_reason: null, cancel_reason: null,
    events: [{ status: 'pending_payment', at: '2026-11-21T05:41:00Z' }], timezone: 'Asia/Jakarta', ...over,
  }
}

function memoryLocation(initial = ''): HashLocation & { value: string } {
  const loc = { value: initial, read: () => loc.value, write: (h: string) => { loc.value = h }, href: (h: string) => `https://x.test/o${h}` }
  return loc
}

function renderChat(routes: Record<string, unknown>, scope: 'o' | 't' = 'o', location = memoryLocation()) {
  const base = scope === 'o' ? O : T
  const api = fakeApi({
    [`GET ${base}`]: scope === 'o' ? PAGE_O : PAGE_T,
    [`GET ${base}/menu`]: MENU,
    [`GET ${base}/chat-session`]: SESSION,
    [`PUT ${base}/chat-session`]: SESSION,
    [`POST ${base}/orders/status`]: [],
    ...routes,
  })
  const view = render(<ChatScreens api={api} apiBaseUrl="https://api.test"
    scope={scope === 'o' ? { kind: 'o', slug: SLUG } : { kind: 't', token: TOKEN }} location={location} />)
  return { api, location, unmount: view.unmount }
}

beforeEach(() => {
  localStorage.clear()
  URL.createObjectURL = vi.fn(() => 'blob:qris')
  URL.revokeObjectURL = vi.fn()
})

describe('C1 / C8 main menu', () => {
  it('shows the outlet greeting with reservations, and the header hours', async () => {
    renderChat({})
    expect(await screen.findByText(/Selamat datang di Kopi Senja – Dago/)).toBeInTheDocument()
    expect(screen.getByText('Buka · 08.00–22.00 · biasanya balas instan')).toBeInTheDocument()
    for (const label of [/Pesan$/, /Rekomendasi/, /Reservasi meja/, /Reservasi Saya/]) {
      expect(screen.getByRole('button', { name: label })).toBeInTheDocument()
    }
  })

  it('table QR: table greeting, only Pesan and Rekomendasi', async () => {
    renderChat({}, 't')
    expect(await screen.findByText(/Kamu di Meja 05 Kopi Senja – Dago/)).toBeInTheDocument()
    expect(screen.getByText('Meja 05 · Indoor · dine-in')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /Reservasi/ })).not.toBeInTheDocument()
  })

  it('an old link shows friendly copy and nothing technical (C13)', async () => {
    renderChat({ [`GET ${O}`]: new ApiError(404, 'outlet_link_invalid', 'gone') })
    expect(await screen.findByText('Waduh, halamannya tidak ketemu 🙏')).toBeInTheDocument()
    expect(document.body.textContent).not.toMatch(/outlet_link_invalid|404|\/o\//)
  })

  it('a replaced table QR shows its own card', async () => {
    renderChat({ [`GET ${T}`]: new ApiError(404, 'table_qr_invalid', 'gone') }, 't')
    expect(await screen.findByText('QR ini sudah tidak bisa dipakai')).toBeInTheDocument()
  })

  it('an idle cart comes back empty with a card (C13)', async () => {
    renderChat({ [`GET ${O}/chat-session`]: { ...SESSION, cart_expired: true } })
    expect(await screen.findByText('Keranjangmu sudah kosong lagi')).toBeInTheDocument()
  })

  it('Pesanan Saya appears while this phone has an active order', async () => {
    localStorage.setItem('thinker.chat.orders.v1', JSON.stringify({
      [`o:${SLUG}`]: [{ order_id: 'ord-1', access_key: 'k'.repeat(40), order_no: '#A-1050', saved_at: new Date().toISOString() }],
    }))
    renderChat({ [`POST ${O}/orders/status`]: [{ order_id: 'ord-1', order_no: '#A-1050', fulfillment: 'delivery',
      status: 'preparing', payment_status: 'paid', total: 102400, created_at: '2026-11-21T05:41:00Z' }] })
    expect(await screen.findByRole('button', { name: /Pesanan Saya · #A-1050 disiapkan/ })).toBeInTheDocument()
  })
})

describe('C2–C6 ordering from the outlet link', () => {
  it('menu → sheet (required choice + note) → cart → pickup → details → summary → Pesan & bayar', async () => {
    const user = userEvent.setup()
    const { api, location } = renderChat({
      [`POST ${O}/quote`]: QUOTE,
      [`POST ${O}/orders`]: { order_id: 'ord-1', access_key: 'echo', order_no: '#A-1050', status: 'pending_payment',
        payment_status: 'unpaid', subtotal: 30000, pb1_amount: 3000, delivery_fee: 0, total: 33000, pay_by: '2026-11-21T05:56:00Z' },
      [`GET ${O}/orders/ord-1`]: status(),
      [`BLOB ${O}/orders/ord-1/qris`]: new Blob(['png']),
    })
    await user.click(await screen.findByRole('button', { name: /Pesan$/ }))
    const menu = await screen.findByRole('list', { name: 'Menu' })
    expect(within(menu).getByText('Habis')).toBeInTheDocument()
    expect(within(menu).queryByRole('button', { name: 'Tambah Croissant Butter' })).not.toBeInTheDocument()
    await user.click(within(menu).getByRole('button', { name: 'Tambah Es Kopi Susu Senja' }))

    // C3 sheet. AC2.3: the required group must be answered first.
    const sheet = screen.getByRole('dialog', { name: 'Es Kopi Susu Senja' })
    expect(within(sheet).getByText('Wajib · pilih 1')).toBeInTheDocument()
    expect(within(sheet).getByRole('button', { name: 'Pilih susu dulu' })).toBeDisabled()
    await user.click(screen.getByRole('radio', { name: /Oat milk/ }))
    // The kitchen note sits with the add-ons, not in the chat box.
    await user.type(screen.getByRole('textbox', { name: 'Catatan untuk dapur' }), 'kurang manis')
    await user.click(screen.getByRole('button', { name: 'Tambah ke keranjang · Rp 30.000' }))
    expect(await screen.findByText(/Masuk keranjang: 1× Es Kopi Susu Senja \(Oat milk\) · ✎ kurang manis — Rp 30.000/)).toBeInTheDocument()
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: /3?1 item · Rp 30.000/ }))
    await user.click(await screen.findByRole('button', { name: /Ambil di outlet/ }))
    expect(screen.getByText(/dihapus otomatis setelah pesanan selesai atau batal/)).toBeInTheDocument()
    await user.type(screen.getByLabelText('Nama *'), 'Rina')
    await user.type(screen.getByLabelText('No HP * (tanpa OTP)'), '0812-3456-7221')
    await user.click(screen.getByRole('button', { name: 'Lanjut ke ringkasan' }))
    expect(await screen.findByText('Rp 33.000')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: /Pesan & bayar · Rp 33.000/ }))
    await waitFor(() => expect(api.calls.some(([m, p]) => m === 'POST' && p === `${O}/orders`)).toBe(true))
    const call = vi.mocked(api.post).mock.calls.find(([p]) => p === `${O}/orders`)!
    expect(call[1]).toEqual({
      items: [{ product_id: 'p-kopi', quantity: 1, addon_option_ids: ['o-oat'], note: 'kurang manis' }],
      fulfillment: 'pickup', privacy_notice_version: '2026-11-20', expected_total: 33000,
      customer: { name: 'Rina', phone: '0812-3456-7221' },
    })
    const headers = call[2] as Record<string, string>
    expect(headers['X-Order-Key'].length).toBeGreaterThanOrEqual(32)
    expect(headers['Idempotency-Key'].length).toBeGreaterThanOrEqual(32)
    expect(headers['X-Chat-Session']).toBeTruthy()

    // C6: exact total, deadline, and the fragment to come back to the order.
    expect(await screen.findByText(/Pesanan #A-1050 dibuat · 1 item · pickup/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Saya sudah bayar' })).toBeInTheDocument()
    expect(screen.getByText(/Bayar sebelum 12:56 \(15 menit\)/)).toBeInTheDocument()
    expect(location.value).toContain('order=ord-1')
  })

  it('a lost connection retries with the same keys, so only one order is made', async () => {
    const user = userEvent.setup()
    localStorage.setItem('thinker.chat.details.v1', JSON.stringify({ name: 'Rina', phone: '081234567221', address: '' }))
    const { api } = renderChat({
      [`GET ${O}/chat-session`]: { ...SESSION, step: 'summary', fulfillment: 'pickup',
        cart: { lines: [{ product_id: 'p-americano', quantity: 1, addon_option_ids: [], note: null }] } },
      [`POST ${O}/quote`]: QUOTE,
      [`POST ${O}/orders`]: new ApiError(0, 'network_error', 'x'),
    })
    await user.click(await screen.findByRole('button', { name: /Ambil di outlet/ }))
    expect(screen.getAllByText('dari HP ini')).toHaveLength(2) // name + phone prefilled from this phone
    await user.click(screen.getByRole('button', { name: 'Lanjut ke ringkasan' }))
    await user.click(await screen.findByRole('button', { name: /Pesan & bayar · Rp 33.000/ }))
    expect(await screen.findByText(/Sinyalnya lagi putus-putus/)).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Coba lagi' }))
    await waitFor(() => expect(vi.mocked(api.post).mock.calls.filter(([p]) => p === `${O}/orders`)).toHaveLength(2))
    const [first, second] = vi.mocked(api.post).mock.calls.filter(([p]) => p === `${O}/orders`)
    expect(second[2]).toEqual(first[2])
  })

  it('an item that sold out at confirm is named, and can be removed (C6)', async () => {
    const user = userEvent.setup()
    localStorage.setItem('thinker.chat.details.v1', JSON.stringify({ name: 'Rina', phone: '081234567221', address: '' }))
    renderChat({
      [`GET ${O}/chat-session`]: { ...SESSION, step: 'cart', fulfillment: 'pickup', cart: { lines: [
        { product_id: 'p-americano', quantity: 1, addon_option_ids: [], note: null },
        { product_id: 'p-kopi', quantity: 1, addon_option_ids: ['o-segar'], note: null },
      ] } },
      [`POST ${O}/quote`]: QUOTE,
      [`POST ${O}/orders`]: new ApiError(409, 'item_sold_out', 'x', { product_id: 'p-americano', name: 'Americano' }),
    })
    await user.click(await screen.findByRole('button', { name: /Ambil di outlet/ }))
    await user.click(screen.getByRole('button', { name: 'Lanjut ke ringkasan' }))
    await user.click(await screen.findByRole('button', { name: /Pesan & bayar/ }))
    expect(await screen.findByText(/Yah, Americano baru saja habis/)).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Hapus item & lanjut' }))
    await waitFor(() => expect(screen.queryByText(/1× Americano/)).not.toBeInTheDocument())
  })

  it('no static QRIS: menu without add buttons and the kasir note (C13)', async () => {
    const user = userEvent.setup()
    renderChat({ [`GET ${O}`]: { ...PAGE_O, web_ordering: false } })
    await user.click(await screen.findByRole('button', { name: /Pesan$/ }))
    expect(await screen.findByText(/pesanan dilayani langsung di kasir/)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /^Tambah / })).not.toBeInTheDocument()
  })

  it('C3b: a menu without add-ons opens the sheet with a placeholder, note and quantity', async () => {
    const user = userEvent.setup()
    renderChat({})
    await user.click(await screen.findByRole('button', { name: /Pesan$/ }))
    await user.click(await screen.findByRole('button', { name: 'Tambah Americano' }))
    const sheet = screen.getByRole('dialog', { name: 'Americano' })
    expect(within(sheet).getByText(/Belum ada add-on untuk menu ini/)).toBeInTheDocument()
    expect(within(sheet).queryByRole('checkbox')).not.toBeInTheDocument()
    await user.type(within(sheet).getByRole('textbox', { name: 'Catatan untuk dapur' }), 'kurang manis')
    await user.click(within(sheet).getByRole('button', { name: 'Tambah lagi Americano' }))
    await user.click(within(sheet).getByRole('button', { name: 'Tambah ke keranjang · Rp 44.000' }))
    expect(await screen.findByText(/Masuk keranjang: 2× Americano · ✎ kurang manis — Rp 44.000/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /2 item · Rp 44.000/ })).toBeInTheDocument()
  })

  it('C3: closing the sheet (✕, Escape, tap outside) leaves the cart as it was', async () => {
    const user = userEvent.setup()
    renderChat({})
    await user.click(await screen.findByRole('button', { name: /Pesan$/ }))
    await user.click(await screen.findByRole('button', { name: 'Tambah Es Kopi Susu Senja' }))
    await user.click(screen.getByRole('radio', { name: /Oat milk/ }))
    await user.click(screen.getByRole('button', { name: 'Tutup' }))
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Tambah Es Kopi Susu Senja' }))
    // A new sheet starts fresh: the required choice is empty again.
    expect(screen.getByRole('radio', { name: /Oat milk/ })).toHaveAttribute('aria-checked', 'false')
    await user.keyboard('{Escape}')
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    await user.click(screen.getByText('Americano'))
    await user.click(screen.getByRole('button', { name: 'Tutup detail menu' }))
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(screen.queryByText(/Masuk keranjang/)).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /Lihat keranjang/ })).not.toBeInTheDocument()
  })

  it('C3: optional add-ons stop at "maks n" and sold-out options cannot be picked', async () => {
    const user = userEvent.setup()
    const CHICKEN: ChatMenuItem = {
      ...KOPI, product_id: 'p-chicken', name: 'Italian Chicken', category: 'Makanan', description: null, price: 45000,
      addon_groups: [
        { id: 'g-ayam', name: 'Pilihan ayam', selection: 'single', is_required: true, options: [
          { id: 'o-paha', name: 'Paha', price: 0, available: true }, { id: 'o-dada', name: 'Dada', price: 0, available: true }] },
        { id: 'g-add', name: 'Add on', selection: 'multiple', is_required: false, max_select: 2, options: [
          { id: 'o-jamur', name: 'Jamur', price: 5000, available: true }, { id: 'o-keju', name: 'Keju', price: 6000, available: true },
          { id: 'o-ayam', name: 'Ayam', price: 10000, available: true }, { id: 'o-nasi', name: 'Nasi', price: 5000, available: false }] },
      ],
    }
    renderChat({ [`GET ${O}/menu`]: [CHICKEN] })
    await user.click(await screen.findByRole('button', { name: /Pesan$/ }))
    await user.click(await screen.findByRole('button', { name: 'Tambah Italian Chicken' }))
    expect(screen.getByRole('button', { name: 'Pilih ayam dulu' })).toBeDisabled()
    expect(screen.getByText('Opsional · maks 2')).toBeInTheDocument()
    expect(screen.getByRole('checkbox', { name: /Nasi · habis/ })).toBeDisabled()
    await user.click(screen.getByRole('radio', { name: /Paha/ }))
    await user.click(screen.getByRole('checkbox', { name: /Jamur/ }))
    await user.click(screen.getByRole('checkbox', { name: /Keju/ }))
    expect(screen.getByRole('checkbox', { name: /Ayam/ })).toBeDisabled()
    await user.click(screen.getByRole('button', { name: 'Tambah ke keranjang · Rp 56.000' }))
    expect(await screen.findByText(/Masuk keranjang: 1× Italian Chicken \(Paha, Jamur, Keju\) — Rp 56.000/)).toBeInTheDocument()
  })

  it('C2: for a menu without add-ons the card stepper adds one more and takes it off again', async () => {
    const user = userEvent.setup()
    renderChat({})
    await user.click(await screen.findByRole('button', { name: /Pesan$/ }))
    await user.click(await screen.findByRole('button', { name: 'Tambah Americano' }))
    await user.click(screen.getByRole('button', { name: 'Tambah ke keranjang · Rp 22.000' }))
    const stepper = await screen.findByRole('group', { name: 'Jumlah Americano' })
    expect(stepper).toHaveTextContent('1')
    await user.click(within(stepper).getByRole('button', { name: 'Tambah lagi Americano' }))
    expect(stepper).toHaveTextContent('2')
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: /2 item · Rp 44.000/ })).toBeInTheDocument()
    await user.click(within(stepper).getByRole('button', { name: 'Kurangi Americano' }))
    await user.click(within(screen.getByRole('group', { name: 'Jumlah Americano' })).getByRole('button', { name: 'Kurangi Americano' }))
    expect(await screen.findByRole('button', { name: 'Tambah Americano' })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /Lihat keranjang/ })).not.toBeInTheDocument()
  })

  it('C3c: "+" on a menu with add-ons lets a friend order it again with other add-ons (new line)', async () => {
    const user = userEvent.setup()
    renderChat({})
    await user.click(await screen.findByRole('button', { name: /Pesan$/ }))
    await user.click(await screen.findByRole('button', { name: 'Tambah Es Kopi Susu Senja' }))
    await user.click(screen.getByRole('radio', { name: /Oat milk/ }))
    await user.click(screen.getByRole('button', { name: 'Tambah ke keranjang · Rp 30.000' }))
    const card = await screen.findByRole('group', { name: 'Jumlah Es Kopi Susu Senja' })

    // "+" does not repeat the last choice silently: C3c lists what is in the cart.
    await user.click(within(card).getByRole('button', { name: 'Tambah lagi Es Kopi Susu Senja' }))
    let sheet = screen.getByRole('dialog', { name: 'Es Kopi Susu Senja' })
    expect(within(sheet).getByText('Sudah 1 di keranjang')).toBeInTheDocument()
    expect(within(sheet).getByText('1 kombinasi')).toBeInTheDocument()
    expect(card).toHaveTextContent('1')

    // "+ Pesan dengan pilihan lain" → an empty C3 → a second line.
    await user.click(within(sheet).getByRole('button', { name: '+ Pesan dengan pilihan lain' }))
    sheet = screen.getByRole('dialog', { name: 'Es Kopi Susu Senja' })
    expect(within(sheet).getByRole('radio', { name: /Oat milk/ })).toHaveAttribute('aria-checked', 'false')
    await user.click(within(sheet).getByRole('radio', { name: /Susu segar/ }))
    await user.click(within(sheet).getByRole('button', { name: 'Tambah ke keranjang · Rp 25.000' }))
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(screen.getByRole('group', { name: 'Jumlah Es Kopi Susu Senja' })).toHaveTextContent('2')
    expect(screen.getByRole('button', { name: /2 item · Rp 55.000/ })).toBeInTheDocument()

    // Each line has its own stepper in C3c: the same combination again, or one taken off.
    await user.click(within(screen.getByRole('group', { name: 'Jumlah Es Kopi Susu Senja' })).getByRole('button', { name: 'Kurangi Es Kopi Susu Senja' }))
    sheet = screen.getByRole('dialog', { name: 'Es Kopi Susu Senja' })
    expect(within(sheet).getByText('2 kombinasi')).toBeInTheDocument()
    await user.click(within(sheet).getByRole('button', { name: 'Tambah lagi Es Kopi Susu Senja (Oat milk)' }))
    expect(screen.getByRole('button', { name: /3 item · Rp 85.000/ })).toBeInTheDocument()
    await user.click(within(sheet).getByRole('button', { name: 'Kurangi Es Kopi Susu Senja (Susu segar)' }))
    expect(within(sheet).getByText('1 kombinasi')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /2 item · Rp 60.000/ })).toBeInTheDocument()

    // Taking the last line off closes the sheet; the card is back to "+ Tambah".
    await user.click(within(sheet).getByRole('button', { name: 'Kurangi Es Kopi Susu Senja (Oat milk)' }))
    await user.click(within(sheet).getByRole('button', { name: 'Kurangi Es Kopi Susu Senja (Oat milk)' }))
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Tambah Es Kopi Susu Senja' })).toBeInTheDocument()
  })

  it('each cart line has "✎ + Catatan" to write or change its note (Q3)', async () => {
    const user = userEvent.setup()
    renderChat({ [`POST ${O}/quote`]: QUOTE })
    await user.click(await screen.findByRole('button', { name: /Pesan$/ }))
    await user.click(await screen.findByRole('button', { name: 'Tambah Americano' }))
    await user.click(screen.getByRole('button', { name: 'Tambah ke keranjang · Rp 22.000' }))
    // Tapping the card again opens a new sheet: another note makes a second line.
    await user.click(within(await screen.findByRole('list', { name: 'Menu' })).getByText('Americano'))
    await user.type(screen.getByRole('textbox', { name: 'Catatan untuk dapur' }), 'tanpa es')
    await user.click(screen.getByRole('button', { name: 'Tambah ke keranjang · Rp 22.000' }))
    await user.click(screen.getByRole('button', { name: /Lihat keranjang/ }))
    await user.click(await screen.findByRole('button', { name: 'Tambah catatan Americano' }))
    await user.type(screen.getByRole('textbox', { name: 'Catatan untuk dapur · Americano' }), 'kurang manis')
    await user.click(screen.getByRole('button', { name: 'Simpan catatan' }))
    expect(await screen.findByRole('button', { name: 'Ubah catatan Americano: kurang manis' })).toBeInTheDocument()
    // Changing it to the same note as the other line joins the two lines.
    await user.click(screen.getByRole('button', { name: 'Ubah catatan Americano: kurang manis' }))
    const box = screen.getByRole('textbox', { name: 'Catatan untuk dapur · Americano' })
    await user.clear(box)
    await user.type(box, 'tanpa es{Enter}')
    await waitFor(() => expect(screen.getAllByRole('button', { name: /catatan Americano/ })).toHaveLength(1))
    expect(screen.getByRole('button', { name: 'Ubah catatan Americano: tanpa es' })).toBeInTheDocument()
  })

  it('typing "menu" returns to the main menu and keeps the cart', async () => {
    const user = userEvent.setup()
    renderChat({})
    await user.click(await screen.findByRole('button', { name: /Pesan$/ }))
    await user.click(await screen.findByRole('button', { name: 'Tambah Americano' }))
    await user.click(screen.getByRole('button', { name: 'Tambah ke keranjang · Rp 22.000' }))
    await user.type(screen.getByRole('textbox', { name: 'Ketik pesan' }), 'menu{Enter}')
    expect(await screen.findByText(/Mau ngapain hari ini\?/)).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: /Pesan$/ }))
    expect(await screen.findByRole('group', { name: 'Jumlah Americano' })).toHaveTextContent('1')
  })
})

describe('C8 table order', () => {
  it('asks only a name and sends it with the privacy notice version', async () => {
    const user = userEvent.setup()
    const { api } = renderChat({
      [`GET ${T}/chat-session`]: { ...SESSION, step: 'cart', cart: { lines: [{ product_id: 'p-americano', quantity: 2, addon_option_ids: [], note: null }] } },
      [`POST ${T}/quote`]: { ...QUOTE, subtotal: 44000, pb1_amount: 4400, total: 48400 },
      [`POST ${T}/orders`]: new ApiError(409, 'web_ordering_unavailable', 'x'),
    }, 't')
    await user.click(await screen.findByRole('button', { name: '🍽 Makan di sini' }))
    expect(screen.queryByLabelText(/No HP/)).not.toBeInTheDocument()
    await user.type(screen.getByLabelText(/Nama untuk dipanggil staf/), 'Rina')
    await user.click(screen.getByRole('button', { name: 'Lanjut ke ringkasan' }))
    expect(await screen.findByText('Dine-in · Meja 05 · a.n. Rina')).toBeInTheDocument()
    await user.click(await screen.findByRole('button', { name: /Pesan & bayar · Rp 48.400/ }))
    await waitFor(() => expect(vi.mocked(api.post).mock.calls.some(([p]) => p === `${T}/orders`)).toBe(true))
    const call = vi.mocked(api.post).mock.calls.find(([p]) => p === `${T}/orders`)!
    expect(call[1]).toMatchObject({ customer_name: 'Rina', privacy_notice_version: '2026-11-20', expected_total: 48400 })
    expect(await screen.findByText(/pesanan dilayani langsung di kasir/)).toBeInTheDocument()
  })

  it('"Bawa pulang" sends a takeaway order that keeps the table', async () => {
    const user = userEvent.setup()
    const { api } = renderChat({
      [`GET ${T}/chat-session`]: { ...SESSION, step: 'cart', cart: { lines: [{ product_id: 'p-americano', quantity: 1, addon_option_ids: [], note: null }] } },
      [`POST ${T}/quote`]: { ...QUOTE, subtotal: 22000, pb1_amount: 2200, total: 24200 },
      [`POST ${T}/orders`]: new ApiError(409, 'web_ordering_unavailable', 'x'),
    }, 't')
    expect(await screen.findByText('Makan di sini atau dibawa pulang?')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: '🛍 Bawa pulang' }))
    await user.type(screen.getByLabelText(/Nama untuk dipanggil staf/), 'Rina')
    await user.click(screen.getByRole('button', { name: 'Lanjut ke ringkasan' }))
    expect(await screen.findByText('Takeaway · Meja 05 · a.n. Rina')).toBeInTheDocument()
    await user.click(await screen.findByRole('button', { name: /Pesan & bayar · Rp 24.200/ }))
    await waitFor(() => expect(vi.mocked(api.post).mock.calls.some(([p]) => p === `${T}/orders`)).toBe(true))
    const call = vi.mocked(api.post).mock.calls.find(([p]) => p === `${T}/orders`)!
    expect(call[1]).toMatchObject({ fulfillment: 'takeaway', customer_name: 'Rina' })
  })
})

describe('C8b / C7b / C7c table QR on the open bill (PRD v0.24)', () => {
  const PAGE_BILL = { ...PAGE_T, table_qr_flow: 'open_bill', takeaway_available: false }
  const saved = '#order=ord-1&key=' + 'k'.repeat(40) + '&no=%23A-1061'
  const waiting = (over: Partial<OrderStatus> = {}) => status({ order_no: '#A-1061', fulfillment: 'dine_in', status: 'pending_acceptance',
    flow: 'open_bill', on_bill: false, accepted_at: null, subtotal: 44000, pb1_amount: 4400, total: 48400,
    items: [{ name: 'Americano', quantity: 2, addons: [], note: null, line_total: 44000 }],
    events: [{ status: 'pending_acceptance', at: '2026-11-21T05:41:00Z' }], ...over })

  it('greets with "bayar di kasir", hides Bawa pulang without QRIS, and sends with Kirim pesanan', async () => {
    const user = userEvent.setup()
    const { api } = renderChat({
      [`GET ${T}`]: PAGE_BILL,
      [`GET ${T}/chat-session`]: { ...SESSION, step: 'cart', cart: { lines: [{ product_id: 'p-americano', quantity: 2, addon_option_ids: [], note: null }] } },
      [`POST ${T}/quote`]: { ...QUOTE, subtotal: 44000, pb1_amount: 4400, total: 48400 },
      [`POST ${T}/orders`]: { order_id: 'ord-1', access_key: 'echo', order_no: '#A-1061', status: 'pending_acceptance',
        payment_status: 'unpaid', subtotal: 44000, pb1_amount: 4400, delivery_fee: 0, total: 48400, pay_by: '2026-11-21T05:56:00Z', flow: 'open_bill' },
      [`GET ${T}/orders/ord-1`]: waiting(),
    }, 't')
    expect(await screen.findByText('Pesanan untuk makan di sini ya.')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: '🛍 Bawa pulang' })).not.toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: '🍽 Makan di sini' }))
    await user.type(screen.getByLabelText(/Nama untuk dipanggil staf/), 'Rina')
    await user.click(screen.getByRole('button', { name: 'Lanjut ke ringkasan' }))
    expect(await screen.findByText('Makan di sini · Meja 05 · a.n. Rina')).toBeInTheDocument()
    expect(await screen.findByText('Subtotal Rp 44.000 · masuk bill Meja 05')).toBeInTheDocument()
    expect(screen.getByText('🧾 Bayar di kasir setelah selesai — tidak perlu bayar sekarang')).toBeInTheDocument()
    await user.click(await screen.findByRole('button', { name: /Kirim pesanan · Rp 44.000/ }))
    await waitFor(() => expect(vi.mocked(api.post).mock.calls.some(([p]) => p === `${T}/orders`)).toBe(true))
    const call = vi.mocked(api.post).mock.calls.find(([p]) => p === `${T}/orders`)!
    expect(call[1]).toMatchObject({ fulfillment: 'dine_in', customer_name: 'Rina' })
    expect(await screen.findByText(/Menunggu staf menerima pesananmu/)).toBeInTheDocument()
    expect(screen.queryByText('Saya sudah bayar')).not.toBeInTheDocument()
    expect(screen.queryByAltText('QRIS outlet')).not.toBeInTheDocument()
  })

  it('the greeting says the order goes on the table bill', async () => {
    renderChat({ [`GET ${T}`]: PAGE_BILL }, 't')
    expect(await screen.findByText(/staf cek dulu lalu pesanan masuk bill meja\. Bayar di kasir setelah selesai makan\./)).toBeInTheDocument()
  })

  it('can be cancelled until staff accept it', async () => {
    const user = userEvent.setup()
    const { api } = renderChat({
      [`GET ${T}`]: PAGE_BILL,
      [`GET ${T}/orders/ord-1`]: waiting(),
      [`POST ${T}/orders/ord-1/cancel`]: waiting({ status: 'cancelled', cancel_reason: 'Dibatalkan pelanggan dari web chat' }),
    }, 't', memoryLocation(saved))
    expect(await screen.findByText('Pesanan #A-1061')).toBeInTheDocument()
    expect(screen.getByText(/Makan di sini · Meja 05 · 2 item · Rp 44.000 · masuk bill/)).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Batalkan pesanan' }))
    await waitFor(() => expect(api.calls).toContainEqual(['POST', `${T}/orders/ord-1/cancel`, {}]))
    expect(await screen.findByText('Pesanan #A-1061 sudah dibatalkan.')).toBeInTheDocument()
  })

  it('accepted: the timeline says it is on the bill and the table bill is shown (C7c)', async () => {
    renderChat({
      [`GET ${T}`]: PAGE_BILL,
      [`GET ${T}/orders/ord-1`]: waiting({ status: 'preparing', on_bill: true, accepted_at: '2026-11-21T05:43:00Z',
        events: [{ status: 'pending_acceptance', at: '2026-11-21T05:41:00Z' }, { status: 'confirmed', at: '2026-11-21T05:43:00Z' },
          { status: 'preparing', at: '2026-11-21T05:44:00Z' }] }),
      [`GET ${T}/bill`]: { status: 'open', opened_at: '2026-11-21T05:30:00Z', order_count: 2, timezone: 'Asia/Jakarta',
        items: [{ name: 'Americano', quantity: 2, addons: [], line_total: 44000 }, { name: 'Nasi Goreng', quantity: 1, addons: ['Telur'], line_total: 38000 }],
        subtotal: 82000, pb1_amount: 8200, total: 90200, paid_amount: 0, remaining: 90200 },
    }, 't', memoryLocation(saved))
    const timeline = await screen.findByRole('list', { name: 'Status pesanan' })
    expect(within(timeline).getByText('Diterima staf · masuk bill')).toBeInTheDocument()
    expect(within(timeline).getByText('Diantar · bayar di kasir saat selesai')).toBeInTheDocument()
    expect(await screen.findByText('🧾 Bill Meja 05')).toBeInTheDocument()
    const items = screen.getByRole('list', { name: 'Isi bill meja' })
    expect(within(items).getByText('1× Nasi Goreng + Telur')).toBeInTheDocument()
    expect(screen.getAllByText('Rp 90.200')).toHaveLength(2)
    expect(screen.getByText(/Bayar di kasir setelah selesai \(cash atau QRIS\)/)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Batalkan pesanan' })).not.toBeInTheDocument()
  })

  it('rejected by staff: the reason in plain words', async () => {
    renderChat({
      [`GET ${T}`]: PAGE_BILL,
      [`GET ${T}/orders/ord-1`]: waiting({ status: 'cancelled', reject_reason: 'Meja 05 sedang kosong' }),
    }, 't', memoryLocation(saved))
    expect(await screen.findByText(/tidak bisa kami terima \(alasan staf: "Meja 05 sedang kosong"\)/)).toBeInTheDocument()
  })
})

describe('C7 status', () => {
  const saved = '#order=ord-1&key=' + 'k'.repeat(40) + '&no=%23A-1050'

  it('shows the live timeline after the claim', async () => {
    renderChat({ [`GET ${O}/orders/ord-1`]: status({ status: 'preparing', payment_status: 'paid', claimed_at: '2026-11-21T05:44:00Z',
      events: [{ status: 'pending_payment', at: '2026-11-21T05:41:00Z' }, { status: 'confirmed', at: '2026-11-21T05:47:00Z' },
        { status: 'preparing', at: '2026-11-21T05:48:00Z' }] }) }, 'o', memoryLocation(saved))
    expect(await screen.findByText('Pesanan #A-1050')).toBeInTheDocument()
    const timeline = screen.getByRole('list', { name: 'Status pesanan' })
    expect(within(timeline).getByText('Kamu bilang sudah bayar')).toBeInTheDocument()
    expect(within(timeline).getByText('Siap diambil')).toBeInTheDocument()
    expect(screen.getByText('● Live')).toBeInTheDocument()
  })

  it('a rejected payment explains it in plain words with the staff note', async () => {
    renderChat({ [`GET ${O}/orders/ord-1`]: status({ status: 'cancelled', reject_reason: 'Pembayaran tidak ditemukan' }) },
      'o', memoryLocation(saved))
    expect(await screen.findByText(/pembayaranmu belum kami temukan, jadi pesanan #A-1050 kami batalkan/)).toBeInTheDocument()
    expect(screen.getByText('Catatan dari staf: Pembayaran tidak ditemukan')).toBeInTheDocument()
  })
})

describe('C10–C12 reservations', () => {
  const avail = (times: { start_at: string; label: string }[]) => ({ date: TODAY, timezone: 'Asia/Jakarta', max_party_size: 6, last_date: TODAY, times })
  const BOOKING = {
    reservation_id: 'r1', booking_code: '7Q2KXM', start_at: `${TODAY}T11:30:00Z`, label: '18:30', timezone: 'Asia/Jakarta',
    party_size: 4, status: 'booked', guest_name: 'Rina', hold_until: `${TODAY}T11:45:00Z`, change_until: `${TODAY}T08:30:00Z`,
    can_change: true, reminder_at: `${TODAY}T09:30:00Z`, outlet_name: 'Kopi Senja – Dago',
  }

  it('party → date → time → name → Cek lagi → Konfirmasi booking → C11', async () => {
    const user = userEvent.setup()
    const { api } = renderChat({
      [`GET ${O}/availability?party_size=1&date=${TODAY}`]: avail([]),
      [`GET ${O}/availability?party_size=4&date=${TODAY}`]: avail([{ start_at: `${TODAY}T11:30:00Z`, label: '18:30' }]),
      [`POST ${O}/reservations`]: { ...BOOKING, access_key: 'echo' },
    })
    await user.click(await screen.findByRole('button', { name: /Reservasi meja/ }))
    await user.click(await screen.findByRole('button', { name: '4' }))
    await user.click(screen.getByRole('button', { name: /Hari ini/ }))
    await user.click(await screen.findByRole('button', { name: '18:30' }))
    await user.type(screen.getByLabelText('Nama'), 'Rina')
    await user.type(screen.getByLabelText('No HP'), '081234567221')
    await user.click(screen.getByRole('button', { name: 'Lanjut' }))
    expect(screen.getByText(/Cek lagi: Kopi Senja – Dago · .* · 18:30 WIB · 4 orang · a.n. Rina/)).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Konfirmasi booking' }))
    expect(await screen.findByText('7Q2KXM')).toBeInTheDocument()
    expect(screen.getByText(/Pengingat di kalender HP: 16:30 \(2 jam sebelum, setelan outlet\)/)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /Tambah ke kalender/ }).getAttribute('href'))
      .toMatch(/^https:\/\/api\.test\/api\/v1\/public\/o\/kopi-senja-dago\/reservations\/r1\/calendar\.ics\?key=/)
    const call = vi.mocked(api.post).mock.calls.find(([p]) => p === `${O}/reservations`)!
    expect((call[2] as Record<string, string>)['X-Booking-Key'].length).toBeGreaterThanOrEqual(32)
  })

  it('the 2-booking limit is explained without a code', async () => {
    const user = userEvent.setup()
    renderChat({
      [`GET ${O}/availability?party_size=1&date=${TODAY}`]: avail([]),
      [`GET ${O}/availability?party_size=2&date=${TODAY}`]: avail([{ start_at: `${TODAY}T11:30:00Z`, label: '18:30' }]),
      [`POST ${O}/reservations`]: new ApiError(409, 'booking_limit_reached', 'x'),
    })
    await user.click(await screen.findByRole('button', { name: /Reservasi meja/ }))
    await user.click(await screen.findByRole('button', { name: '2' }))
    await user.click(screen.getByRole('button', { name: /Hari ini/ }))
    await user.click(await screen.findByRole('button', { name: '18:30' }))
    await user.type(screen.getByLabelText('Nama'), 'Rina')
    await user.type(screen.getByLabelText('No HP'), '081234567221')
    await user.click(screen.getByRole('button', { name: 'Lanjut' }))
    await user.click(screen.getByRole('button', { name: 'Konfirmasi booking' }))
    expect(await screen.findByText(/Nomor ini sudah punya 2 reservasi yang akan datang/)).toBeInTheDocument()
  })

  it('Reservasi Saya: a wrong code or phone gets one friendly message', async () => {
    const user = userEvent.setup()
    renderChat({ [`POST ${O}/reservations/lookup`]: new ApiError(404, 'booking_not_found', 'x') })
    await user.click(await screen.findByRole('button', { name: /Reservasi Saya/ }))
    expect(await screen.findByText('Belum ada booking dari HP ini.')).toBeInTheDocument()
    await user.type(screen.getByLabelText('Kode booking'), '7q2kxm')
    await user.type(screen.getByLabelText('No HP yang dipakai saat booking'), '081234567221')
    await user.click(screen.getByRole('button', { name: 'Cari booking' }))
    expect(await screen.findByText('Reservasinya tidak ketemu. Cek lagi kode booking dan nomor HP-nya ya.')).toBeInTheDocument()
  })
})

describe('C9 AI / C14 / C15 agent', () => {
  const AGENT_O = { ...PAGE_O, agent_enabled: true }
  type Ev = [string, Record<string, unknown>]
  const FINAL = { reply_text: '', cards: [], quick_replies: [], order_draft: null, booking_draft: null, out_of_scope: false, prompt_version: 'v' }

  function sse(events: Ev[]): Response {
    const body = events.map(([e, d]) => `event: ${e}\ndata: ${JSON.stringify(d)}\n\n`).join('')
    return new Response(body, { status: 200, headers: { 'Content-Type': 'text/event-stream' } })
  }
  function stubAgent(...replies: (Response | Error)[]) {
    const fetchMock = vi.fn(async () => {
      const next = replies.shift()
      if (!next) throw new Error('no reply scripted')
      if (next instanceof Error) throw next
      return next
    })
    vi.stubGlobal('fetch', fetchMock)
    return fetchMock
  }
  function sent(fetchMock: ReturnType<typeof stubAgent>, i = 0) {
    const [url, init] = fetchMock.mock.calls[i] as unknown as [string, RequestInit]
    return { url, headers: init.headers as Record<string, string>, body: JSON.parse(String(init.body)) as { text: string; context: string } }
  }
  afterEach(() => { vi.unstubAllGlobals() })

  it('without the agent the text box keeps the button hint', async () => {
    const user = userEvent.setup()
    const fetchMock = stubAgent()
    renderChat({})
    await screen.findByRole('button', { name: /Pesan/ })
    await user.type(screen.getByRole('textbox'), 'mau pesan{Enter}')
    expect(await screen.findByText(/Untuk sekarang pakai tombol di atas ya/)).toBeInTheDocument()
    expect(fetchMock).not.toHaveBeenCalled()
  })

  it('C9: streams the answer, shows cards, and + Tambah opens the sheet detail menu', async () => {
    const user = userEvent.setup()
    const fetchMock = stubAgent(sse([
      ['delta', { text: 'Cocok buat berdua: ' }],
      ['delta', { text: 'Es Kopi Susu Senja.' }],
      ['final', { ...FINAL, reply_text: 'Cocok buat berdua: Es Kopi Susu Senja.',
        cards: [{ product_id: 'p-kopi', name: 'Es Kopi Susu Senja', description: null, price: 25000, photo_url: null, badge: 'owner_pick' }] }],
    ]))
    renderChat({ [`GET ${O}`]: AGENT_O, [`GET ${O}/recommendations`]: [] })
    await user.click(await screen.findByRole('button', { name: /Rekomendasi/ }))
    expect(await screen.findByText(/atau ceritakan seleramu di kotak teks/)).toBeInTheDocument()
    await user.type(screen.getByPlaceholderText('Ceritakan seleramu…'), 'yang manis buat berdua{Enter}')
    expect(await screen.findByText('Cocok buat berdua: Es Kopi Susu Senja.')).toBeInTheDocument()
    const call = sent(fetchMock)
    expect(call.url).toBe(`https://api.test/api/v1${O}/agent/messages`)
    expect(call.body).toEqual({ text: 'yang manis buat berdua', context: 'recommend' })
    expect(call.headers['X-Chat-Session'].length).toBeGreaterThan(10)
    const cards = screen.getByRole('list', { name: 'Rekomendasi asisten' })
    await user.click(within(cards).getByRole('button', { name: 'Tambah Es Kopi Susu Senja' }))
    expect(await screen.findByRole('dialog', { name: 'Es Kopi Susu Senja' })).toBeInTheDocument()
    expect(screen.getByRole('radiogroup', { name: 'Pilih susu' })).toBeInTheDocument()
  })

  it('C7: typing while an order is in progress keeps the order card above the new chat', async () => {
    const user = userEvent.setup()
    stubAgent(sse([['final', { ...FINAL, reply_text: 'Bisa, mau pesan apa?' }]]))
    const loc = memoryLocation('#order=ord-1&key=' + 'k'.repeat(40) + '&no=%23A-1050')
    renderChat({ [`GET ${O}`]: AGENT_O, [`GET ${O}/orders/ord-1`]: status({ status: 'preparing', payment_status: 'paid',
      claimed_at: '2026-11-21T05:44:00Z' }) }, 'o', loc)
    await screen.findByText('Pesanan #A-1050')
    await user.type(screen.getByRole('textbox'), 'Mau pesan baru lagi bisa?{Enter}')
    const reply = await screen.findByText('Bisa, mau pesan apa?')
    const mine = screen.getByText('Mau pesan baru lagi bisa?')
    // Chronological: the order card (still live, drawn once), then the message, then the reply.
    const order = await screen.findByText('Pesanan #A-1050')
    expect(screen.getAllByText('Pesanan #A-1050')).toHaveLength(1)
    expect(order.compareDocumentPosition(mine) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
    expect(mine.compareDocumentPosition(reply) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
    expect(loc.value).toBe('')
  })

  const before = (a: Node, b: Node) => Boolean(a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING)

  it('typing on the main menu puts the message and the reply under the greeting, in order', async () => {
    const user = userEvent.setup()
    stubAgent(
      sse([['final', { ...FINAL, reply_text: 'Halo! Mau pesan apa?' }]]),
      sse([['final', { ...FINAL, reply_text: 'Es Kopi Susu Senja paling laris.' }]]),
    )
    renderChat({ [`GET ${O}`]: AGENT_O })
    const greeting = await screen.findByText(/Selamat datang di Kopi Senja – Dago/)
    await user.type(screen.getByRole('textbox'), 'halo{Enter}')
    const reply1 = await screen.findByText('Halo! Mau pesan apa?')
    await user.type(screen.getByRole('textbox'), 'yang paling laris apa?{Enter}')
    const reply2 = await screen.findByText('Es Kopi Susu Senja paling laris.')
    const seq = [greeting, screen.getByText('halo'), reply1, screen.getByText('yang paling laris apa?'), reply2]
    seq.slice(1).forEach((node, i) => expect(before(seq[i], node)).toBe(true))
  })

  it('typing while the cart is open puts the chat under the cart card, not above it', async () => {
    const user = userEvent.setup()
    stubAgent(sse([['final', { ...FINAL, reply_text: 'Bisa diantar kok.' }]]))
    renderChat({ [`GET ${O}`]: AGENT_O, [`POST ${O}/quote`]: QUOTE })
    await user.click(await screen.findByRole('button', { name: /Pesan$/ }))
    const menu = await screen.findByRole('list', { name: 'Menu' })
    await user.click(within(menu).getByRole('button', { name: 'Tambah Americano' }))
    await user.click(await screen.findByRole('button', { name: 'Tambah ke keranjang · Rp 22.000' }))
    const added = await screen.findByText(/Masuk keranjang: 1× Americano/)
    await user.click(screen.getByRole('button', { name: /1 item · Rp 22.000/ }))
    const pickup = await screen.findByRole('button', { name: /Ambil di outlet/ })
    await user.type(screen.getByRole('textbox'), 'bisa diantar?{Enter}')
    const reply = await screen.findByText('Bisa diantar kok.')
    const mine = screen.getByText('bisa diantar?')
    expect(before(added, pickup)).toBe(true)
    expect(before(pickup, mine)).toBe(true)
    expect(before(mine, reply)).toBe(true)
  })

  it('C14: the order draft becomes the cart; Pesan & bayar asks the details first', async () => {
    const user = userEvent.setup()
    stubAgent(sse([['final', { ...FINAL, reply_text: 'Ini ringkasannya ya.', order_draft: {
      fulfillment: 'pickup', subtotal: 60000, pb1_amount: 6000, delivery_fee: 0, total: 66000,
      lines: [{ product_id: 'p-kopi', name: 'Es Kopi Susu Senja', quantity: 2, addon_option_ids: ['o-oat'], addons: ['Oat milk'], note: 'less sugar', line_total: 60000 }],
    } }]]))
    const { api } = renderChat({ [`GET ${O}`]: AGENT_O, [`POST ${O}/quote`]: QUOTE })
    await user.click(await screen.findByRole('button', { name: /Pesan/ }))
    await user.type(screen.getByPlaceholderText('Tulis pesananmu…'), '2 es kopi susu oat less sugar, ambil sendiri{Enter}')
    expect(await screen.findByText('◆ ASISTEN AI · harga & total dihitung sistem')).toBeInTheDocument()
    expect(screen.getByText('2× Es Kopi Susu Senja (Oat milk) — less sugar ✎')).toBeInTheDocument()
    expect(screen.getByText(/Subtotal Rp\s?60\.000 · PB1 Rp\s?6\.000 · Total Rp\s?66\.000/)).toBeInTheDocument()
    expect(vi.mocked(api.post).mock.calls.some(([p]) => p === `${O}/orders`)).toBe(false)  // a draft creates nothing
    await user.click(screen.getByRole('button', { name: 'Pesan & bayar' }))
    expect(await screen.findByLabelText('Nama *')).toBeInTheDocument()
    await waitFor(() => {
      const puts = vi.mocked(api.put).mock.calls.filter(([p]) => p === `${O}/chat-session`)
      const last = puts[puts.length - 1]?.[1] as { cart: { lines: unknown[] }; fulfillment: string }
      expect(last.cart.lines).toEqual([{ product_id: 'p-kopi', quantity: 2, addon_option_ids: ['o-oat'], note: 'less sugar' }])
      expect(last.fulfillment).toBe('pickup')
    })
  })

  it('C15: the booking draft opens name + phone with the time chosen, booked with source agent', async () => {
    const user = userEvent.setup()
    const start = `${TODAY}T12:00:00Z`
    stubAgent(sse([['final', { ...FINAL, reply_text: 'Masih ada!', quick_replies: ['18:30', 'Pilih jam lain'],
      booking_draft: { party_size: 4, start_at: start.replace('Z', '+00:00'), label: '19:00', timezone: 'Asia/Jakarta' } }]]))
    const avail = (times: { start_at: string; label: string }[]) => ({ date: TODAY, timezone: 'Asia/Jakarta', max_party_size: 6, last_date: TODAY, times })
    const { api } = renderChat({
      [`GET ${O}`]: AGENT_O,
      [`GET ${O}/availability?party_size=1&date=${TODAY}`]: avail([]),
      [`GET ${O}/availability?party_size=4&date=${TODAY}`]: avail([{ start_at: start, label: '19:00' }]),
      [`POST ${O}/reservations`]: {
        reservation_id: 'r1', booking_code: '7Q2KXM', start_at: start, label: '19:00', timezone: 'Asia/Jakarta', party_size: 4,
        status: 'booked', guest_name: 'Rina', hold_until: start, change_until: start, can_change: true, reminder_at: null,
        outlet_name: 'Kopi Senja – Dago', access_key: 'echo',
      },
    })
    await user.click(await screen.findByRole('button', { name: /Reservasi meja/ }))
    await user.type(screen.getByRole('textbox'), 'meja 4 orang jam 7 malam{Enter}')
    expect(await screen.findByText('4 orang · 19:00')).toBeInTheDocument()
    expect(screen.getByRole('group', { name: 'Pilihan cepat' })).toHaveTextContent('Pilih jam lain')
    await user.click(screen.getByRole('button', { name: 'Lanjut isi nama & no HP' }))
    await user.type(await screen.findByLabelText('Nama'), 'Rina')
    await user.type(screen.getByLabelText('No HP'), '081234567221')
    await user.click(screen.getByRole('button', { name: 'Lanjut' }))
    await user.click(screen.getByRole('button', { name: 'Konfirmasi booking' }))
    expect(await screen.findByText('7Q2KXM')).toBeInTheDocument()
    const call = vi.mocked(api.post).mock.calls.find(([p]) => p === `${O}/reservations`)!
    expect(call[1]).toMatchObject({ party_size: 4, source: 'agent' })
  })

  it('out of scope: one short refusal and the main menu buttons', async () => {
    const user = userEvent.setup()
    stubAgent(sse([['final', { ...FINAL, out_of_scope: true, reply_text: 'Maaf, aku cuma bisa bantu pesan, rekomendasi menu, dan reservasi.' }]]))
    renderChat({ [`GET ${O}`]: AGENT_O })
    await screen.findByRole('button', { name: /Pesan/ })
    await user.type(screen.getByRole('textbox'), 'yang booking jam 7 siapa?{Enter}')
    expect(await screen.findByText('◆ ASISTEN AI · di luar lingkup')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Reservasi' }))
    expect(await screen.findByText(/Untuk berapa orang/)).toBeInTheDocument()
  })

  it('an agent error or a lost connection falls back to the buttons in plain words', async () => {
    const user = userEvent.setup()
    stubAgent(sse([['error', { code: 'agent_timeout', fallback: 'buttons' }]]), new TypeError('Failed to fetch'))
    renderChat({ [`GET ${O}`]: AGENT_O })
    await screen.findByRole('button', { name: /Pesan/ })
    await user.type(screen.getByRole('textbox'), 'pesan dong{Enter}')
    expect(await screen.findByText(/asistennya lagi belum bisa jawab. Pakai tombol di bawah dulu ya/)).toBeInTheDocument()
    await user.type(screen.getByRole('textbox'), 'halo{Enter}')
    await waitFor(() => expect(screen.getAllByText(/asistennya lagi belum bisa jawab/)).toHaveLength(2))
    expect(screen.queryByText(/agent_timeout|Failed to fetch/)).not.toBeInTheDocument()
  })

  it('reads a stream framed with CRLF line endings', async () => {
    const user = userEvent.setup()
    const body = `event: final\r\ndata: ${JSON.stringify({ ...FINAL, reply_text: 'Halo, mau pesan apa?' })}\r\n\r\n`
    stubAgent(new Response(body, { status: 200, headers: { 'Content-Type': 'text/event-stream' } }))
    renderChat({ [`GET ${O}`]: AGENT_O })
    await screen.findByRole('button', { name: /Pesan/ })
    await user.type(screen.getByRole('textbox'), 'halo{Enter}')
    expect(await screen.findByText('Halo, mau pesan apa?')).toBeInTheDocument()
  })

  it('a message sent while the agent is still answering gets a wait hint, not silence', async () => {
    const user = userEvent.setup()
    let release: (r: Response) => void = () => {}
    const fetchMock = vi.fn(() => new Promise<Response>((resolve) => { release = resolve }))
    vi.stubGlobal('fetch', fetchMock)
    renderChat({ [`GET ${O}`]: AGENT_O })
    await screen.findByRole('button', { name: /Pesan/ })
    await user.type(screen.getByRole('textbox'), 'halo{Enter}')
    await user.type(screen.getByRole('textbox'), 'masih di sana?{Enter}')
    expect(await screen.findByText('masih di sana?')).toBeInTheDocument()
    expect(screen.getByText(/Tunggu sebentar ya, asistennya masih menjawab/)).toBeInTheDocument()
    expect(fetchMock).toHaveBeenCalledTimes(1)
    release(sse([['final', { ...FINAL, reply_text: 'Hai!' }]]))
    expect(await screen.findByText('Hai!')).toBeInTheDocument()
  })

  it('agent fails in Rekomendasi: the owner pick + best seller cards come back (C9 fallback)', async () => {
    const user = userEvent.setup()
    stubAgent(sse([['error', { code: 'agent_timeout', fallback: 'cards' }]]))
    renderChat({ [`GET ${O}`]: AGENT_O, [`GET ${O}/recommendations`]: [] })
    await user.click(await screen.findByRole('button', { name: /Rekomendasi/ }))
    await user.type(screen.getByPlaceholderText('Ceritakan seleramu…'), 'yang manis{Enter}')
    expect(await screen.findByText(/Ini pilihan owner & terlaris di outlet ini ya/)).toBeInTheDocument()
    expect(await screen.findByText(/Belum ada rekomendasi di outlet ini/)).toBeInTheDocument()
  })

  it('rate limited in Rekomendasi: the buttons the copy points at are shown', async () => {
    const user = userEvent.setup()
    stubAgent(sse([['error', { code: 'too_many_requests', fallback: 'cards' }]]))
    renderChat({ [`GET ${O}`]: AGENT_O, [`GET ${O}/recommendations`]: [] })
    await user.click(await screen.findByRole('button', { name: /Rekomendasi/ }))
    await user.type(screen.getByPlaceholderText('Ceritakan seleramu…'), 'yang manis{Enter}')
    expect(await screen.findByText(/Tunggu sebentar ya, atau pakai tombol di bawah/)).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Reservasi' }))
    expect(await screen.findByText(/Untuk berapa orang/)).toBeInTheDocument()
  })

  it('a quick reply tapped on the note step goes to the agent, not into the kitchen note', async () => {
    const user = userEvent.setup()
    const fetchMock = stubAgent(
      sse([['final', { ...FINAL, reply_text: 'Mau jam berapa?', quick_replies: ['18:30'],
        cards: [{ product_id: 'p-kopi', name: 'Es Kopi Susu Senja', description: null, price: 25000, photo_url: null, badge: null }] }]]),
      sse([['final', { ...FINAL, reply_text: 'Oke, jam 18:30.' }]]),
    )
    renderChat({ [`GET ${O}`]: AGENT_O })
    await user.click(await screen.findByRole('button', { name: /Pesan/ }))
    await user.type(screen.getByPlaceholderText('Tulis pesananmu…'), 'reservasi{Enter}')
    await screen.findByText('Mau jam berapa?')
    const cards = screen.getByRole('list', { name: 'Rekomendasi asisten' })
    await user.click(within(cards).getByRole('button', { name: 'Tambah Es Kopi Susu Senja' }))
    await user.click(screen.getByRole('radio', { name: /Oat milk/ }))
    expect(screen.getByRole('textbox', { name: 'Catatan untuk dapur' })).toBeInTheDocument()
    // The sheet sits over the chat: closing it brings the agent's quick replies back.
    await user.click(screen.getByRole('button', { name: 'Tutup' }))
    await user.click(screen.getByRole('button', { name: '18:30' }))
    expect(await screen.findByText('Oke, jam 18:30.')).toBeInTheDocument()
    expect(sent(fetchMock, 1).body.text).toBe('18:30')
    expect(screen.queryByText(/Masuk keranjang/)).not.toBeInTheDocument()
  })

  // FR6.2: a refresh keeps the chat. The transcript stays on this phone only.
  const TRANSCRIPT = 'thinker.chat.transcript.v1'

  it('a refresh shows the same chat, agent replies included', async () => {
    const user = userEvent.setup()
    stubAgent(sse([['final', { ...FINAL, reply_text: 'Italian chicken 2 porsi, mau diambil atau diantar?', quick_replies: ['Pickup'] }]]))
    const first = renderChat({ [`GET ${O}`]: AGENT_O })
    await screen.findByRole('button', { name: /Pesan/ })
    await user.type(screen.getByRole('textbox'), 'mau italian chicken 2 porsi{Enter}')
    await screen.findByText(/mau diambil atau diantar\?/)
    await waitFor(() => expect(localStorage.getItem(TRANSCRIPT)).toContain('mau diambil atau diantar'))
    first.unmount()

    renderChat({ [`GET ${O}`]: AGENT_O })
    expect(await screen.findByText('mau italian chicken 2 porsi')).toBeInTheDocument()
    expect(screen.getByText('Italian chicken 2 porsi, mau diambil atau diantar?')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Pickup' })).toBeInTheDocument()
  })

  it('a reply cut off by the refresh shows the friendly fallback, not a spinner', async () => {
    const user = userEvent.setup()
    vi.stubGlobal('fetch', vi.fn(() => new Promise<Response>(() => {})))
    const first = renderChat({ [`GET ${O}`]: AGENT_O })
    await screen.findByRole('button', { name: /Pesan/ })
    await user.type(screen.getByRole('textbox'), 'halo{Enter}')
    await waitFor(() => expect(localStorage.getItem(TRANSCRIPT)).toContain('halo'))
    first.unmount()

    renderChat({ [`GET ${O}`]: AGENT_O })
    expect(await screen.findByText('halo')).toBeInTheDocument()
    expect(screen.getByText(/asistennya lagi belum bisa jawab/)).toBeInTheDocument()
  })

  it('after 2 idle hours the old chat is gone with the cart', async () => {
    const user = userEvent.setup()
    stubAgent()
    const first = renderChat({})
    await screen.findByRole('button', { name: /Pesan/ })
    await user.type(screen.getByRole('textbox'), 'pesan lama{Enter}')
    await waitFor(() => expect(localStorage.getItem(TRANSCRIPT)).toContain('pesan lama'))
    first.unmount()

    renderChat({ [`GET ${O}/chat-session`]: { ...SESSION, cart_expired: true } })
    expect(await screen.findByText('Keranjangmu sudah kosong lagi')).toBeInTheDocument()
    expect(screen.queryByText('pesan lama')).not.toBeInTheDocument()
    expect(localStorage.getItem(TRANSCRIPT) ?? '').not.toContain('pesan lama')
  })
})

describe('C3 add-on limits', () => {
  it('"Tambahan · Opsional · maks 2" stops a third choice', async () => {
    const user = userEvent.setup()
    const roti: ChatMenuItem = { ...AMERICANO, product_id: 'p-roti', name: 'Roti Bakar', addon_groups: [{
      id: 'g-tambah', name: 'Tambahan', selection: 'multiple', is_required: false, max_select: 2,
      options: ['Keju', 'Cokelat', 'Susu'].map((n) => ({ id: `o-${n}`, name: n, price: 3000, available: true })),
    }] }
    renderChat({ [`GET ${O}/menu`]: [roti] })
    await user.click(await screen.findByRole('button', { name: /Pesan/ }))
    await user.click(await screen.findByRole('button', { name: 'Tambah Roti Bakar' }))
    expect(screen.getByText('Tambahan')).toBeInTheDocument()
    expect(screen.getByText('Opsional · maks 2')).toBeInTheDocument()
    await user.click(screen.getByRole('checkbox', { name: /Keju/ }))
    await user.click(screen.getByRole('checkbox', { name: /Cokelat/ }))
    expect(screen.getByRole('checkbox', { name: /Susu/ })).toBeDisabled()
    await user.click(screen.getByRole('checkbox', { name: /Keju/ }))
    expect(screen.getByRole('checkbox', { name: /Susu/ })).toBeEnabled()
  })
})

describe('C5 delivery details', () => {
  it('the bottom text box ("Ketik alamat…") fills the address field', async () => {
    const user = userEvent.setup()
    renderChat({ [`GET ${O}/chat-session`]: { ...SESSION, step: 'cart', fulfillment: 'delivery',
      cart: { lines: [{ product_id: 'p-americano', quantity: 1, addon_option_ids: [], note: null }] } } })
    await user.click(await screen.findByRole('button', { name: /Diantar/ }))
    const box = await screen.findByPlaceholderText('Ketik alamat…')
    await user.type(box, 'Jl. Dipatiukur No. 35, kos hijau{Enter}')
    expect(screen.getByLabelText(/Alamat antar/)).toHaveValue('Jl. Dipatiukur No. 35, kos hijau')
  })
})

describe('resume after a refresh (FR6.2)', () => {
  it('the menu comes back even with an empty cart', async () => {
    renderChat({ [`GET ${O}/chat-session`]: { ...SESSION, last_activity_at: new Date().toISOString(), step: 'menu' } })
    expect(await screen.findByText(/Pilih kategori/)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /Reservasi meja/ })).not.toBeInTheDocument()
  })

  it('Rekomendasi comes back even with an empty cart', async () => {
    renderChat({ [`GET ${O}/chat-session`]: { ...SESSION, last_activity_at: new Date().toISOString(), step: 'recs' }, [`GET ${O}/recommendations`]: [] })
    await waitFor(() => expect(screen.queryByRole('button', { name: /Reservasi meja/ })).not.toBeInTheDocument())
    expect(screen.queryByText(/Selamat datang/)).not.toBeInTheDocument()
  })

  it('a refresh after talking to the agent shows the divider and keeps the menu out of the way', async () => {
    const user = userEvent.setup()
    vi.stubGlobal('fetch', vi.fn(async () => new Response(
      `event: final\ndata: ${JSON.stringify({ reply_text: 'Mau berapa porsi?', cards: [], quick_replies: ['1', '2'], order_draft: null, booking_draft: null, out_of_scope: false, prompt_version: 'v' })}\n\n`,
      { status: 200, headers: { 'Content-Type': 'text/event-stream' } })))
    const page = { [`GET ${O}`]: { ...PAGE_O, agent_enabled: true } }
    const first = renderChat(page)
    await user.click(await screen.findByRole('button', { name: /Pesan/ }))
    expect(screen.getByRole('list', { name: 'Menu' })).toBeInTheDocument()
    await user.type(screen.getByPlaceholderText('Tulis pesananmu…'), 'italian chicken{Enter}')
    await screen.findByText('Mau berapa porsi?')
    // The menu is not drawn again under the reply.
    expect(screen.queryByRole('list', { name: 'Menu' })).not.toBeInTheDocument()
    await waitFor(() => expect(localStorage.getItem('thinker.chat.transcript.v1')).toContain('Mau berapa porsi?'))
    first.unmount()

    renderChat({ ...page, [`GET ${O}/chat-session`]: { ...SESSION, last_activity_at: new Date().toISOString(), step: 'menu' } })
    expect(await screen.findByText('Mau berapa porsi?')).toBeInTheDocument()
    expect(screen.getByRole('separator')).toHaveTextContent('Lanjut dari chat sebelumnya')
    expect(screen.queryByRole('list', { name: 'Menu' })).not.toBeInTheDocument()
    vi.unstubAllGlobals()
  })

  it('only the latest agent reply keeps its buttons active', async () => {
    const user = userEvent.setup()
    const reply = (text: string, quick: string[]) => new Response(
      `event: final\ndata: ${JSON.stringify({ reply_text: text, cards: [], quick_replies: quick, order_draft: null, booking_draft: null, out_of_scope: false, prompt_version: 'v' })}\n\n`,
      { status: 200, headers: { 'Content-Type': 'text/event-stream' } })
    const replies = [reply('Diambil atau diantar?', ['Pickup']), reply('Berapa porsi?', ['2 porsi'])]
    vi.stubGlobal('fetch', vi.fn(async () => replies.shift()!))
    renderChat({ [`GET ${O}`]: { ...PAGE_O, agent_enabled: true } })
    await screen.findByRole('button', { name: /Pesan/ })
    await user.type(screen.getByRole('textbox'), 'italian chicken{Enter}')
    expect(await screen.findByRole('button', { name: 'Pickup' })).toBeEnabled()
    await user.click(screen.getByRole('button', { name: 'Pickup' }))
    expect(await screen.findByRole('button', { name: '2 porsi' })).toBeEnabled()
    expect(screen.getByRole('button', { name: 'Pickup' })).toBeDisabled()
    vi.unstubAllGlobals()
  })

  it('an empty-cart session idle for 2 hours starts again from the greeting', async () => {
    const old = new Date(Date.now() - 3 * 60 * 60 * 1000).toISOString()
    renderChat({ [`GET ${O}/chat-session`]: { ...SESSION, step: 'menu', last_activity_at: old } })
    expect(await screen.findByRole('button', { name: /Reservasi meja/ })).toBeInTheDocument()
    expect(screen.queryByText(/Pilih kategori/)).not.toBeInTheDocument()
  })

  it('checkout steps with an empty cart start from the main menu', async () => {
    renderChat({ [`GET ${O}/chat-session`]: { ...SESSION, step: 'summary' } })
    expect(await screen.findByRole('button', { name: /Reservasi meja/ })).toBeInTheDocument()
  })
})

describe('chat transcript storage', () => {
  it('is per session and dropped after 2 hours without activity', async () => {
    const { loadTranscript, saveTranscript, TRANSCRIPT_IDLE_MS } = await import('./storage')
    const now = Date.parse('2026-11-21T10:00:00Z')
    saveTranscript('o:x', 'sess-1', [{ id: 1 }], now)
    expect(loadTranscript('o:x', 'sess-1', now + TRANSCRIPT_IDLE_MS - 1)).toEqual([{ id: 1 }])
    expect(loadTranscript('o:x', 'sess-1', now + TRANSCRIPT_IDLE_MS)).toEqual([])
    expect(loadTranscript('o:x', 'sess-2', now)).toEqual([])
    expect(loadTranscript('t:y', 'sess-1', now)).toEqual([])
  })

  it('removes every expired transcript from the phone, not only the one opened', async () => {
    const { loadTranscript, saveTranscript, TRANSCRIPT_IDLE_MS } = await import('./storage')
    const now = Date.parse('2026-11-21T10:00:00Z')
    saveTranscript('o:old', 's-old', [{ id: 1, text: 'Rina 0812' }], now)
    saveTranscript('t:fresh', 's-new', [{ id: 2 }], now + TRANSCRIPT_IDLE_MS - 10)
    expect(loadTranscript('t:fresh', 's-new', now + TRANSCRIPT_IDLE_MS + 1)).toEqual([{ id: 2 }])
    expect(localStorage.getItem('thinker.chat.transcript.v1')).not.toContain('Rina')
    loadTranscript('t:fresh', 's-new', now + 3 * TRANSCRIPT_IDLE_MS)
    expect(localStorage.getItem('thinker.chat.transcript.v1')).toBeNull()
  })
})
