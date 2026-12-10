// T-150 bahan setengah jadi: O6b (Resep & Bahan tab), S7 labels, S7b / M5b Catat produksi.
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from '../lib/api'
import type { OutletPrepItem, StockResponse } from '../lib/types'
import { fakeApi, fakeSession } from '../test/fakes'
import { WithSession } from '../test/session'
import RecipesPage from './RecipesPage'
import StockPage from './StockPage'

const STOCK: StockResponse = {
  counts: { low: 1, out: 1 },
  items: [
    { stock_item_id: 'heavy', name: 'Heavy cream', unit: 'ml', display_unit: 'L', on_hand: '900.000',
      low_threshold: '1000.000', status: 'low', affected_products: [], kind: 'raw', used_in_prep: ['Whipped cream'] },
    { stock_item_id: 'whipped', name: 'Whipped cream', unit: 'g', display_unit: 'g', on_hand: '0.000',
      low_threshold: '200.000', status: 'out', kind: 'prep', used_in_prep: [],
      affected_products: [{ name: 'Topping whipped cream', kind: 'addon', sold_out: true }] },
  ],
}

const PREP: OutletPrepItem[] = [{
  stock_item_id: 'whipped', name: 'Whipped cream', unit: 'g', display_unit: 'g', batch_yield: '500.000',
  lines: [
    { stock_item_id: 'heavy', name: 'Heavy cream', quantity: '450.000', unit: 'ml', display_unit: 'ml', on_hand: '900.000' },
    { stock_item_id: 'gula', name: 'Gula halus', quantity: '50.000', unit: 'g', display_unit: 'g', on_hand: '800.000' },
  ],
}]

function stockApi(extra: Record<string, unknown> = {}) {
  return fakeApi({
    'GET /ops/outlets/o-dago/stock': STOCK,
    'GET /ops/outlets/o-dago/stock-movements?limit=20': { items: [], next_cursor: null },
    'GET /ops/outlets/o-dago/prep-items': PREP,
    ...extra,
  })
}

describe('S7 / S7b bahan setengah jadi', () => {
  it('labels prep items, shows "lewat" for raw items used through them, and keeps them out of Restock', async () => {
    render(<WithSession session={fakeSession('staff', { api: stockApi() })}><StockPage /></WithSession>)
    expect(await screen.findByText('Whipped cream · setengah jadi', { selector: 'td' })).toBeInTheDocument()
    expect(screen.getByText('lewat Whipped cream')).toBeInTheDocument()
    const restockChoices = within(screen.getByLabelText('Bahan')).getAllByRole('option').map((o) => o.textContent)
    expect(restockChoices).toEqual(['Pilih bahan', 'Heavy cream'])
    await userEvent.click(screen.getByRole('button', { name: 'Waste' }))
    expect(within(screen.getByLabelText('Bahan')).getByRole('option', { name: 'Whipped cream · setengah jadi' })).toBeInTheDocument()
  })

  it('records a production from "+ Catat produksi" with an Idempotency-Key and live preview', async () => {
    const api = stockApi({
      'POST /ops/outlets/o-dago/production-batches': {
        production_batch_id: 'b1', produced: { stock_item_id: 'whipped', quantity: '500.000' }, used: [],
      },
    })
    render(<WithSession session={fakeSession('staff', { api })}><StockPage /></WithSession>)
    await screen.findByText('Heavy cream', { selector: 'td' })
    await userEvent.click(screen.getAllByRole('button', { name: '+ Catat produksi' })[0])
    expect(await screen.findByText('(1 batch = 500 g)')).toBeInTheDocument()
    expect(screen.getByText('→ + 500 g whipped cream')).toBeInTheDocument()
    expect(screen.getByText('− 450 ml heavy cream')).toBeInTheDocument()

    const batches = screen.getByLabelText('Jumlah batch')
    await userEvent.clear(batches)
    await userEvent.type(batches, '0,5')
    expect(screen.getByText('→ + 250 g whipped cream')).toBeInTheDocument()
    expect(screen.getByText('− 25 g gula halus')).toBeInTheDocument()
    await userEvent.type(screen.getByLabelText('Catatan'), 'Kocok pagi')
    await userEvent.click(screen.getByRole('button', { name: 'Simpan produksi' }))
    await waitFor(() => expect(api.calls).toContainEqual(['POST', '/ops/outlets/o-dago/production-batches',
      { prep_item_id: 'whipped', batches: '0.5', note: 'Kocok pagi' }]))
    const headers = (api.post as unknown as { mock: { calls: unknown[][] } }).mock.calls
      .find((c) => c[0] === '/ops/outlets/o-dago/production-batches')?.[2] as Record<string, string>
    expect(headers['Idempotency-Key']).toBeTruthy()
    expect(await screen.findByText('Produksi disimpan: + 250 g whipped cream.')).toBeInTheDocument()
  })

  it('shows a shortfall in plain words and flags the short raw item before saving', async () => {
    const api = stockApi({
      'POST /ops/outlets/o-dago/production-batches': new ApiError(409, 'insufficient_stock', 'x', {
        stock_item: 'Heavy cream', needed: '900.000', on_hand: '450.000', unit: 'ml', display_unit: 'ml',
      }),
    })
    render(<WithSession session={fakeSession('staff', { api })}><StockPage /></WithSession>)
    await screen.findByText('Heavy cream', { selector: 'td' })
    await userEvent.click(screen.getByRole('button', { name: 'Produksi' }))
    const batches = await screen.findByLabelText('Jumlah batch')
    await userEvent.clear(batches)
    await userEvent.type(batches, '3')
    const short = screen.getByText((_, el) => el?.tagName === 'LI' && /heavy cream · stok 900 ml$/.test(el.textContent ?? ''))
    expect(short).toHaveClass('text-danger')
    await userEvent.click(screen.getByRole('button', { name: 'Simpan produksi' }))
    expect(await screen.findByText('Stok heavy cream tidak cukup (butuh 900 ml, ada 450 ml)')).toBeInTheDocument()
  })
})

