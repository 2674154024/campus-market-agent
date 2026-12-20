<script setup>
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import {
  getChatThread,
  markChatThreadRead,
  sendChatMessage,
} from '@/api/chats'
import { useAuthStore } from '@/stores/auth'
import { mediaUrl } from '@/config/appRuntime'
import { conditionLabel, formatPrice } from '@/utils/format'
import ChatComposer from '@/components/chat/ChatComposer.vue'
import MessageBubble from '@/components/chat/MessageBubble.vue'
import UserReputationDialog from '@/components/UserReputationDialog.vue'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()

const loading = ref(true)
const thread = ref(null)
const sending = ref(false)
const markingRead = ref(false)
const messagesRef = ref(null)
const composerRef = ref(null)
const profileVisible = ref(false)
const profileTarget = ref(null)
let pollTimer = null

async function loadThread({ silent = false } = {}) {
  if (!silent) {
    loading.value = true
  }
  try {
    const data = await getChatThread(route.params.id)
    thread.value = data
    await nextTick()
    scrollToBottom()
    if (data.unread_count > 0 && !document.hidden) {
      markRead(data.id)
    }
  } catch (error) {
    if (!silent) {
      thread.value = null
      ElMessage.error(error.message || '加载会话失败，请稍后重试')
    }
  } finally {
    if (!silent) {
      loading.value = false
    }
  }
}

function scrollToBottom() {
  const element = messagesRef.value
  if (element) {
    element.scrollTop = element.scrollHeight
  }
}

async function markRead(threadId) {
  if (markingRead.value) {
    return
  }
  markingRead.value = true
  try {
    await markChatThreadRead(threadId, { silent: true })
  } catch {
    // 已读回执失败不影响聊天，拦截器已静默处理
  } finally {
    markingRead.value = false
  }
}

async function send(payload) {
  if (sending.value || !thread.value || !payload) {
    return
  }
  sending.value = true
  try {
    const message = await sendChatMessage(thread.value.id, payload)
    thread.value.messages.push(message)
    thread.value.unread_count = 0
    composerRef.value?.clear()
    await nextTick()
    scrollToBottom()
  } catch {
    // 错误提示由 axios 拦截器统一处理
  } finally {
    sending.value = false
  }
}

watch(
  () => route.params.id,
  async () => {
    thread.value = null
    await loadThread()
  },
  { immediate: true },
)

onMounted(() => {
  pollTimer = window.setInterval(() => {
    if (thread.value) {
      loadThread({ silent: true })
    }
  }, 5000)
})

onBeforeUnmount(() => {
  if (pollTimer) {
    window.clearInterval(pollTimer)
  }
})

function isBuyer() {
  return thread.value?.buyer?.id === auth.user?.id
}

function counterpartName() {
  const user = thread.value?.counterpart || {}
  return user.nickname || user.username || '对方'
}

function counterpartRole() {
  return isBuyer() ? '卖家' : '买家'
}

function counterpartContext() {
  return isBuyer() ? '你正在咨询卖家' : '买家正在咨询你'
}

function avatarText() {
  return counterpartName().slice(0, 1).toUpperCase()
}

function openProfile(user) {
  if (!user?.id) {
    return
  }
  profileTarget.value = user
  profileVisible.value = true
}

function isOwn(message) {
  return message.sender?.id === auth.user?.id
}

function coverUrl() {
  return mediaUrl(thread.value?.item?.image_urls?.[0] || '')
}

function threadItemStatus() {
  return thread.value?.item?.status === 'active' ? '在售' : '已下架'
}
</script>

