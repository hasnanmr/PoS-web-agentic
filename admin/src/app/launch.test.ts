import { afterEach, describe, expect, it } from 'vitest'
import manifest from '../../public/manifest.webmanifest?raw'
import { LAST_AREA_KEY, launchTarget, rememberArea } from './launch'

afterEach(() => window.localStorage.clear())

describe('installed app launch', () => {
  it('opens the owner area when nothing was signed in yet', () => {
    expect(launchTarget('/', '?source=app')).toBe('/')
  })

  it('reopens the staff area after a staff sign-in', () => {
    rememberArea('staff')
    expect(window.localStorage.getItem(LAST_AREA_KEY)).toBe('staff')
    expect(launchTarget('/', '?source=app')).toBe('/admin')
  })

  it('goes back to the owner area once the owner signs in again', () => {
    rememberArea('staff')
    rememberArea('owner')
    expect(launchTarget('/', '?source=app')).toBe('/')
  })

  it('leaves ordinary browser visits alone', () => {
    rememberArea('staff')
    expect(launchTarget('/', '')).toBeNull()
    expect(launchTarget('/dashboard', '?source=app')).toBeNull()
    expect(launchTarget('/admin', '?source=app')).toBeNull()
  })

  it('matches the manifest start_url', () => {
    const { start_url, scope } = JSON.parse(manifest) as { start_url: string; scope: string }
    const url = new URL(start_url, 'https://thinker.test')
    expect(scope).toBe('/')
    expect(launchTarget(url.pathname, url.search)).not.toBeNull()
  })
})