describe('S7 / S7b review fixes (#140)', () => {
  afterEach(() => vi.unstubAllGlobals())

  function headerOf(post: unknown, n: number): string {
    const calls = (post as { mock: { calls: unknown[][] } }).mock.calls
      .filter((c) => c[0] === '/ops/outlets/o-dago/production-batches')
    return (calls[n]?.[2] as Record<string, string>)['Idempotency-Key']
  }

  it('opens a clicked prep item on Waste with the item selected, so Simpan sends it', async () => {
    const api = stockApi({ 'POST /ops/outlets/o-dago/stock-movements': { id: 'm1' } })
    render(<WithSession session={fakeSession('staff', { api })}><StockPage /></WithSession>)
    await userEvent.click(await screen.findByText('Whipped cream · setengah jadi', { selector: 'td' }))
    expect(screen.getByRole('button', { name: 'Waste' })).toHaveAttribute('aria-pressed', 'true')
    expect(screen.getByLabelText('Bahan')).toHaveValue('whipped')
    await userEvent.type(screen.getByLabelText('Jumlah & satuan'), '50')
    await userEvent.click(screen.getByRole('button', { name: 'Simpan movement' }))
    await waitFor(() => expect(api.calls).toContainEqual(['POST', '/ops/outlets/o-dago/stock-movements',
      { type: 'waste', stock_item_id: 'whipped', quantity: '50', note: null }]))
  })

  it('shows "Pilih bahan" when Restock is chosen with a prep item selected', async () => {
    render(<WithSession session={fakeSession('staff', { api: stockApi() })}><StockPage /></WithSession>)
    await userEvent.click(await screen.findByText('Whipped cream · setengah jadi', { selector: 'td' }))
    await userEvent.click(screen.getByRole('button', { name: 'Restock' }))
    expect(screen.getByLabelText('Bahan')).toHaveValue('')
    expect(screen.getByRole('button', { name: 'Simpan movement' })).toBeDisabled()
  })

  it('keeps the Idempotency-Key for a plain retry after a lost response and renews it on any edit', async () => {
    const api = stockApi({
      'POST /ops/outlets/o-dago/production-batches': {
        production_batch_id: 'b1', produced: { stock_item_id: 'whipped', quantity: '500.000' }, used: [],
      },
    })
    vi.mocked(api.post).mockRejectedValueOnce(new ApiError(0, 'network_error', 'x'))
    render(<WithSession session={fakeSession('staff', { api })}><StockPage /></WithSession>)
    await screen.findByText('Heavy cream', { selector: 'td' })
    await userEvent.click(screen.getByRole('button', { name: 'Produksi' }))
    const save = await screen.findByRole('button', { name: 'Simpan produksi' })
    await userEvent.click(save)
    expect(await screen.findByText(/Produksi mungkin sudah tersimpan/)).toBeInTheDocument()

    await userEvent.click(save)
    await screen.findByText('Produksi disimpan: + 500 g whipped cream.')
    expect(headerOf(api.post, 1)).toBe(headerOf(api.post, 0))

    // After a save the key is new; editing the form renews it again.
    await userEvent.type(screen.getByLabelText('Catatan'), 'Sore')
    await userEvent.click(save)
    await waitFor(() => expect(headerOf(api.post, 2)).toBeTruthy())
    expect(headerOf(api.post, 2)).not.toBe(headerOf(api.post, 1))
  })

  it('renews the key when the batches change after a failed save', async () => {
    const api = stockApi({
      'POST /ops/outlets/o-dago/production-batches': new ApiError(0, 'network_error', 'x'),
    })
    render(<WithSession session={fakeSession('staff', { api })}><StockPage /></WithSession>)
    await screen.findByText('Heavy cream', { selector: 'td' })
    await userEvent.click(screen.getByRole('button', { name: 'Produksi' }))
    const save = await screen.findByRole('button', { name: 'Simpan produksi' })
    await userEvent.click(save)
    await screen.findByText(/Produksi mungkin sudah tersimpan/)
    const batches = screen.getByLabelText('Jumlah batch')
    await userEvent.clear(batches)
    await userEvent.type(batches, '2')
    await userEvent.click(save)
    await waitFor(() => expect(headerOf(api.post, 1)).toBeTruthy())
    expect(headerOf(api.post, 1)).not.toBe(headerOf(api.post, 0))
  })

  it('keeps the S7 title "Stok Bahan" on desktop; only a phone swaps it to "Catat produksi"', async () => {
    render(<WithSession session={fakeSession('staff', { api: stockApi() })}><StockPage /></WithSession>)
    await screen.findByText('Heavy cream', { selector: 'td' })
    await userEvent.click(screen.getAllByRole('button', { name: '+ Catat produksi' })[0])
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('Stok Bahan')
  })

  it('swaps the title to "Catat produksi" below md (M5b)', async () => {
    vi.stubGlobal('matchMedia', (query: string) => ({ matches: query.includes('max-width'), media: query }))
    render(<WithSession session={fakeSession('staff', { api: stockApi() })}><StockPage /></WithSession>)
    await screen.findByText('Heavy cream', { selector: 'td' })
    await userEvent.click(screen.getAllByRole('button', { name: '+ Catat produksi' })[0])
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('Catat produksi')
    await userEvent.click(screen.getByRole('button', { name: '← Kembali ke stok' }))
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('Stok Bahan')
  })
})

