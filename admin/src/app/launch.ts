/**
 * Installed app (PWA / Play Store TWA) launch. Owner and staff share one app, but sign in to
 * different URL areas (owner `/`, staff `/admin`, see `AREA_BASE`). The manifest opens the app at
 * `/?source=app` (`start_url`); on that launch the app reopens the area that was signed in last, so staff don't
 * land on the owner sign-in every time. Plain browser visits to `/` are left alone.
 */
import { AREA_BASE, type Role } from './nav'

export const LAST_AREA_KEY = 'thinker.last-area'

export function rememberArea(area: Role): void {
  try {
    window.localStorage.setItem(LAST_AREA_KEY, area)
  } catch {
    // storage unavailable: the next launch opens the owner area
  }
}

function lastArea(): Role {
  try {
    return window.localStorage.getItem(LAST_AREA_KEY) === 'staff' ? 'staff' : 'owner'
  } catch {
    return 'owner'
  }
}

/**
 * Where an app launch should go, or null when this page load is not an app launch. Always drops
 * the `?source=app` marker, so a reload or a shared link is an ordinary visit.
 */
export function launchTarget(pathname: string, search: string): string | null {
  if (pathname !== '/' || !new URLSearchParams(search).has('source', 'app')) return null
  return AREA_BASE[lastArea()] || '/'
}