<template>
  <section class="page-shell chat-page">
    <div class="detail-topbar">
      <el-button text @click="router.push({ name: 'messages' })">
        <el-icon><ArrowLeft /></el-icon>
        返回消息
      </el-button>
      <span class="detail-crumb">商品咨询</span>
    </div>

    <div v-loading="loading" class="chat-layout">
      <template v-if="thread">
        <div class="panel chat-conversation-panel">
          <div class="chat-header">
            <div class="chat-counterpart">
              <button
                type="button"
                class="chat-profile-trigger"
                aria-label="查看对方资料"
                title="查看对方资料"
                @click="openProfile(thread.counterpart)"
              >
                <el-avatar
                  :size="50"
                  :src="mediaUrl(thread.counterpart?.avatar_url) || undefined"
                  class="chat-avatar"
                >
                  {{ avatarText() }}
                </el-avatar>
              </button>
              <div>
                <span class="section-kicker">CONVERSATION</span>
                <h1>
                  <button
                    type="button"
                    class="chat-profile-name"
                    @click="openProfile(thread.counterpart)"
                  >
                    {{ counterpartName() }}
                  </button>
                </h1>
                <p>
                  {{ counterpartRole() }} · {{ counterpartContext() }}
                  <span v-if="thread.counterpart?.campus">
                    · {{ thread.counterpart.campus }}
                  </span>
                </p>
              </div>
            </div>
            <el-button
              plain
              round
              @click="router.push({ name: 'item-detail', params: { id: thread.item.id } })"
            >
              <el-icon><Goods /></el-icon>
              查看商品
            </el-button>
          </div>

          <div ref="messagesRef" class="order-message-list chat-message-list">
            <div v-if="!thread.messages.length" class="order-message-empty">
              <el-icon><ChatDotRound /></el-icon>
              <span>还没有消息，发一条消息开始咨询吧。</span>
            </div>
            <MessageBubble
              v-for="message in thread.messages"
              :key="message.id"
              :message="message"
              :own="isOwn(message)"
              @view-user="openProfile"
            />
          </div>

          <ChatComposer
            ref="composerRef"
            :sending="sending"
            placeholder="确认成色、配件、面交时间，或礼貌议价……"
            hint="Enter 发送，Shift + Enter 换行 · 请勿脱离平台转账或泄露银行卡、验证码"
            @send="send"
          />
        </div>

        <aside class="panel chat-info-panel">
          <span class="section-kicker">ITEM</span>
          <h2>咨询的商品</h2>
          <RouterLink
            :to="{ name: 'item-detail', params: { id: thread.item.id } }"
            class="chat-item-card"
          >
            <div class="chat-item-cover">
              <img
                v-if="coverUrl()"
                :src="coverUrl()"
                :alt="thread.item.title"
              />
              <div v-else class="chat-item-placeholder">
                <el-icon><Picture /></el-icon>
              </div>
            </div>
            <div class="chat-item-info">
              <strong>{{ thread.item.title }}</strong>
              <div class="chat-item-line">
                <span class="chat-item-price">¥{{ formatPrice(thread.item.price) }}</span>
                <span class="chat-item-status" :class="{ 'is-offline': thread.item.status !== 'active' }">
                  {{ threadItemStatus() }}
                </span>
              </div>
              <span class="chat-item-meta">
                {{ conditionLabel(thread.item.condition) }}
                ·
                {{ thread.item.location || '校内面交' }}
              </span>
            </div>
          </RouterLink>

          <div class="chat-info-note">
            <p>先确认商品是否还在，再核对成色、配件和瑕疵。</p>
            <p>面交请选择校内公共场所，验货后再确认完成。</p>
          </div>

          <el-button
            v-if="isBuyer() && thread.item.status === 'active'"
            type="primary"
            class="chat-order-button"
            @click="router.push({ name: 'item-detail', params: { id: thread.item.id } })"
          >
            查看商品并下单
          </el-button>
        </aside>
      </template>

      <el-empty
        v-else-if="!loading"
        description="会话不存在，或你没有查看权限。"
      >
        <el-button type="primary" @click="router.push({ name: 'messages' })">
          返回消息
        </el-button>
      </el-empty>
    </div>

    <UserReputationDialog
      v-model="profileVisible"
      :user-id="profileTarget?.id || 0"
      :user-name="profileTarget?.nickname || profileTarget?.username || ''"
      :user="profileTarget"
    />
  </section>
</template>

<style scoped>
.chat-page {
  max-width: 1180px;
  padding-bottom: 48px;
}

