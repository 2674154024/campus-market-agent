import { http } from './http'

export function createCategory(payload) {
  return http.post('/admin/categories', payload)
}

export function updateCategory(categoryId, payload) {
  return http.patch(`/admin/categories/${categoryId}`, payload)
}

export function deleteCategory(categoryId) {
  return http.delete(`/admin/categories/${categoryId}`)
}

export function listAdminItems(params) {
  return http.get('/admin/items', { params })
}

export function setAdminItemStatus(itemId, status) {
  return http.patch(`/admin/items/${itemId}/status`, { status })
}

export function listAdminDemands(params) {
  return http.get('/admin/demands', { params })
}

export function setAdminDemandStatus(demandId, status) {
  return http.patch(`/admin/demands/${demandId}/status`, { status })
}

export function listAdminReports(params) {
  return http.get('/admin/reports', { params })
}

export function reviewReport(reportId, payload) {
  return http.patch(`/admin/reports/${reportId}`, payload)
}

export function listKnowledgeDocs(params) {
  return http.get('/admin/knowledge-docs', { params })
}

export function getKnowledgeDoc(docId) {
  return http.get(`/admin/knowledge-docs/${docId}`)
}

export function createKnowledgeDoc(payload) {
  return http.post('/admin/knowledge-docs', payload)
}

export function updateKnowledgeDoc(docId, payload) {
  return http.patch(`/admin/knowledge-docs/${docId}`, payload)
}

export function deleteKnowledgeDoc(docId) {
  return http.delete(`/admin/knowledge-docs/${docId}`)
}

export function listOperationLogs(params) {
  return http.get('/admin/logs', { params })
}
