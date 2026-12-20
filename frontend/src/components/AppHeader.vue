<script setup>
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElNotification } from 'element-plus'
import { useAuthStore } from '@/stores/auth'
import { mediaUrl } from '@/config/appRuntime'
import { getNotificationSummary } from '@/api/notifications'

const PAGE_TITLE = '校园集市 · 校园二手交易'
const router = useRouter()
const auth = useAuthStore()

const avatarText = computed(() => auth.displayName.slice(0, 1))
const summary = ref({
  chat_unread_total: 0,
  order_unread_total: 0,
  chat_threads: [],
  order_conversations: [],
})
let pollTimer = null
let polling = false
let baselineReady = false
let previousChatTotal = 0
let previousOrderTotal = 0

function emptySummary() {
  return {
    chat_unread_total: 0,
    order_unread_total: 0,
    chat_threads: [],
    order_conversations: [],
  }
}

function formatUnread(total) {
  return total > 99 ? '99+' : String(total)
}

function applySummary(data, notify) {
  const chatTotal = data.chat_unread_total || 0
  const orderTotal = data.order_unread_total || 0
  summary.value = {
    chat_unread_total: chatTotal,
    order_unread_total: orderTotal,
    chat_threads: data.chat_threads || [],
    order_conversations: data.order_conversations || [],
  }

  if (!baselineReady) {
    baselineReady = true
    previousChatTotal = chatTotal
    previousOrderTotal = orderTotal
    return
  }

  if (notify) {
    if (chatTotal > previousChatTotal) {
      notifyChat()
    }
    if (orderTotal > previousOrderTotal) {
      notifyOrder()
    }
  }
  previousChatTotal = chatTotal
  previousOrderTotal = orderTotal
}

function notifyChat() {
  const thread = summary.value.chat_threads[0]
  if (!thread) {
    return
  }
  const count = summary.value.chat_unread_total
  ElNotification({
    title: `新消息 · ${thread.item_title}`,
    message: `${thread.counterpart_name}：${thread.last_content}${count > 1 ? `（共 ${count} 条未读）` : ''}`,
    type: 'info',
    position: 'top-right',
    duration: 6000,
    onClick: () => {
      router.push({ name: 'chat-detail', params: { id: thread.thread_id } })
    },
  })
}

function notifyOrder() {
  const conversation = summary.value.order_conversations[0]
  if (!conversation) {
    return
  }
  const count = summary.value.order_unread_total
  ElNotification({
    title: `订单消息 · ${conversation.item_title}`,
    message: `${conversation.counterpart_name}：${conversation.last_content}${count > 1 ? `（共 ${count} 条未读）` : ''}`,
    type: 'info',
    position: 'top-right',
    duration: 6000,
    onClick: () => {
      router.push({ name: 'order-detail', params: { id: conversation.order_id } })
    },
  })
}

async function refreshSummary({ notify = true } = {}) {
  if (polling || !auth.isAuthenticated) {
    return
  }
  polling = true
  try {
    const data = await getNotificationSummary({ silent: true })
    applySummary(data || emptySummary(), notify)
  } catch {
    // 轮询失败时保持当前角标，不打扰用户
  } finally {
    polling = false
  }
}

function startPolling() {
  stopPolling()
  summary.value = emptySummary()
  baselineReady = false
  previousChatTotal = 0
  previousOrderTotal = 0
  refreshSummary({ notify: false })
  pollTimer = window.setInterval(() => refreshSummary(), 5000)
}

