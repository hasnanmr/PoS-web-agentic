import { describe, expect, it } from 'vitest'
import { ApiError, errorMessage } from './api'

const invalid = (details: Record<string, unknown>) => new ApiError(422, 'validation_failed', 'english text', details)

describe('errorMessage: purchase price errors (T-156, S7 / M5c / O6c)', () => {
  it('maps every price reason to friendly Bahasa', () => {
    expect(errorMessage(invalid({ field: 'unit_price', reason: 'required' }))).toBe('Isi harga beli dulu, ya.')
    expect(errorMessage(invalid({ field: 'unit_price', reason: 'too_large' }))).toBe('Harganya terlalu besar. Cek lagi angkanya, ya.')
    expect(errorMessage(invalid({ field: 'unit_price', reason: 'not_allowed' }))).toBe('Harga beli hanya diisi untuk Restock.')
    expect(errorMessage(invalid({ field: 'lines', stock_item_id: 'x', reason: 'too_many_decimals' })))
      .toBe('Harga maksimal 2 angka di belakang koma.')
  })

  it('does not show price text for another field', () => {
    expect(errorMessage(invalid({ field: 'name', reason: 'required' }))).not.toBe('Isi harga beli dulu, ya.')
  })
})
