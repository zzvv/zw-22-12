import request from './request.js'

export function listHealthRecords(params) {
  return request.get('/health-records', { params })
}

export function createHealthRecord(data) {
  return request.post('/health-records', data)
}

export function updateHealthRecord(id, data) {
  return request.put(`/health-records/${id}`, data)
}

export function deleteHealthRecord(id) {
  return request.delete(`/health-records/${id}`)
}

export function getReminders() {
  return request.get('/health-records/reminders')
}

export function updateHealthRecordStatus(id, data) {
  return request.put(`/health-records/${id}/status`, data)
}

export function listReminderTasks(params) {
  return request.get('/health-records/tasks', { params })
}

export function generateMissingTasks() {
  return request.post('/health-records/tasks/generate')
}

export function batchUpdateTasks(data) {
  return request.put('/health-records/tasks/batch', data)
}

export function updateReminderTask(id, status, contactNote) {
  return request.put(`/health-records/tasks/${id}`, null, {
    params: { status, contact_note: contactNote }
  })
}

export function getTaskStats() {
  return request.get('/health-records/tasks/stats')
}
