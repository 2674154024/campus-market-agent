import { http } from './http'

export function createReview(orderId, payload) {
  return http.post(`/reviews/orders/${orderId}`, payload)
}

export function listUserReviews(userId, params) {
  return http.get(`/reviews/users/${userId}`, { params })
}
