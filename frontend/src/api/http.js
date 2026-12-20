import axios from 'axios'
import { ElMessage } from 'element-plus'
import { getApiBase } from '@/config/appRuntime'

export const TOKEN_KEY = 'cm_token'
export const USER_KEY = 'cm_user'

const http = axios.create({
  baseURL: getApiBase(),
  timeout: 20000,
})

http.interceptors.request.use((config) => {
  const token = localStorage.getItem(TOKEN_KEY)
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

http.interceptors.response.use(
  (response) => {
    const payload = response.data
    if (payload && typeof payload === 'object' && 'success' in payload) {
      if (payload.success) {
        return payload.data
      }
      const message = payload.error?.message || '请求失败'
      ElMessage.error(message)
      return Promise.reject(new Error(message))
    }
    return payload
  },
  (error) => {
    if (axios.isCancel(error)) {
      return Promise.reject(error)
    }

    const payload = error.response?.data
    const detail = typeof payload?.detail === 'string' ? payload.detail : null
    const message =
      payload?.error?.message ||
      detail ||
      (error.code === 'ECONNABORTED'
        ? '请求超时，请稍后重试'
        : '网络异常，请确认后端服务已经启动')

    if (!error.config?.silent) {
      ElMessage.error(message)
    }

    const status = error.response?.status
    if (status === 401 && !error.config?.skipAuthRedirect) {
      localStorage.removeItem(TOKEN_KEY)
      localStorage.removeItem(USER_KEY)
      const { pathname, search } = window.location
      if (!['/login', '/register'].includes(pathname)) {
        const redirect = encodeURIComponent(pathname + search)
        window.location.assign(`/login?redirect=${redirect}`)
      }
    }

    return Promise.reject(error)
  },
)

export { http }
