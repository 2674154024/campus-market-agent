import { http } from './http'

export function listAgents() {
  return http.get('/agents')
}