describe('O6b Bahan setengah jadi', () => {
  const routes = {
    'GET /owner/stock-items': [
      { id: 'uht', name: 'Susu UHT', unit: 'ml', display_unit: 'L', kind: 'raw', batch_yield: null, thresholds: [] },
      { id: 'skm', name: 'Susu kental manis', unit: 'ml', display_unit: 'ml', kind: 'raw', batch_yield: null, thresholds: [] },
      { id: 'milk', name: 'Milk base', unit: 'ml', display_unit: 'L', kind: 'prep', batch_yield: '2000.000', thresholds: [] },
    ],
    'GET /owner/products': [],
    'GET /owner/prep-items': [
      { stock_item_id: 'milk', name: 'Milk base', unit: 'ml', display_unit: 'L', batch_yield: '2000.000', ingredient_count: 2 },
    ],
    'GET /owner/prep-items/milk/recipe': {
      stock_item_id: 'milk', name: 'Milk base', unit: 'ml', display_unit: 'L', batch_yield: '2000.000',
      lines: [
        { stock_item_id: 'uht', name: 'Susu UHT', unit: 'ml', display_unit: 'L', quantity: '1700.000' },
        { stock_item_id: 'skm', name: 'Susu kental manis', unit: 'ml', display_unit: 'ml', quantity: '200.000' },
      ],
      used_in: [{ product_id: 'p1', addon_option_id: null, name: 'Es Kopi Susu Senja', quantity: '150.000' }],
    },
    'GET /owner/prep-items/milk/production-capacity': [
      { outlet_id: 'o-dago', outlet: 'Dago', batches_possible: 7, limiting_stock_item: 'Susu UHT' },
      { outlet_id: 'o-riau', outlet: 'Kemang', batches_possible: 0, limiting_stock_item: 'Susu UHT' },
    ],
  }

  it('edits the batch recipe from raw items only and shows the per-outlet simulation', async () => {
    const api = fakeApi(routes)
    render(<WithSession session={fakeSession('owner', { api })}><RecipesPage /></WithSession>)
    await userEvent.click(await screen.findByRole('tab', { name: 'Bahan setengah jadi' }))
    expect(await screen.findByText('Resep: Milk base (1 batch)')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /Milk base · 2 bahan · hasil 2 L/ })).toBeInTheDocument()
    expect(screen.getByText('Es Kopi Susu Senja · 150 ml')).toBeInTheDocument()
    expect(screen.getByText(/Dago: bisa 7 batch/)).toBeInTheDocument()
    expect(screen.getByText(/Kemang: 0 batch \(susu uht habis\)/)).toBeInTheDocument()
    // Prep items are not offered as batch ingredients (one level).
    const options = within(screen.getByLabelText('Bahan 1')).getAllByRole('option').map((o) => o.textContent)
    expect(options).toEqual(['Pilih bahan', 'Susu UHT', 'Susu kental manis'])

    const yieldInput = screen.getByLabelText('Hasil 1 batch')
    await userEvent.clear(yieldInput)
    await userEvent.type(yieldInput, '2500')
    expect(screen.getByText('· tampil sebagai 2,5 L')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Simpan resep' }))
    await waitFor(() => expect(api.calls).toContainEqual(['PUT', '/owner/prep-items/milk/recipe', {
      batch_yield: '2500',
      lines: [{ stock_item_id: 'uht', quantity: '1700' }, { stock_item_id: 'skm', quantity: '200' }],
    }]))
  })

  it('creates a new prep item as kind prep', async () => {
    const api = fakeApi({ ...routes, 'POST /owner/stock-items': { id: 'new' } })
    render(<WithSession session={fakeSession('owner', { api })}><RecipesPage /></WithSession>)
    await userEvent.click(await screen.findByRole('tab', { name: 'Bahan setengah jadi' }))
    await userEvent.click(await screen.findByRole('button', { name: '+ Bahan setengah jadi baru' }))
    await userEvent.type(screen.getByLabelText('Nama bahan'), 'Whipped cream')
    await userEvent.click(screen.getByRole('button', { name: 'Simpan' }))
    await waitFor(() => expect(api.calls).toContainEqual(['POST', '/owner/stock-items',
      { name: 'Whipped cream', unit: 'g', kind: 'prep' }]))
  })

  it('labels prep items in the menu recipe picker', async () => {
    const api = fakeApi({
      ...routes,
      'GET /owner/products': [{ id: 'p1', name: 'Es Kopi Susu Senja', ingredient_count: 1 }],
      'GET /owner/products/p1': { id: 'p1', name: 'Es Kopi Susu Senja', addon_groups: [] },
      'GET /owner/products/p1/recipe': [{ stock_item_id: 'milk', stock_item: 'Milk base', unit: 'ml', kind: 'prep', quantity: '150.000' }],
      'GET /owner/products/p1/availability': [],
    })
    render(<WithSession session={fakeSession('owner', { api })}><RecipesPage /></WithSession>)
    expect(await screen.findByRole('option', { name: 'Milk base · setengah jadi' })).toBeInTheDocument()
    expect(screen.getByText('(bahan baku atau setengah jadi)')).toBeInTheDocument()
  })
})
