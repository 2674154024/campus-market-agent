import { http } from './http'

export function listMyOrders(params) {
  return http.get('/orders', { params })
}

export function getOrder(orderId, config = {}) {
  return http.get(`/orders/${orderId}`, config)
}

export function createOrder(payload) {
  return http.post('/orders', payload)
}

export function performOrderAction(orderId, action, reason = '') {
  return http.post(`/orders/${orderId}/actions`, {
    action,
    reason: reason || null,
  })
}

export function listOrderMessages(orderId, config = {}) {
  return http.get(`/orders/${orderId}/messages`, config)
}

export function sendOrderMessage(orderId, payload) {
  return http.post(`/orders/${orderId}/messages`, payload)
}

export function markOrderMessagesRead(orderId, config = {}) {
  return http.post(`/orders/${orderId}/messages/read`, {}, config)
}
