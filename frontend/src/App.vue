<script setup>
import { ref } from 'vue'
import {
  uploadFile,
  initChunkUpload,
  uploadChunk,
  completeChunkUpload,
  getDownloadUrl,
} from './api.js'

const CHUNK_SIZE = 5 * 1024 * 1024

const uploads = ref([])
const isDragging = ref(false)
const fileInput = ref(null)
const downloadCode = ref('')
const toast = ref({ show: false, message: '' })

function handleDragOver(e) {
  e.preventDefault()
  isDragging.value = true
}

function handleDragLeave() {
  isDragging.value = false
}

function handleDrop(e) {
  e.preventDefault()
  isDragging.value = false
  const files = Array.from(e.dataTransfer.files)
  files.forEach((f) => addUpload(f))
}

function handleFileSelect(e) {
  const files = Array.from(e.target.files)
  files.forEach((f) => addUpload(f))
  e.target.value = ''
}

function addUpload(file) {
  const id = Date.now() + Math.random().toString(36).slice(2)
  uploads.value.unshift({
    id,
    file,
    filename: file.name,
    size: file.size,
    progress: 0,
    status: 'pending',
    code: null,
    error: null,
    speed: null,
    remainingTime: null,
  })
  startUpload(id, file)
}

function formatSpeed(bytesPerSecond) {
  if (!bytesPerSecond || bytesPerSecond <= 0) return null
  return formatBytes(bytesPerSecond) + '/s'
}

function formatRemainingTime(seconds) {
  if (!seconds || seconds <= 0) return null
  if (seconds < 60) return `${Math.round(seconds)}秒`
  if (seconds < 3600) return `${Math.floor(seconds / 60)}分${Math.round(seconds % 60)}秒`
  return `${Math.floor(seconds / 3600)}时${Math.round((seconds % 3600) / 60)}分`
}

async function startUpload(id, file) {
  const item = uploads.value.find((u) => u.id === id)
  if (!item) return

  item.status = 'uploading'

  try {
    if (file.size <= CHUNK_SIZE) {
      await uploadSmallFile(item, file)
    } else {
      await uploadLargeFile(item, file)
    }
    item.status = 'done'
    item.speed = null
    item.remainingTime = null
  } catch (err) {
    item.status = 'error'
    item.error = err.message || String(err)
    item.speed = null
    item.remainingTime = null
  }
}

async function uploadSmallFile(item, file) {
  let startTime = null
  let lastLoaded = 0

  const result = await uploadFile(file, (p) => {
    const now = Date.now()
    if (startTime === null) {
      startTime = now
      lastLoaded = 0
    }
    
    const loaded = (p / 100) * file.size
    const elapsed = (now - startTime) / 1000
    
    if (elapsed > 0.5) {
      const speed = (loaded - lastLoaded) / elapsed
      item.speed = formatSpeed(speed)
      const remaining = file.size - loaded
      if (speed > 0) {
        item.remainingTime = formatRemainingTime(remaining / speed)
      }
      lastLoaded = loaded
      startTime = now
    }
    
    item.progress = p
  })
  item.code = result.code
}

async function uploadLargeFile(item, file) {
  const totalChunks = Math.ceil(file.size / CHUNK_SIZE)
  const init = await initChunkUpload(file.name, file.size, CHUNK_SIZE, totalChunks, file.type || null)
  const uploadId = init.upload_id

  let uploadedBytes = 0
  let startTime = Date.now()
  let lastUploadedBytes = 0

  for (let i = 0; i < totalChunks; i++) {
    const start = i * CHUNK_SIZE
    const end = Math.min(start + CHUNK_SIZE, file.size)
    const chunk = file.slice(start, end)
    const chunkSize = end - start

    await uploadChunk(uploadId, i, chunk, (chunkProgress) => {
      const chunkUploaded = (chunkProgress / 100) * chunkSize
      const totalUploaded = uploadedBytes + chunkUploaded
      item.progress = Math.round((totalUploaded / file.size) * 100)

      const now = Date.now()
      const elapsed = (now - startTime) / 1000
      if (elapsed > 0.3) {
        const bytesInPeriod = totalUploaded - lastUploadedBytes
        const speed = bytesInPeriod / elapsed
        item.speed = formatSpeed(speed)
        const remaining = file.size - totalUploaded
        if (speed > 0) {
          item.remainingTime = formatRemainingTime(remaining / speed)
        }
        lastUploadedBytes = totalUploaded
        startTime = now
      }
    })

    uploadedBytes = end
    item.progress = Math.round((uploadedBytes / file.size) * 100)
  }

  item.status = 'merging'
  item.speed = null
  item.remainingTime = null

  const result = await completeChunkUpload(uploadId)
  item.code = result.code
}

