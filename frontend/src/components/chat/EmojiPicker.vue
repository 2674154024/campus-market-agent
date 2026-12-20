<script setup>
import { ref } from 'vue'

const emit = defineEmits(['pick'])
const visible = ref(false)
const emojis = [
  '😀', '😄', '😁', '😂', '🤣', '😊', '😍', '😘', '😎', '🤔',
  '😅', '😢', '😭', '😡', '👍', '👎', '👌', '🙏', '👏', '💪',
  '❤️', '💔', '🎉', '✨', '🔥', '✅', '❓', '😉', '😋', '🤗',
  '😴', '🤝', '💰', '📦', '🚲', '📚', '🎧', '📱', '💻', '🪑',
]

function pick(emoji) {
  emit('pick', emoji)
  visible.value = false
}
</script>

<template>
  <el-popover
    v-model:visible="visible"
    trigger="click"
    placement="top-start"
    :width="296"
    :show-arrow="false"
    popper-class="emoji-picker-popover"
  >
    <template #reference>
      <button type="button" class="chat-tool-button" aria-label="选择表情" title="表情">
        <span aria-hidden="true">😊</span>
      </button>
    </template>
    <div class="emoji-picker" role="group" aria-label="常用表情">
      <button
        v-for="emoji in emojis"
        :key="emoji"
        type="button"
        class="emoji-picker-item"
        :aria-label="`插入表情 ${emoji}`"
        @click="pick(emoji)"
      >
        {{ emoji }}
      </button>
    </div>
  </el-popover>
</template>
