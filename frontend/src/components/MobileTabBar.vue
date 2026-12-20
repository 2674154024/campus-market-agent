<script setup>
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import {
  ChatDotRound,
  HomeFilled,
  Search,
  Tickets,
  UserFilled,
} from '@element-plus/icons-vue'
import { getNotificationSummary } from '@/api/notifications'
import { useAuthStore } from '@/stores/auth'

const route = useRoute()
const auth = useAuthStore()

const summary = ref({ chat_unread_total: 0, order_unread_total: 0 })
let pollTimer = null
let polling = false

const tabs = [
  { key: 'home', label: '首页', to: '/', icon: HomeFilled },
  { key: 'demands', label: '需求', to: '/demands', icon: Search },
  { key: 'messages', label: '消息', to: '/messages', icon: ChatDotRound },
  { key: 'orders', label: '订单', to: '/orders', icon: Tickets },
  { key: 'me', label: '我的', to: '/me', icon: UserFilled },
]

const activeTab = computed(() => {
  const path = route.path
  if (path === '/') {
    return 'home'
  }
  if (path.startsWith('/messages')) {
    return 'messages'
  }
  if (path.startsWith('/orders')) {
    return 'orders'
  }
  if (path.startsWith('/demands')) {
    return 'demands'
  }
  if (
    path.startsWith('/me')
    || path.startsWith('/my/')
    || path.startsWith('/admin')
    || path.startsWith('/matches')
    || path.startsWith('/assistant')
  ) {
    return 'me'
  }
  return 'home'
})

function badgeText(total) {
  return total > 99 ? '99+' : String(total)
}

async function refreshSummary() {
  if (polling || !auth.isAuthenticated) {
    return
  }
  polling = true
  try {
    const data = await getNotificationSummary({ silent: true })
    summary.value = {
      chat_unread_total: data?.chat_unread_total || 0,
      order_unread_total: data?.order_unread_total || 0,
    }
  } catch {
    // 轮询失败时保留已有角标
  } finally {
    polling = false
  }
}

function startPolling() {
  stopPolling()
  summary.value = { chat_unread_total: 0, order_unread_total: 0 }
  refreshSummary()
  pollTimer = window.setInterval(refreshSummary, 5000)
}

function stopPolling() {
  if (pollTimer) {
    window.clearInterval(pollTimer)
    pollTimer = null
  }
  summary.value = { chat_unread_total: 0, order_unread_total: 0 }
}

watch(
  () => auth.isAuthenticated,
  (authenticated) => {
    if (authenticated) {
      startPolling()
    } else {
      stopPolling()
    }
  },
  { immediate: true },
)

onBeforeUnmount(stopPolling)
</script>

<template>
  <nav class="mobile-tabbar" aria-label="移动端主导航">
    <RouterLink
      v-for="tab in tabs"
      :key="tab.key"
      :to="tab.to"
      class="mobile-tabbar-item"
      :class="{ 'is-active': activeTab === tab.key }"
      :aria-current="activeTab === tab.key ? 'page' : undefined"
    >
      <span class="mobile-tabbar-icon">
        <el-icon :size="22"><component :is="tab.icon" /></el-icon>
        <span
          v-if="tab.key === 'messages' && summary.chat_unread_total"
          class="mobile-tabbar-badge"
        >
          {{ badgeText(summary.chat_unread_total) }}
        </span>
        <span
          v-if="tab.key === 'orders' && summary.order_unread_total"
          class="mobile-tabbar-badge"
        >
          {{ badgeText(summary.order_unread_total) }}
        </span>
      </span>
      <span>{{ tab.label }}</span>
    </RouterLink>
  </nav>
</template>
