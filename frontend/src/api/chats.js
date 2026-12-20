import { http } from './http'

export function listChatThreads(config = {}) {
  return http.get('/chats/threads', config)
}

export function startChat(itemId) {
  return http.post('/chats/threads', { item_id: itemId })
}

export function getChatThread(threadId, config = {}) {
  return http.get(`/chats/threads/${threadId}`, config)
}

export function sendChatMessage(threadId, payload) {
  return http.post(`/chats/threads/${threadId}/messages`, payload)
}

export function markChatThreadRead(threadId, config = {}) {
  return http.post(`/chats/threads/${threadId}/read`, {}, config)
}
