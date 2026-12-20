<script setup>
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { listChatThreads } from '@/api/chats'
import { useAuthStore } from '@/stores/auth'
import { mediaUrl } from '@/config/appRuntime'
import { conditionLabel, formatDateTime, formatPrice } from '@/utils/format'

const router = useRouter()
const auth = useAuthStore()
const loading = ref(true)
const threads = ref([])
let pollTimer = null

async function loadThreads({ silent = false } = {}) {
  if (!silent) {
    loading.value = true
  }
  try {
    threads.value = (await listChatThreads(silent ? { silent: true } : {})) || []
  } catch {
    // 错误提示由 axios 拦截器统一处理
  } finally {
    if (!silent) {
      loading.value = false
    }
  }
}

function unreadTotal() {
  return threads.value.reduce((total, thread) => total + (thread.unread_count || 0), 0)
}

onMounted(() => {
  loadThreads()
  pollTimer = window.setInterval(() => loadThreads({ silent: true }), 5000)
})

onBeforeUnmount(() => {
  window.clearInterval(pollTimer)
})

function counterpartRole(thread) {
  return thread.seller?.id === auth.user?.id ? '买家' : '卖家'
}

function counterpartName(thread) {
  const user = thread.counterpart || {}
  return user.nickname || user.username || '对方'
}

function coverUrl(thread) {
  return mediaUrl(thread.item?.image_urls?.[0] || '')
}

function itemStatusLabel(thread) {
  return thread.item?.status === 'active' ? '在售' : '已下架'
}

function preview(thread) {
  if (!thread.last_message) {
    return '还没有消息，点击开始咨询'
  }
  if (thread.last_message.content) {
    return thread.last_message.content
  }
  if (thread.last_message.image_urls?.length) {
    return '[图片]'
  }
  return '新消息'
}

function lastTime(thread) {
  return formatDateTime(thread.last_message?.created_at || thread.updated_at)
}
</script>

<template>
  <section class="page-shell messages-page">
    <div class="page-heading with-action">
      <div>
        <span class="eyebrow">MESSAGES</span>
        <h1>我的消息</h1>
        <p>联系卖家问清成色、配件和面交时间，再决定是否下单。所有沟通都留在平台内，方便回看。</p>
      </div>
      <el-button plain round :loading="loading" @click="loadThreads">
        <el-icon><Refresh /></el-icon>
        刷新消息
      </el-button>
    </div>

    <div v-loading="loading" class="panel chat-list-panel">
      <div class="section-title-row chat-list-heading">
        <div>
          <span class="section-kicker">CONVERSATIONS</span>
          <h2>商品咨询</h2>
        </div>
        <span class="section-note">
          共 {{ threads.length }} 个会话
          <template v-if="unreadTotal()">· {{ unreadTotal() }} 条未读</template>
        </span>
      </div>

      <div v-if="threads.length" class="chat-thread-list">
        <RouterLink
          v-for="thread in threads"
          :key="thread.id"
          :to="{ name: 'chat-detail', params: { id: thread.id } }"
          class="chat-thread-item"
          :class="{ 'is-unread': thread.unread_count > 0 }"
        >
          <div class="chat-thread-cover">
            <img
              v-if="coverUrl(thread)"
              :src="coverUrl(thread)"
              :alt="thread.item?.title || '商品图片'"
            />
            <div v-else class="chat-cover-placeholder">
              <el-icon><Picture /></el-icon>
            </div>
          </div>

          <div class="chat-thread-main">
            <div class="chat-thread-title-row">
              <strong>{{ thread.item?.title || '商品已删除' }}</strong>
              <span class="chat-item-price">¥{{ formatPrice(thread.item?.price) }}</span>
            </div>
            <div class="chat-thread-meta">
              <span>{{ counterpartRole(thread) }}：{{ counterpartName(thread) }}</span>
              <span
                class="chat-item-status"
                :class="{ 'is-offline': thread.item?.status !== 'active' }"
              >
                {{ itemStatusLabel(thread) }}
              </span>
              <span v-if="thread.unread_count" class="chat-unread-badge">
                {{ thread.unread_count > 99 ? '99+' : thread.unread_count }} 条未读
              </span>
            </div>
            <p class="chat-thread-preview" :class="{ 'is-muted': !thread.last_message }">
              {{ preview(thread) }}
            </p>
            <div class="chat-thread-foot">
              <span>
                {{ conditionLabel(thread.item?.condition) }}
                ·
                {{ thread.item?.location || '校内面交' }}
              </span>
              <span>{{ lastTime(thread) }}</span>
            </div>
          </div>

          <el-icon class="chat-thread-arrow"><ArrowRight /></el-icon>
        </RouterLink>
      </div>

      <el-empty
        v-else-if="!loading"
        description="还没有商品咨询会话，去商品详情页联系卖家吧。"
      >
        <el-button type="primary" @click="router.push({ name: 'home' })">
          去逛商品
        </el-button>
      </el-empty>
    </div>
  </section>
