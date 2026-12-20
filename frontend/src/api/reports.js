import { http } from './http'

export function createReport(payload) {
  return http.post('/reports', payload)
}

export function listMyReports(params) {
  return http.get('/reports/mine', { params })
}
