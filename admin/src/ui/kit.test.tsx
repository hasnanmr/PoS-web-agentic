import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { controlClass, Select, TextInput } from './kit'

describe('controlClass', () => {
  it('keeps the default full width and h-9 when the caller sets no size', () => {
    const cls = controlClass('text-right').split(' ')
    expect(cls).toContain('w-full')
    expect(cls).toContain('h-9')
    expect(cls).toContain('text-right')
  })

  it('a caller width or height replaces the default (Tailwind order would let w-full / h-9 win)', () => {
    const cls = controlClass('h-8 w-24 shrink-0').split(' ')
    expect(cls).not.toContain('w-full')
    expect(cls).not.toContain('h-9')
    expect(cls).toEqual(expect.arrayContaining(['h-8', 'w-24', 'shrink-0']))
  })

  it('max-w / min-w do not count as a width, and responsive widths keep the caller w-full', () => {
    expect(controlClass('max-w-[180px] min-w-0').split(' ')).toContain('w-full')
    expect(controlClass('w-full sm:w-48').split(' ')).toEqual(expect.arrayContaining(['w-full', 'sm:w-48']))
  })

  it('TextInput and Select use it', () => {
    render(<><TextInput aria-label="a" className="w-20" /><Select aria-label="b" className="w-auto" /></>)
    expect(screen.getByLabelText('a')).not.toHaveClass('w-full')
    expect(screen.getByLabelText('a')).toHaveClass('w-20')
    expect(screen.getByLabelText('b')).not.toHaveClass('w-full')
    expect(screen.getByLabelText('b')).toHaveClass('w-auto')
  })
})