function formatBytes(bytes) {
  if (bytes === 0) return '0 B'
  const k = 1024
  const sizes = ['B', 'KB', 'MB', 'GB']
  const i = Math.floor(Math.log(bytes) / Math.log(k))
  return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i]
}

function showToast(message) {
  toast.value = { show: true, message }
  setTimeout(() => {
    toast.value.show = false
  }, 2000)
}

function copyCode(code) {
  navigator.clipboard.writeText(code)
  showToast('文件码已复制')
}

function copyDownloadLink(code) {
  const link = window.location.origin + getDownloadUrl(code)
  navigator.clipboard.writeText(link)
  showToast('链接已复制')
}

function downloadFile(code) {
  window.open(getDownloadUrl(code), '_blank')
}

function handleDownloadByCode() {
  const code = downloadCode.value.trim()
  if (code) {
    downloadFile(code)
  }
}

function clearUploads() {
  uploads.value = uploads.value.filter(item => item.status === 'uploading' || item.status === 'merging')
}
</script>

<template>
  <div class="app">
    <transition name="toast">
      <div v-if="toast.show" class="toast">
        <span class="toast-icon">✓</span>
        {{ toast.message }}
      </div>
    </transition>

    <header class="header">
      <div class="header-content">
        <div class="logo">
          <span class="logo-icon">📦</span>
          <span class="logo-text">FileBox</span>
        </div>
        <p class="tagline">简单、快速的文件分享服务</p>
      </div>
    </header>

    <main class="main">
      <div class="grid-layout">
        <section class="card upload-card">
          <div class="card-header">
            <span class="card-icon">📤</span>
            <h2>上传文件</h2>
          </div>
          <div
            class="dropzone"
            :class="{ active: isDragging }"
            @dragover="handleDragOver"
            @dragleave="handleDragLeave"
            @drop="handleDrop"
            @click="fileInput && fileInput.click()"
          >
            <div class="dropzone-icon">📁</div>
            <p class="dropzone-text">拖拽文件到此处</p>
            <p class="dropzone-hint">或点击选择文件</p>
            <input
              ref="fileInput"
              type="file"
              multiple
              style="display: none"
              @change="handleFileSelect"
            />
          </div>
        </section>

        <section class="card download-card">
          <div class="card-header">
            <span class="card-icon">📥</span>
            <h2>下载文件</h2>
          </div>
          <div class="download-form">
            <input
              v-model="downloadCode"
              type="text"
              placeholder="输入文件码"
              class="download-input"
              @keyup.enter="handleDownloadByCode"
            />
            <button class="btn btn-primary" @click="handleDownloadByCode" :disabled="!downloadCode.trim()">
              下载
            </button>
          </div>
        </section>
      </div>

      <section class="card list-card">
        <div class="card-header">
          <div class="card-title">
            <span class="card-icon">📋</span>
            <h2>上传列表</h2>
          </div>
          <button v-if="uploads.some(u => u.status === 'done' || u.status === 'error')" 
                  class="btn btn-text" 
                  @click="clearUploads">
            清除已完成
          </button>
        </div>

        <div class="upload-list" v-if="uploads.length > 0">
          <div class="upload-item" v-for="item in uploads" :key="item.id">
            <div class="upload-main">
              <div class="upload-icon" :class="item.status">
                <span v-if="item.status === 'pending'">⏳</span>
                <span v-else-if="item.status === 'uploading'">📤</span>
                <span v-else-if="item.status === 'merging'">⚙️</span>
                <span v-else-if="item.status === 'done'">✅</span>
                <span v-else>❌</span>
              </div>
              
              <div class="upload-info">
                <div class="upload-name">{{ item.filename }}</div>
                <div class="upload-meta">
                  <span class="upload-size">{{ formatBytes(item.size) }}</span>
                  <span v-if="item.speed" class="upload-speed">{{ item.speed }}</span>
                  <span v-if="item.remainingTime" class="upload-time">剩余 {{ item.remainingTime }}</span>
                </div>
              </div>

              <div class="upload-status">
                <span :class="['status-badge', item.status]">
                  {{ item.status === 'pending' ? '等待中' : item.status === 'uploading' ? '上传中' : item.status === 'merging' ? '合并中' : item.status === 'done' ? '完成' : '错误' }}
                </span>
              </div>
            </div>

            <div class="upload-progress" v-if="item.status === 'uploading'">
              <div class="progress-bar">
                <div class="progress-fill" :style="{ width: item.progress + '%' }"></div>
              </div>
              <span class="progress-text">{{ item.progress }}%</span>
            </div>

            <div class="upload-actions" v-if="item.code">
              <div class="code-box" @click="copyCode(item.code)" title="点击复制文件码">
                <span class="code-label">文件码</span>
                <span class="code-value">{{ item.code }}</span>
              </div>
              <button class="btn btn-secondary" @click="copyDownloadLink(item.code)">
                复制下载链接
              </button>
            </div>

            <div class="upload-error" v-if="item.error">
              <span class="error-icon">⚠️</span>
              {{ item.error }}
            </div>
          </div>
        </div>

        <div class="empty-state" v-else>
          <div class="empty-icon">📂</div>
          <p>暂无上传记录</p>
        </div>
      </section>
    </main>

    <footer class="footer">
      <p>FileBox © 2025 - 简单的文件分享服务</p>
    </footer>
  </div>
