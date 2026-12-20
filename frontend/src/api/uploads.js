import { http } from './http'

export function uploadImage(file) {
  const formData = new FormData()
  formData.append('file', file)
  return http.post('/uploads/images', formData, { timeout: 60000 })
}
