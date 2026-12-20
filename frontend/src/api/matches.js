import { http } from './http'

export function matchDemand(demandId, params) {
  return http.get(`/matches/demands/${demandId}`, { params })
}

export function matchItem(itemId, params) {
  return http.get(`/matches/items/${itemId}`, { params })
}
