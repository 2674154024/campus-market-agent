import { http } from './http'

export function listCategories() {
  return http.get('/categories')
}

export function listItems(params) {
  return http.get('/items', { params })
}

export function parseItem(text) {
  return http.post('/items/parse', { text })
}

export function getItem(itemId) {
  return http.get(`/items/${itemId}`)
}

export function listMyItems(params) {
  return http.get('/items/mine', { params })
}

export function createItem(payload) {
  return http.post('/items', payload)
}

export function updateItem(itemId, payload) {
  return http.patch(`/items/${itemId}`, payload)
}
