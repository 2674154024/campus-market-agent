import { http } from './http'

export function getNotificationSummary(config = {}) {
  return http.get('/notifications/summary', config)
}
