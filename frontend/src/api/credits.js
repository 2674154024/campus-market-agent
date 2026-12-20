import { http } from './http'

export function getMyCredit() {
  return http.get('/credits/me')
}

export function getUserCredit(userId) {
  return http.get(`/credits/${userId}`)
}
