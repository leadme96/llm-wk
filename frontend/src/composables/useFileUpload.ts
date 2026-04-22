/** 文件上传封装 */
import { ref, type Ref } from 'vue'
import axios from 'axios'

export interface UploadOptions {
  accept?: string
  multiple?: boolean
  maxSizeMB?: number
}

export interface UploadResult {
  success: boolean
  filename?: string
  error?: string
}

export function useFileUpload(
  uploadUrl: string,
  options: UploadOptions = {}
) {
  const {
    accept,
    multiple = false,
    maxSizeMB = 10,
  } = options

  const isUploading = ref(false)
  const progress = ref(0)
  const error = ref<string | null>(null)
  const files: Ref<File[]> = ref([])

  function selectFiles(): Promise<File[]> {
    return new Promise((resolve) => {
      const input = document.createElement('input')
      input.type = 'file'
      if (accept) input.accept = accept
      if (multiple) input.multiple = true

      input.onchange = () => {
        const selected = Array.from(input.files || [])
        resolve(selected)
      }

      input.click()
    })
  }

  async function upload(file: File): Promise<UploadResult> {
    // Size check
    const sizeMB = file.size / (1024 * 1024)
    if (sizeMB > maxSizeMB) {
      return {
        success: false,
        error: `文件过大 (${sizeMB.toFixed(1)}MB)，最大允许 ${maxSizeMB}MB`,
      }
    }

    isUploading.value = true
    progress.value = 0
    error.value = null

    const formData = new FormData()
    formData.append('file', file)

    try {
      const response = await axios.post(uploadUrl, formData, {
        headers: {
          'Content-Type': 'multipart/form-data',
        },
        onUploadProgress: (e) => {
          if (e.total) {
            progress.value = Math.round((e.loaded / e.total) * 100)
          }
        },
      })

      return {
        success: true,
        filename: response.data.filename || file.name,
      }
    } catch (e: any) {
      error.value = e.response?.data?.error || e.message
      return {
        success: false,
        error: error.value || undefined,
      }
    } finally {
      isUploading.value = false
    }
  }

  async function uploadMultiple(fileList: File[]): Promise<UploadResult[]> {
    const results: UploadResult[] = []
    for (const file of fileList) {
      results.push(await upload(file))
    }
    return results
  }

  return {
    isUploading,
    progress,
    error,
    files,
    selectFiles,
    upload,
    uploadMultiple,
  }
}
