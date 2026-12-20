<script setup>
import { computed, nextTick, onBeforeUnmount, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { uploadImage } from '@/api/uploads'
import { mediaUrl } from '@/config/appRuntime'
import EmojiPicker from './EmojiPicker.vue'

const MAX_IMAGES = 3
const MAX_IMAGE_SIZE = 5 * 1024 * 1024
const ACCEPTED_TYPES = ['image/jpeg', 'image/png', 'image/webp']

const props = defineProps({
  placeholder: { type: String, default: '输入消息……' },
  hint: { type: String, default: 'Enter 发送，Shift + Enter 换行' },
  sending: { type: Boolean, default: false },
})
const emit = defineEmits(['send'])

const text = ref('')
const images = ref([])
const uploading = ref(0)
const inputRef = ref(null)
const fileInput = ref(null)
let uploadSeq = 0

const canSend = computed(
  () =>
    !props.sending
    && uploading.value === 0
    && (text.value.trim().length > 0 || images.value.length > 0),
)
const canAddImages = computed(
  () => uploading.value === 0 && images.value.length < MAX_IMAGES,
)
const shownHint = computed(
  () => (uploading.value > 0 ? '图片上传中，请稍候……' : props.hint),
)

function chooseImages() {
  if (!canAddImages.value) {
    return
  }
  fileInput.value?.click()
}

function handleFileChange(event) {
  const files = Array.from(event.target.files || [])
  event.target.value = ''
  if (!files.length) {
    return
  }

  const slots = Math.max(0, MAX_IMAGES - images.value.length)
  if (files.length > slots) {
    ElMessage.warning(`每条消息最多发送 ${MAX_IMAGES} 张图片`)
  }
  for (const file of files.slice(0, slots)) {
    if (!ACCEPTED_TYPES.includes(file.type)) {
      ElMessage.warning('仅支持 JPG、PNG、WEBP 格式的图片')
      continue
    }
    if (file.size > MAX_IMAGE_SIZE) {
      ElMessage.warning('单张图片不能超过 5MB')
      continue
    }
    addFile(file)
  }
}

function addFile(file) {
  const localUrl = URL.createObjectURL(file)
  const uid = ++uploadSeq
  images.value.push({ uid, url: localUrl, localUrl, uploading: true })
  uploading.value += 1
  uploadImage(file)
    .then((result) => {
      const target = images.value.find((image) => image.uid === uid)
      if (!target) {
        return
      }
      URL.revokeObjectURL(localUrl)
      target.localUrl = null
      target.url = result.url
      target.uploading = false
    })
    .catch(() => {
      removeImage(uid)
    })
    .finally(() => {
      uploading.value -= 1
    })
}

function removeImage(uid) {
  const index = images.value.findIndex((image) => image.uid === uid)
  if (index < 0) {
    return
  }
  const [removed] = images.value.splice(index, 1)
  if (removed.localUrl) {
    URL.revokeObjectURL(removed.localUrl)
  }
}

function insertEmoji(emoji) {
  const element = inputRef.value?.textarea || inputRef.value?.input
  const start = element?.selectionStart ?? text.value.length
  const end = element?.selectionEnd ?? text.value.length
  const next = `${text.value.slice(0, start)}${emoji}${text.value.slice(end)}`.slice(0, 1000)
  text.value = next
  nextTick(() => {
    const target = inputRef.value?.textarea || inputRef.value?.input
    if (!target) {
      return
    }
    target.focus()
    const position = Math.min(start + emoji.length, next.length)
    target.setSelectionRange(position, position)
  })
}

function handleKeydown(event) {
  if (event.key !== 'Enter' || event.shiftKey) {
    return
  }
  if (event.isComposing || event.keyCode === 229) {
    return
  }
  event.preventDefault()
  submit()
}

function submit() {
  if (!canSend.value) {
    return
  }
  emit('send', {
    content: text.value.trim(),
    image_urls: images.value.map((image) => image.url),
  })
}

function clear() {
  for (const image of images.value) {
    if (image.localUrl) {
      URL.revokeObjectURL(image.localUrl)
    }
  }
  text.value = ''
  images.value = []
  if (fileInput.value) {
    fileInput.value.value = ''
  }
}

onBeforeUnmount(() => {
  for (const image of images.value) {
    if (image.localUrl) {
      URL.revokeObjectURL(image.localUrl)
    }
  }
})

defineExpose({ clear })
</script>

<template>
  <div class="chat-composer" :class="{ 'is-uploading': uploading > 0 }">
    <div v-if="images.length" class="chat-composer-images">
      <div v-for="image in images" :key="image.uid" class="chat-composer-image">
        <img :src="mediaUrl(image.url)" alt="待发送图片预览" />
        <button
          type="button"
          class="chat-composer-remove"
          aria-label="移除图片"
          title="移除"
          @click="removeImage(image.uid)"
        >
          ×
        </button>
        <span v-if="image.uploading" class="chat-composer-uploading">上传中</span>
      </div>
    </div>

    <el-input
      ref="inputRef"
      v-model="text"
      type="textarea"
      :rows="2"
      maxlength="1000"
      show-word-limit
      resize="none"
      :placeholder="placeholder"
      @keydown="handleKeydown"
    />

    <div class="chat-composer-toolbar">
      <div class="chat-composer-tools">
        <EmojiPicker @pick="insertEmoji" />
        <button
          type="button"
          class="chat-tool-button"
          :disabled="!canAddImages"
          aria-label="添加图片"
          title="图片"
          @click="chooseImages"
        >
          <el-icon><Picture /></el-icon>
        </button>
        <input
          ref="fileInput"
          class="chat-file-input"
          type="file"
          accept="image/jpeg,image/png,image/webp"
          multiple
          @change="handleFileChange"
        />
      </div>
      <span class="chat-composer-count">{{ images.length }}/{{ MAX_IMAGES }} 张图片</span>
      <el-button
        type="primary"
        class="chat-composer-send"
        :loading="sending"
        :disabled="!canSend"
        @click="submit"
      >
        发送
      </el-button>
    </div>

    <p class="chat-composer-hint">{{ shownHint }}</p>
  </div>
</template>
