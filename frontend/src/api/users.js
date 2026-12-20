import { http } from './http'

export function getMe() {
  return http.get('/users/me', { skipAuthRedirect: true, silent: true })
}

export function updateMe(payload) {
  return http.patch('/users/me', payload)
}

export function changePassword(payload) {
  return http.post('/users/me/password', payload)
}

export function listUsers(params) {
  return http.get('/admin/users', { params })
}

export function setUserStatus(userId, isActive) {
  return http.patch(`/admin/users/${userId}/status`, { is_active: isActive })
}
