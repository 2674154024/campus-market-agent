import { http } from './http'

export function getAssistantStatus() {
  return http.get('/assistant/status')
}

export function getAssistantGuide(role = 'buyer') {
  return http.get('/assistant/guide', { params: { role } })
}

export function evaluatePrice(payload) {
  return http.post('/assistant/price', payload)
}

export function generateCommunication(payload) {
  return http.post('/assistant/communication', payload)
}

export function assessRisk(payload) {
  return http.post('/assistant/risk', payload)
}

export function answerQuestion(payload) {
  return http.post('/assistant/qa', payload)
}

export function buildBrief(payload) {
  return http.post('/assistant/brief', payload)
}

export function listRiskReviews(params) {
  return http.get('/admin/risk-reviews', { params })
}

export function reviewRiskReview(reviewId, payload) {
  return http.patch(`/admin/risk-reviews/${reviewId}`, payload)
}