.chat-layout {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 310px;
  gap: 20px;
  align-items: start;
  min-height: 340px;
}

.chat-conversation-panel {
  padding: 24px;
  min-width: 0;
}

.chat-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding-bottom: 18px;
  margin-bottom: 14px;
  border-bottom: 1px solid var(--line);
}

.chat-counterpart {
  display: flex;
  align-items: center;
  gap: 14px;
  min-width: 0;
}

.chat-avatar {
  flex-shrink: 0;
  background: var(--teal-soft);
  color: var(--teal);
  font-family: var(--font-display);
  font-size: 20px;
  font-weight: 700;
}

.chat-profile-trigger {
  display: inline-flex;
  flex-shrink: 0;
  padding: 0;
  border: 0;
  border-radius: 50%;
  background: transparent;
  line-height: 0;
  cursor: pointer;
}

.chat-profile-trigger:focus-visible,
.chat-profile-name:focus-visible {
  outline: 2px solid var(--teal);
  outline-offset: 3px;
}

.chat-profile-name {
  padding: 0;
  border: 0;
  border-radius: 4px;
  background: transparent;
  color: inherit;
  font: inherit;
  text-align: left;
  cursor: pointer;
}

.chat-profile-name:hover {
  color: var(--teal);
}

.chat-counterpart h1 {
  margin: 2px 0 2px;
  font-family: var(--font-display);
  font-size: 23px;
  line-height: 1.25;
}

.chat-counterpart p {
  margin: 0;
  color: var(--muted);
  font-size: 12px;
}

.chat-message-list {
  height: min(56vh, 470px);
  min-height: 320px;
  max-height: 470px;
  padding-right: 8px;
}

.chat-info-panel {
  padding: 22px;
}

.chat-info-panel h2 {
  margin: 2px 0 14px;
  font-family: var(--font-display);
  font-size: 20px;
}

.chat-item-card {
  display: block;
  overflow: hidden;
  border: 1px solid var(--line);
  border-radius: 14px;
  background: #fbf7ef;
  transition: border-color 0.18s ease, transform 0.18s ease;
}

.chat-item-card:hover {
  border-color: #b9d5ce;
  transform: translateY(-1px);
}

.chat-item-cover {
  height: 150px;
  background: #f2ebdf;
}

.chat-item-cover img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.chat-item-placeholder {
  display: flex;
  width: 100%;
  height: 100%;
  align-items: center;
  justify-content: center;
  color: #b5a997;
  font-size: 34px;
}

.chat-item-info {
  padding: 13px 14px 14px;
}

.chat-item-info strong {
  display: block;
  overflow: hidden;
  color: var(--ink);
  font-size: 14px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.chat-item-line {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-top: 5px;
}

.chat-item-price {
  color: var(--teal);
  font-size: 17px;
  font-weight: 800;
}

.chat-item-status {
  flex-shrink: 0;
  padding: 2px 8px;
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

.chat-item-meta {
  display: block;
  margin-top: 5px;
  color: var(--muted);
  font-size: 11px;
}

.chat-info-note {
  margin: 16px 0;
  padding: 12px 14px;
  border-left: 3px solid var(--orange);
  border-radius: 0 8px 8px 0;
  background: #fbf7ef;
  color: #786f62;
  font-size: 12px;
  line-height: 1.75;
}

.chat-info-note p {
  margin: 0;
}

.chat-info-note p + p {
  margin-top: 7px;
}

.chat-order-button {
  width: 100%;
  height: 38px;
}

@media (max-width: 900px) {
  .chat-layout {
    grid-template-columns: 1fr;
  }

  .chat-info-panel {
    order: -1;
  }
}

@media (max-width: 640px) {
  .chat-conversation-panel,
  .chat-info-panel {
    padding: 16px;
  }

  .chat-header {
    align-items: flex-start;
    flex-wrap: wrap;
  }

  .chat-counterpart h1 {
    font-size: 20px;
  }

  .chat-message-list {
    height: 54vh;
    min-height: 300px;
  }

  .chat-item-cover {
    height: 160px;
  }
}
</style>
