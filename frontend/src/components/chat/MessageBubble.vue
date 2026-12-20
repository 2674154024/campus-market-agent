<script setup>
import { computed } from 'vue'
import { mediaUrl } from '@/config/appRuntime'
import { formatDateTime } from '@/utils/format'

const props = defineProps({
  message: { type: Object, required: true },
  own: { type: Boolean, default: false },
})
const emit = defineEmits(['view-user'])

const senderName = computed(
  () => props.message.sender?.nickname || props.message.sender?.username || '用户',
)
const senderInitial = computed(() => senderName.value.slice(0, 1).toUpperCase())
const imageUrls = computed(() => (props.message.image_urls || []).map(mediaUrl))
</script>

<template>
  <div class="chat-message-row" :class="{ 'is-own': own }">
    <button
      type="button"
      class="chat-message-avatar-button"
      :aria-label="`查看 ${senderName} 的资料`"
      :title="`查看 ${senderName} 的资料`"
      :disabled="!message.sender"
      @click="emit('view-user', message.sender)"
    >
      <el-avatar
        :size="34"
        :src="mediaUrl(message.sender?.avatar_url) || undefined"
        class="chat-message-avatar"
      >
        {{ senderInitial }}
      </el-avatar>
    </button>

    <article class="order-message" :class="{ 'is-own': own }">
      <span class="order-message-sender">{{ senderName }}</span>
      <p v-if="message.content">{{ message.content }}</p>
      <div
        v-if="imageUrls.length"
        class="order-message-images"
        :class="{ 'is-single': imageUrls.length === 1 }"
      >
        <el-image
          v-for="(url, index) in imageUrls"
          :key="`${url}-${index}`"
          :src="url"
          :alt="`消息图片 ${index + 1}`"
          :preview-src-list="imageUrls"
          :initial-index="index"
          fit="cover"
          preview-teleported
          lazy
          class="order-message-image"
        />
      </div>
      <time>{{ formatDateTime(message.created_at) }}</time>
    </article>
  </div>
</template>
