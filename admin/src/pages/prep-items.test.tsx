// T-150 bahan setengah jadi: O6b (Resep & Bahan tab), S7 labels, S7b / M5b Catat produksi.
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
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
