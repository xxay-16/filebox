import axios from 'axios'

const api = axios.create({
  baseURL: '/api',
  timeout: 0,
})

export async function uploadFile(file, onProgress) {
  const formData = new FormData()
  formData.append('file', file)
  const resp = await api.post('/files/upload', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
    onUploadProgress: (e) => {
      if (onProgress && e.total) {
        onProgress(Math.round((e.loaded / e.total) * 100))
      }
    },
  })
  return resp.data
}

export async function initChunkUpload(filename, size, chunkSize, totalChunks, contentType) {
  const resp = await api.post('/files/chunk/init', {
    filename,
    size,
    chunk_size: chunkSize,
    total_chunks: totalChunks,
    content_type: contentType,
  })
  return resp.data
}

export async function uploadChunk(uploadId, index, chunk, onProgress) {
  const formData = new FormData()
  formData.append('index', index)
  formData.append('chunk', chunk)
  const resp = await api.post(`/files/chunk/${uploadId}/part`, formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
    onUploadProgress: (e) => {
      if (onProgress && e.total) {
        onProgress(Math.round((e.loaded / e.total) * 100))
      }
    },
  })
  return resp.data
}

export async function completeChunkUpload(uploadId) {
  const resp = await api.post(`/files/chunk/${uploadId}/complete`)
  return resp.data
}

export async function listFiles(page = 1, pageSize = 20) {
  const resp = await api.get('/files/', { params: { page, page_size: pageSize } })
  return resp.data
}

export function getDownloadUrl(code) {
  return `/api/files/${code}/download`
}

export async function deleteFile(code) {
  const resp = await api.delete(`/files/${code}`)
  return resp.data
}
