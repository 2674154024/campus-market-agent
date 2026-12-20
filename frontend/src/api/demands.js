import { http } from './http'

export function parseDemand(text) {
  return http.post('/demands/parse', { text })
}

export function listDemands(params) {
  return http.get('/demands', { params })
}

export function getDemand(demandId) {
  return http.get(`/demands/${demandId}`)
}

export function listMyDemands(params) {
  return http.get('/demands/mine', { params })
}

export function createDemand(payload) {
  return http.post('/demands', payload)
}

export function updateDemand(demandId, payload) {
  return http.patch(`/demands/${demandId}`, payload)
}