</template>

<style>
* {
  box-sizing: border-box;
  margin: 0;
  padding: 0;
}

body {
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  min-height: 100vh;
  line-height: 1.6;
}

.app {
  min-height: 100vh;
  display: flex;
  flex-direction: column;
}

.header {
  background: rgba(255, 255, 255, 0.1);
  backdrop-filter: blur(10px);
  padding: 30px 20px;
  text-align: center;
  border-bottom: 1px solid rgba(255, 255, 255, 0.2);
}

.header-content {
  max-width: 1200px;
  margin: 0 auto;
}

.logo {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 12px;
  margin-bottom: 8px;
}

.logo-icon {
  font-size: 36px;
}

.logo-text {
  font-size: 32px;
  font-weight: 700;
  color: #fff;
  letter-spacing: -0.5px;
}

.tagline {
  color: rgba(255, 255, 255, 0.85);
  font-size: 16px;
}

.main {
  flex: 1;
  max-width: 1200px;
  margin: 0 auto;
  padding: 30px 20px;
  width: 100%;
}

.grid-layout {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 20px;
  margin-bottom: 20px;
}

@media (max-width: 768px) {
  .grid-layout {
    grid-template-columns: 1fr;
  }
}

.card {
  background: #fff;
  border-radius: 16px;
  padding: 24px;
  box-shadow: 0 4px 20px rgba(0, 0, 0, 0.1);
}

.card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 20px;
}

.card-title {
  display: flex;
  align-items: center;
  gap: 10px;
}

.card-icon {
  font-size: 24px;
}

.card-header h2 {
  font-size: 18px;
  font-weight: 600;
  color: #1a1a2e;
}

.dropzone {
  border: 2px dashed #d1d5db;
  border-radius: 12px;
  padding: 40px 20px;
  text-align: center;
  cursor: pointer;
  transition: all 0.3s ease;
  background: #fafafa;
}

.dropzone:hover,
.dropzone.active {
  border-color: #667eea;
  background: linear-gradient(135deg, rgba(102, 126, 234, 0.05) 0%, rgba(118, 75, 162, 0.05) 100%);
}

.dropzone-icon {
  font-size: 48px;
  margin-bottom: 12px;
}

.dropzone-text {
  font-size: 16px;
  color: #374151;
  font-weight: 500;
  margin-bottom: 4px;
}

.dropzone-hint {
  font-size: 14px;
  color: #9ca3af;
}

.download-form {
  display: flex;
  gap: 12px;
}

.download-input {
  flex: 1;
  padding: 14px 18px;
  border: 2px solid #e5e7eb;
  border-radius: 10px;
  font-size: 15px;
  outline: none;
  transition: all 0.2s;
}

.download-input:focus {
  border-color: #667eea;
  box-shadow: 0 0 0 3px rgba(102, 126, 234, 0.1);
}

.btn {
  padding: 14px 28px;
  border: none;
  border-radius: 10px;
  cursor: pointer;
  font-size: 15px;
  font-weight: 500;
  transition: all 0.2s;
  display: inline-flex;
  align-items: center;
  gap: 8px;
}

.btn-primary {
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  color: #fff;
}

.btn-primary:hover:not(:disabled) {
  transform: translateY(-2px);
  box-shadow: 0 4px 12px rgba(102, 126, 234, 0.4);
}

.btn-primary:disabled {
  opacity: 0.5;
  cursor: not-allowed;
  transform: none;
}

.btn-secondary {
  background: #f3f4f6;
  color: #374151;
  padding: 10px 16px;
  font-size: 13px;
}

.btn-secondary:hover {
  background: #e5e7eb;
}