function stopPolling() {
  if (pollTimer) {
    window.clearInterval(pollTimer)
    pollTimer = null
  }
  baselineReady = false
  summary.value = emptySummary()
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

watch(
  () => summary.value.chat_unread_total + summary.value.order_unread_total,
  (total) => {
    document.title = total
      ? `(${formatUnread(total)}) ${PAGE_TITLE}`
      : PAGE_TITLE
  },
  { immediate: true },
)

onBeforeUnmount(() => {
  stopPolling()
  document.title = PAGE_TITLE
})

function goCreate() {
  router.push({ name: 'item-create' })
}

function goDemandCreate() {
  router.push({ name: 'demand-create' })
}

function handleCommand(command) {
  if (command === 'profile') {
    router.push({ name: 'profile' })
  } else if (command === 'items') {
    router.push({ name: 'my-items' })
  } else if (command === 'demands') {
    router.push({ name: 'my-demands' })
  } else if (command === 'match') {
    router.push({ name: 'match-center' })
  } else if (command === 'assistant') {
    router.push({ name: 'assistant' })
  } else if (command === 'messages') {
    router.push({ name: 'messages' })
  } else if (command === 'orders') {
    router.push({ name: 'orders' })
  } else if (command === 'credit') {
    router.push({ name: 'credit' })
  } else if (command === 'my-reports') {
    router.push({ name: 'my-reports' })
  } else if (command === 'admin-hub') {
    router.push({ name: 'admin-hub' })
  } else if (command === 'admin-content') {
    router.push({ name: 'admin-content' })
  } else if (command === 'admin-reports') {
    router.push({ name: 'admin-reports' })
  } else if (command === 'admin-knowledge') {
    router.push({ name: 'admin-knowledge' })
  } else if (command === 'admin-logs') {
    router.push({ name: 'admin-logs' })
  } else if (command === 'risk-reviews') {
    router.push({ name: 'admin-risk-reviews' })
  } else if (command === 'demand-create') {
    router.push({ name: 'demand-create' })
  } else if (command === 'admin') {
    router.push({ name: 'admin-users' })
  } else if (command === 'logout') {
    auth.logout()
    ElMessage.success('已退出登录')
    router.push({ name: 'home' })
  }
}
</script>

<template>
  <header class="site-header">
    <div class="header-inner">
      <RouterLink to="/" class="brand" aria-label="校园集市首页">
        <span class="brand-mark">
          <el-icon><Goods /></el-icon>
        </span>
        <span class="brand-copy">
          <strong>校园集市</strong>
          <small>CAMPUS MARKET</small>
        </span>
      </RouterLink>

      <nav class="nav-links" aria-label="主导航">
        <RouterLink to="/" class="nav-link" exact-active-class="is-active">商品大厅</RouterLink>
        <RouterLink to="/demands" class="nav-link" active-class="is-active">需求大厅</RouterLink>
        <RouterLink
          v-if="auth.isAuthenticated"
          to="/matches"
          class="nav-link"
          active-class="is-active"
        >
          智能匹配
        </RouterLink>
        <RouterLink
          v-if="auth.isAuthenticated"
          to="/assistant"
          class="nav-link"
          active-class="is-active"
        >
          交易助手
        </RouterLink>
        <RouterLink
          v-if="auth.isAuthenticated"
          to="/orders"
          class="nav-link nav-link-secondary"
          active-class="is-active"
        >
          我的订单
          <span v-if="summary.order_unread_total" class="nav-unread-badge">
            {{ formatUnread(summary.order_unread_total) }}
          </span>
        </RouterLink>
        <RouterLink
          v-if="auth.isAuthenticated"
          to="/messages"
          class="nav-link nav-link-secondary"
          active-class="is-active"
        >
          消息
          <span v-if="summary.chat_unread_total" class="nav-unread-badge">
            {{ formatUnread(summary.chat_unread_total) }}
          </span>
        </RouterLink>
        <RouterLink
          v-if="auth.isAuthenticated"
          to="/my/items"
          class="nav-link nav-link-secondary"
          active-class="is-active"
        >
          我的商品
        </RouterLink>
        <RouterLink
          v-if="auth.isAuthenticated"
          to="/my/demands"
          class="nav-link nav-link-secondary"
          active-class="is-active"
        >
          我的需求
        </RouterLink>
        <RouterLink
          v-if="auth.isAdmin"
          to="/admin"
          class="nav-link nav-link-admin"
          active-class="is-active"
        >
          管理后台
        </RouterLink>
      </nav>

      <div class="header-actions">
        <el-button
          v-if="auth.isAuthenticated"
          type="primary"
          round
          class="publish-button"
          @click="goCreate"
        >
          <el-icon><Plus /></el-icon>
          发布闲置
        </el-button>

        <el-dropdown v-if="auth.isAuthenticated" trigger="click" @command="handleCommand">
          <span class="user-trigger">
            <el-avatar :size="32" :src="mediaUrl(auth.user?.avatar_url) || undefined">
              {{ avatarText }}
            </el-avatar>
            <span class="user-name">{{ auth.displayName }}</span>
            <el-icon class="chevron"><ArrowDown /></el-icon>
          </span>
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item command="messages">
                我的消息
                <span v-if="summary.chat_unread_total" class="dropdown-unread-badge">
                  {{ formatUnread(summary.chat_unread_total) }}
                </span>
              </el-dropdown-item>
              <el-dropdown-item command="profile">个人中心</el-dropdown-item>
              <el-dropdown-item command="items">我的商品</el-dropdown-item>
              <el-dropdown-item command="demands">我的需求</el-dropdown-item>
              <el-dropdown-item command="orders">
                我的订单
                <span v-if="summary.order_unread_total" class="dropdown-unread-badge">
                  {{ formatUnread(summary.order_unread_total) }}
                </span>
              </el-dropdown-item>
              <el-dropdown-item command="credit">我的信用</el-dropdown-item>
              <el-dropdown-item command="my-reports">我的举报</el-dropdown-item>
              <el-dropdown-item command="match">智能匹配</el-dropdown-item>
              <el-dropdown-item command="assistant">交易助手</el-dropdown-item>
              <el-dropdown-item command="demand-create">发布求购</el-dropdown-item>
              <el-dropdown-item v-if="auth.isAdmin" divided command="admin-hub">
                管理后台
              </el-dropdown-item>
              <el-dropdown-item v-if="auth.isAdmin" command="admin">用户管理</el-dropdown-item>
              <el-dropdown-item v-if="auth.isAdmin" command="admin-content">内容管理</el-dropdown-item>
              <el-dropdown-item v-if="auth.isAdmin" command="admin-reports">举报审核</el-dropdown-item>
              <el-dropdown-item v-if="auth.isAdmin" command="admin-knowledge">知识文档</el-dropdown-item>
              <el-dropdown-item v-if="auth.isAdmin" command="admin-logs">操作日志</el-dropdown-item>
              <el-dropdown-item v-if="auth.isAdmin" command="risk-reviews">风险复核</el-dropdown-item>
              <el-dropdown-item divided command="logout">退出登录</el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>

        <template v-else>
          <el-button text class="login-button" @click="router.push({ name: 'login' })">
            登录
          </el-button>
          <el-button plain round @click="router.push({ name: 'register' })">注册</el-button>
        </template>
      </div>
    </div>
  </header>
</template>