</template>

<style scoped>
.messages-page {
  max-width: 1120px;
}

.chat-list-panel {
  padding: 28px;
}

.chat-list-heading {
  margin-bottom: 10px;
}

.chat-thread-list {
  display: flex;
  flex-direction: column;
}

.chat-thread-item {
  display: grid;
  grid-template-columns: 88px minmax(0, 1fr) 18px;
  gap: 18px;
  align-items: center;
  padding: 18px 4px;
  border-top: 1px solid var(--line);
  color: inherit;
  transition: background-color 0.18s ease;
}

.chat-thread-item:hover {
  background: #fbf7ef;
}

.chat-thread-item.is-unread {
  background: #fbf7ef;
}

.chat-thread-item.is-unread .chat-thread-preview {
  color: var(--ink);
  font-weight: 600;
}

.chat-thread-cover {
  width: 88px;
  height: 88px;
  overflow: hidden;
  border: 1px solid var(--line);
  border-radius: 14px;
  background: #f2ebdf;
}

.chat-thread-cover img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.chat-cover-placeholder {
  display: flex;
  width: 100%;
  height: 100%;
  align-items: center;
  justify-content: center;
  color: #b5a997;
  font-size: 30px;
}

.chat-thread-main {
  min-width: 0;
}

.chat-thread-title-row {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 14px;
}

.chat-thread-title-row strong {
  overflow: hidden;
  color: var(--ink);
  font-size: 15px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.chat-item-price {
  flex-shrink: 0;
  color: var(--teal);
  font-size: 15px;
  font-weight: 800;
}

.chat-thread-meta {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 4px;
  color: var(--muted);
  font-size: 12px;
}

.chat-item-status {
  padding: 1px 8px;
  border-radius: 999px;
  background: var(--teal-soft);
  color: var(--teal);
  font-size: 11px;
  font-weight: 700;
}

.chat-item-status.is-offline {
  background: #f1ebe1;
  color: #8d8375;
}

.chat-unread-badge {
  margin-left: auto;
  padding: 2px 8px;
  border-radius: 999px;
  background: #fdf0e4;
  color: #b3571d;
  font-size: 11px;
  font-weight: 700;
  white-space: nowrap;
}

.chat-thread-preview {
  display: -webkit-box;
  margin: 7px 0;
  overflow: hidden;
  color: #4f5a55;
  font-size: 13px;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
}

.chat-thread-preview.is-muted {
  color: #9a8f7f;
}

.chat-thread-foot {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  color: #988d7e;
  font-size: 11px;
}

.chat-thread-arrow {
  color: #b5a997;
}

@media (max-width: 640px) {
  .chat-list-panel {
    padding: 20px 16px;
  }

  .chat-thread-item {
    grid-template-columns: 64px minmax(0, 1fr);
    gap: 12px;
  }

  .chat-thread-cover {
    width: 64px;
    height: 64px;
    border-radius: 11px;
  }

  .chat-thread-arrow {
    display: none;
  }

  .chat-thread-foot {
    flex-direction: column;
    gap: 2px;
  }
}
</style>