.btn-text {
  background: transparent;
  color: #6b7280;
  padding: 8px 12px;
  font-size: 13px;
}

.btn-text:hover {
  color: #374151;
  background: #f3f4f6;
}

.list-card {
  padding: 24px;
}

.upload-list {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.upload-item {
  background: #f9fafb;
  border-radius: 12px;
  padding: 16px;
  border: 1px solid #e5e7eb;
}

.upload-main {
  display: flex;
  align-items: center;
  gap: 14px;
}

.upload-icon {
  width: 44px;
  height: 44px;
  border-radius: 10px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 20px;
  background: #e5e7eb;
}

.upload-icon.done {
  background: #d1fae5;
}

.upload-icon.error {
  background: #fee2e2;
}

.upload-icon.uploading {
  background: #dbeafe;
}

.upload-info {
  flex: 1;
  min-width: 0;
}

.upload-name {
  font-weight: 500;
  color: #1f2937;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  margin-bottom: 2px;
}

.upload-meta {
  display: flex;
  gap: 12px;
  font-size: 13px;
  color: #6b7280;
}

.upload-speed {
  color: #667eea;
  font-weight: 500;
}

.upload-time {
  color: #9ca3af;
}

.upload-status {
  flex-shrink: 0;
}

.status-badge {
  display: inline-block;
  padding: 6px 12px;
  border-radius: 20px;
  font-size: 12px;
  font-weight: 500;
}

.status-badge.pending {
  background: #f3f4f6;
  color: #6b7280;
}

.status-badge.uploading {
  background: #dbeafe;
  color: #2563eb;
}

.status-badge.merging {
  background: #fef3c7;
  color: #d97706;
}

.status-badge.done {
  background: #d1fae5;
  color: #059669;
}

.status-badge.error {
  background: #fee2e2;
  color: #dc2626;
}

.upload-progress {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-top: 12px;
  padding-top: 12px;
  border-top: 1px solid #e5e7eb;
}

.progress-bar {
  flex: 1;
  height: 6px;
  background: #e5e7eb;
  border-radius: 3px;
  overflow: hidden;
}

.progress-fill {
  height: 100%;
  background: linear-gradient(90deg, #667eea 0%, #764ba2 100%);
  border-radius: 3px;
  transition: width 0.3s ease;
}

.progress-text {
  font-size: 13px;
  font-weight: 500;
  color: #374151;
  min-width: 45px;
  text-align: right;
}

.upload-actions {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-top: 12px;
  padding-top: 12px;
  border-top: 1px solid #e5e7eb;
}

.code-box {
  display: flex;
  align-items: center;
  gap: 8px;
  background: #fff;
  border: 1px solid #e5e7eb;
  border-radius: 8px;
  padding: 8px 12px;
  cursor: pointer;
  transition: all 0.2s;
}

.code-box:hover {
  border-color: #667eea;
  background: rgba(102, 126, 234, 0.02);
}

.code-label {
  font-size: 12px;
  color: #9ca3af;
}

.code-value {
  font-family: 'SF Mono', 'Consolas', 'Monaco', monospace;
  font-size: 14px;
  font-weight: 600;
  color: #667eea;
  letter-spacing: 0.5px;
}

.upload-error {
  margin-top: 12px;
  padding-top: 12px;
  border-top: 1px solid #e5e7eb;
  color: #dc2626;
  font-size: 13px;
  display: flex;
  align-items: center;
  gap: 6px;
}

.error-icon {
  font-size: 14px;
}

.empty-state {
  text-align: center;
  padding: 60px 20px;
  color: #9ca3af;
}

.empty-icon {
  font-size: 48px;
  margin-bottom: 12px;
}

.empty-state p {
  font-size: 15px;
}

.footer {
  text-align: center;
  padding: 20px;
  color: rgba(255, 255, 255, 0.7);
  font-size: 13px;
}

.toast {
  position: fixed;
  top: 24px;
  left: 50%;
  transform: translateX(-50%);
  background: #1f2937;
  color: #fff;
  padding: 14px 24px;
  border-radius: 12px;
  font-size: 14px;
  font-weight: 500;
  z-index: 9999;
  display: flex;
  align-items: center;
  gap: 10px;
  box-shadow: 0 10px 40px rgba(0, 0, 0, 0.2);
}

.toast-icon {
  width: 20px;
  height: 20px;
  background: #10b981;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 12px;
}

.toast-enter-active,
.toast-leave-active {
  transition: all 0.3s ease;
}

.toast-enter-from,
.toast-leave-to {
  opacity: 0;
  transform: translateX(-50%) translateY(-20px);
}
</style>
