import { Capacitor } from '@capacitor/core'

export const SERVER_ORIGIN_KEY = 'cm_server_origin'
export const isNativeApp = Capacitor.isNativePlatform()
export const isAppTarget = import.meta.env.VITE_APP_TARGET === 'app' || isNativeApp
export const DEFAULT_SERVER_ORIGIN =
  import.meta.env.VITE_DEFAULT_SERVER_ORIGIN || 'http://10.0.2.2:8000'

export function normalizeServerOrigin(value) {
  if (!value) {
    return ''
  }
  const raw = String(value).trim()
  if (!raw) {
    return ''
  }
  const withScheme = /^https?:\/\//i.test(raw) ? raw : `http://${raw}`
  try {
    const parsed = new URL(withScheme)
    return `${parsed.protocol}//${parsed.host}`
  } catch {
    return ''
  }
}

export function getServerOrigin() {
  if (!isNativeApp) {
    return ''
  }
  const saved = localStorage.getItem(SERVER_ORIGIN_KEY)
  return normalizeServerOrigin(saved) || normalizeServerOrigin(DEFAULT_SERVER_ORIGIN)
}

export function setServerOrigin(value) {
  const normalized = normalizeServerOrigin(value)
  if (!normalized) {
    return false
  }
  localStorage.setItem(SERVER_ORIGIN_KEY, normalized)
  return true
}

export function getApiBase() {
  const origin = getServerOrigin()
  if (origin) {
    return `${origin}/api`
  }
  return import.meta.env.VITE_API_BASE_URL || '/api'
}

export function getMediaBase() {
  const origin = getServerOrigin()
  if (origin) {
    return origin
  }
  const apiBase = import.meta.env.VITE_API_BASE_URL
  if (apiBase && /^https?:\/\//i.test(apiBase)) {
    try {
      return new URL(apiBase).origin
    } catch {
      return ''
    }
  }
  return ''
}

export function mediaUrl(url) {
  if (!url) {
    return ''
  }
  if (/^(https?:|data:|blob:)/i.test(url)) {
    return url
  }
  const base = getMediaBase()
  if (!base) {
    return url
  }
  return `${base}${url.startsWith('/') ? url : `/${url}`}`
}
