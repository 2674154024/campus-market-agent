import { defineStore } from 'pinia'
import { login as loginApi, register as registerApi } from '@/api/auth'
import { getMe } from '@/api/users'
import { TOKEN_KEY, USER_KEY } from '@/api/http'

function readStoredUser() {
  try {
    const raw = localStorage.getItem(USER_KEY)
    return raw ? JSON.parse(raw) : null
  } catch {
    return null
  }
}

export const useAuthStore = defineStore('auth', {
  state: () => ({
    token: localStorage.getItem(TOKEN_KEY) || '',
    user: readStoredUser(),
    initialized: false,
  }),

  getters: {
    isAuthenticated: (state) => Boolean(state.token),
    isAdmin: (state) => state.user?.role === 'admin',
    displayName: (state) => state.user?.nickname || state.user?.username || '用户',
  },

  actions: {
    persistSession() {
      if (this.token) {
        localStorage.setItem(TOKEN_KEY, this.token)
      } else {
        localStorage.removeItem(TOKEN_KEY)
      }

      if (this.user) {
        localStorage.setItem(USER_KEY, JSON.stringify(this.user))
      } else {
        localStorage.removeItem(USER_KEY)
      }
    },

    setSession(payload) {
      this.token = payload.access_token
      this.user = payload.user
      this.initialized = true
      this.persistSession()
    },

    setUser(user) {
      this.user = user
      this.persistSession()
    },

    syncFromStorage() {
      this.token = localStorage.getItem(TOKEN_KEY) || ''
      this.user = readStoredUser()
      this.initialized = true
    },

    async ensureReady() {
      if (this.initialized) {
        return
      }
      if (!this.token) {
        this.initialized = true
        return
      }

      try {
        this.setUser(await getMe())
      } catch {
        this.clearSession()
      } finally {
        this.initialized = true
      }
    },

    async login(payload) {
      const session = await loginApi(payload)
      this.setSession(session)
      return session
    },

    async register(payload) {
      const session = await registerApi(payload)
      this.setSession(session)
      return session
    },

    async refreshMe() {
      if (!this.token) {
        return null
      }
      const user = await getMe()
      this.setUser(user)
      return user
    },

    clearSession() {
      this.token = ''
      this.user = null
      localStorage.removeItem(TOKEN_KEY)
      localStorage.removeItem(USER_KEY)
    },

    logout() {
      this.clearSession()
      this.initialized = true
    },
  },
})
