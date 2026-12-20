<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  getOrder,
  markOrderMessagesRead,
  performOrderAction,
  sendOrderMessage,
} from '@/api/orders'
import { createReview } from '@/api/reviews'
import { useAuthStore } from '@/stores/auth'
import { mediaUrl } from '@/config/appRuntime'
import {
  ORDER_ACTION_LABELS,
  conditionLabel,
  formatDateTime,
  formatPrice,
  orderStatusMeta,
} from '@/utils/format'
import UserReputationDialog from '@/components/UserReputationDialog.vue'
import ChatComposer from '@/components/chat/ChatComposer.vue'
import MessageBubble from '@/components/chat/MessageBubble.vue'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()

const order = ref(null)
const loading = ref(true)
const busyAction = ref('')
const sendingMessage = ref(false)
const reviewRating = ref(5)
const reviewContent = ref('')
const submittingReview = ref(false)
const messagesRef = ref(null)
const composerRef = ref(null)
const reputationVisible = ref(false)
const reputationTarget = ref(null)
const lastMarkedMessageId = ref(0)
let refreshingOrder = false
let pollTimer = null

const buyerName = computed(
  () => order.value?.buyer?.nickname || order.value?.buyer?.username || '同学',
)
const sellerName = computed(
  () => order.value?.seller?.nickname || order.value?.seller?.username || '同学',
)
const isBuyer = computed(
  () => Boolean(auth.user && order.value?.buyer?.id === auth.user.id),
)
const isSeller = computed(
  () => Boolean(auth.user && order.value?.seller?.id === auth.user.id),
)
const isParticipant = computed(() => isBuyer.value || isSeller.value)
const allowedActions = computed(() => order.value?.allowed_actions || [])
const canReview = computed(
  () =>
    Boolean(order.value)
    && order.value.status === 'completed'
    && isParticipant.value
    && !order.value.reviewed_by_me,
)
const roleLabel = computed(() => {
  if (isBuyer.value) {
    return '我买到的'
  }
  if (isSeller.value) {
    return '我卖出的'
  }
  return '管理员查看'
})

async function load() {
  loading.value = true
  lastMarkedMessageId.value = 0
  try {
    order.value = await getOrder(route.params.id)
    reviewRating.value = 5
    reviewContent.value = ''
  } catch {
    order.value = null
  } finally {
    loading.value = false
  }
  await nextTick()
  scrollMessages()
  markConversationRead()
}

function scrollMessages() {
  if (messagesRef.value) {
    messagesRef.value.scrollTop = messagesRef.value.scrollHeight
  }
}

function isMessagesNearBottom() {
  const element = messagesRef.value
  if (!element) {
    return true
  }
  return element.scrollHeight - element.scrollTop - element.clientHeight < 80
}

function latestMessageId() {
  const messages = order.value?.messages || []
  return messages.reduce((latest, message) => Math.max(latest, message.id), 0)
}

async function markConversationRead() {
  const latestId = latestMessageId()
  if (!latestId) {
    lastMarkedMessageId.value = 0
    return
  }
  if (!isParticipant.value) {
    lastMarkedMessageId.value = latestId
    return
  }
  if (document.hidden) {
    return
  }
  lastMarkedMessageId.value = latestId
  try {
    await markOrderMessagesRead(order.value.id, { silent: true })
  } catch {
    // 已读回执失败不影响订单操作
  }
}

async function refreshOrder() {
  if (
    !order.value
    || loading.value
    || refreshingOrder
    || busyAction.value
    || sendingMessage.value
    || submittingReview.value
    || !isParticipant.value
  ) {
    return
  }
  refreshingOrder = true
  try {
    const nearBottom = isMessagesNearBottom()
    const data = await getOrder(order.value.id)
    order.value = data
    await nextTick()
    if (nearBottom) {
      scrollMessages()
    }
    if (latestMessageId() > lastMarkedMessageId.value) {
      markConversationRead()
    }
  } catch {
    // 轮询失败时保留当前内容，不打断用户
  } finally {
    refreshingOrder = false
  }
}

function actionButtonType(action) {
  if (action === 'accept' || action === 'complete') {
    return 'primary'
  }
  if (action === 'reject' || action === 'cancel') {
    return 'danger'
  }
  return 'info'
}

function actionConfirmText(action) {
  if (action === 'accept') {
    return '接受订单后会扣减商品库存并开启订单会话；如库存不足，其他待确认订单会被自动取消。确定接受该订单吗？'
  }
  if (action === 'complete') {
    return '确认双方已经完成交易？确认后订单将完成，双方信用分各 +2，并可互相评价。'
  }
  if (action === 'reject') {
    return '拒绝后该订单将关闭，买家可以重新下单。'
  }
  return '取消后订单将关闭；如卖家已接受订单，库存会返还。'
}

async function handleAction(action) {
  if (!order.value || busyAction.value) {
    return
  }

  let reason = ''
  if (action === 'reject' || action === 'cancel') {
    try {
      const result = await ElMessageBox.prompt(
        action === 'reject'
          ? '可填写拒绝原因，买家会看到这段说明。'
          : '可填写取消原因，对方会看到这段说明。',
        ORDER_ACTION_LABELS[action],
        {
          confirmButtonText: '确认',
          cancelButtonText: '返回',
          inputType: 'textarea',
          inputPlaceholder: '可选，最多 200 字',
          inputValidator: (value) => !value || value.length <= 200 || '原因不能超过 200 字',
        },
      )
      reason = (result.value || '').trim()
    } catch {
      return
    }
  } else {
    try {
      await ElMessageBox.confirm(actionConfirmText(action), ORDER_ACTION_LABELS[action], {
        type: 'warning',
        confirmButtonText: '确认',
        cancelButtonText: '取消',
      })
    } catch {
      return
    }
  }

  busyAction.value = action
  try {
    order.value = await performOrderAction(order.value.id, action, reason)
    ElMessage.success(`订单已${ORDER_ACTION_LABELS[action]}`)
    await markConversationRead()
  } catch {
    // 错误提示由 axios 拦截器统一处理
  } finally {
    busyAction.value = ''
  }
}

async function sendMessage(payload) {
  if (!payload || sendingMessage.value || !order.value) {
    return
  }

  sendingMessage.value = true
  try {
    const message = await sendOrderMessage(order.value.id, payload)
    if (!order.value.messages) {
      order.value.messages = []
    }
    order.value.messages.push(message)
    lastMarkedMessageId.value = message.id
    composerRef.value?.clear()
    await nextTick()
    scrollMessages()
  } catch {
    // 错误提示由 axios 拦截器统一处理
  } finally {
    sendingMessage.value = false
  }
}

async function submitReview() {
  if (!order.value || submittingReview.value) {
    return
  }
  if (!reviewRating.value) {
    ElMessage.warning('请先选择评分')
    return
  }
  submittingReview.value = true
  try {
    await createReview(order.value.id, {
      rating: reviewRating.value,
      content: reviewContent.value.trim() || null,
    })
    ElMessage.success('评价已提交')
    reviewContent.value = ''
    order.value = await getOrder(order.value.id)
    await markConversationRead()
  } catch {
    // 错误提示由 axios 拦截器统一处理
  } finally {
    submittingReview.value = false
  }
}

function openReputation(user) {
  if (!user?.id) {
    return
  }
  reputationTarget.value = user
  reputationVisible.value = true
}

watch(
  () => route.params.id,
  () => {
    load()
  },
  { immediate: true },
)

onMounted(() => {
  pollTimer = window.setInterval(refreshOrder, 5000)
})

onBeforeUnmount(() => {
  window.clearInterval(pollTimer)
})
</script>

<template>
  <section class="detail-page order-detail-page">
    <div class="detail-topbar">
      <el-button text @click="router.back()">
        <el-icon><ArrowLeft /></el-icon>
        返回
      </el-button>
      <span class="detail-crumb">订单详情</span>
    </div>

    <div v-loading="loading" class="order-detail-wrap">
      <template v-if="order">
        <section class="panel order-head-panel">
          <div>
            <span class="eyebrow">ORDER {{ order.order_no }}</span>
            <h1>{{ order.item?.title || '订单商品' }}</h1>
            <p>
              {{ roleLabel }} · 下单时间 {{ formatDateTime(order.created_at) }}
              <template v-if="order.demand">
                · 关联需求
                <RouterLink
                  :to="{ name: 'demand-detail', params: { id: order.demand.id } }"
                  class="order-inline-link"
                >
                  {{ order.demand.title }}
                </RouterLink>
              </template>
            </p>
          </div>
          <div class="order-head-status">
            <el-tag
              :type="orderStatusMeta(order.status).type"
              size="large"
              effect="dark"
            >
              {{ orderStatusMeta(order.status).label }}
            </el-tag>
            <strong>¥{{ formatPrice(order.total_amount) }}</strong>
            <span>{{ order.quantity }} 件 · 单价 ¥{{ formatPrice(order.unit_price) }}</span>
          </div>
        </section>

        <div class="order-detail-grid">
          <div class="order-main">
            <section class="panel order-info-panel">
              <div class="order-item-row">
                <div class="order-item-cover">
                  <img
                    v-if="order.item?.image_urls?.length"
                    :src="mediaUrl(order.item.image_urls[0])"
                    :alt="order.item.title"
                  />
                  <div v-else class="cover-placeholder">
                    <el-icon><Picture /></el-icon>
                  </div>
                </div>
                <div class="order-item-copy">
                  <RouterLink
                    :to="{ name: 'item-detail', params: { id: order.item.id } }"
                    class="order-item-title"
                  >
                    {{ order.item.title }}
                  </RouterLink>
                  <div class="order-item-tags">
                    <el-tag v-if="order.item.condition" type="warning" effect="light" size="small">
                      {{ conditionLabel(order.item.condition) }}
                    </el-tag>
                    <el-tag
                      :type="order.item.status === 'active' ? 'success' : 'info'"
                      effect="plain"
                      size="small"
                    >
                      {{ order.item.status === 'active' ? '在售' : '已下架' }}
                    </el-tag>
                  </div>
                  <span class="order-item-price">¥{{ formatPrice(order.unit_price) }}</span>
                </div>
              </div>

              <div class="order-spec-grid">
                <div>
                  <span>订单号</span>
                  <strong>{{ order.order_no }}</strong>
                </div>
                <div>
                  <span>交易地点</span>
                  <strong>{{ order.trade_location || '待协商' }}</strong>
                </div>
                <div>
                  <span>接受时间</span>
                  <strong>{{ formatDateTime(order.accepted_at) }}</strong>
                </div>
                <div>
                  <span>完成时间</span>
                  <strong>{{ formatDateTime(order.completed_at) }}</strong>
                </div>
                <div v-if="order.cancel_reason" class="order-spec-wide">
                  <span>取消 / 拒绝原因</span>
                  <strong>{{ order.cancel_reason }}</strong>
                </div>
                <div v-if="order.remark" class="order-spec-wide">
                  <span>买家备注</span>
                  <strong>{{ order.remark }}</strong>
                </div>
              </div>

              <div class="order-parties">
                <button type="button" class="party-card" @click="openReputation(order.buyer)">
                  <el-avatar :size="42" :src="mediaUrl(order.buyer?.avatar_url) || undefined">
                    {{ buyerName.slice(0, 1) }}
                  </el-avatar>
                  <span class="party-copy">
                    <strong>{{ buyerName }}</strong>
                    <small>买家 · 查看信用与评价</small>
                  </span>
                  <el-icon><ArrowRight /></el-icon>
                </button>
                <button type="button" class="party-card" @click="openReputation(order.seller)">
                  <el-avatar :size="42" :src="mediaUrl(order.seller?.avatar_url) || undefined">
                    {{ sellerName.slice(0, 1) }}
                  </el-avatar>
                  <span class="party-copy">
                    <strong>{{ sellerName }}</strong>
                    <small>卖家 · 查看信用与评价</small>
                  </span>
                  <el-icon><ArrowRight /></el-icon>
                </button>
              </div>

              <div v-if="allowedActions.length" class="order-actions">
                <el-button
                  v-for="action in allowedActions"
                  :key="action"
                  :type="actionButtonType(action)"
                  :plain="action === 'reject' || action === 'cancel'"
                  :loading="busyAction === action"
                  :disabled="Boolean(busyAction) && busyAction !== action"
                  @click="handleAction(action)"
                >
                  {{ ORDER_ACTION_LABELS[action] || action }}
                </el-button>
              </div>

              <p class="detail-note">
                <el-icon><InfoFilled /></el-icon>
                请优先在校内公共场所面交，验货后再确认完成；不要提前转账、缴纳押金或脱离平台交易。
              </p>
            </section>

            <section class="panel order-review-panel">
              <div class="section-heading-row">
                <div>
                  <span class="section-kicker">REVIEWS</span>
                  <h2>交易评价</h2>
                </div>
                <span class="table-count">完成订单后，买卖双方可各评价一次</span>
              </div>

              <div v-if="order.reviews?.length" class="order-review-list">
                <article v-for="review in order.reviews" :key="review.id" class="order-review-item">
                  <button
                    type="button"
                    class="review-avatar-button"
                    :aria-label="`查看 ${review.reviewer?.nickname || review.reviewer?.username || '评价人'} 的资料`"
                    title="查看评价人资料"
                    @click="openReputation(review.reviewer)"
                  >
                    <el-avatar :size="36" :src="mediaUrl(review.reviewer?.avatar_url) || undefined">
                      {{ (review.reviewer?.nickname || review.reviewer?.username || '评').slice(0, 1) }}
                    </el-avatar>
                  </button>
                  <div class="order-review-copy">
                    <div class="order-review-head">
                      <strong>{{ review.reviewer?.nickname || review.reviewer?.username }}</strong>
                      <el-rate
                        :model-value="review.rating"
                        disabled
                        size="small"
                      />
                      <span>{{ formatDateTime(review.created_at) }}</span>
                    </div>
                    <p>{{ review.content || '对方没有填写文字评价。' }}</p>
                  </div>
                </article>
              </div>

              <div v-if="canReview" class="order-review-form">
                <h3>评价本次交易</h3>
                <el-form label-position="top" @submit.prevent>
                  <el-form-item label="评分" required>
                    <el-rate v-model="reviewRating" show-score />
                  </el-form-item>
                  <el-form-item label="评价内容（可选）">
                    <el-input
                      v-model="reviewContent"
                      type="textarea"
                      :rows="3"
                      maxlength="500"
                      show-word-limit
                      placeholder="分享商品描述、沟通体验或交易过程"
                    />
                  </el-form-item>
                  <el-button type="primary" :loading="submittingReview" @click="submitReview">
                    提交评价
                  </el-button>
                </el-form>
              </div>

              <p v-else-if="order.status !== 'completed'" class="order-muted-note">
                订单完成后，交易双方可以互相评价。
              </p>
              <p v-else-if="!isParticipant" class="order-muted-note">
                仅订单买卖双方可以提交评价。
              </p>
              <p v-else class="order-muted-note">你已经完成本次评价。</p>
            </section>
          </div>

          <aside class="order-side">
            <section class="panel order-message-panel">
              <div class="section-heading-row">
                <div>
                  <span class="section-kicker">CONVERSATION</span>
                  <h2>订单会话</h2>
                </div>
                <span class="table-count">{{ order.messages?.length || 0 }} 条消息</span>
              </div>

              <div ref="messagesRef" class="order-message-list">
                <div v-if="!order.messages?.length" class="order-message-empty">
                  <el-icon><ChatDotRound /></el-icon>
                  <span>还没有消息，发一条消息确认交付细节吧。</span>
                </div>
                <MessageBubble
                  v-for="message in order.messages"
                  :key="message.id"
                  :message="message"
                  :own="message.sender?.id === auth.user?.id"
                  @view-user="openReputation"
                />
              </div>

              <ChatComposer
                v-if="isParticipant"
                ref="composerRef"
                :sending="sendingMessage"
                placeholder="输入消息，确认交付细节……"
                hint="Enter 发送，Shift + Enter 换行"
                @send="sendMessage"
              />
              <p v-else class="order-muted-note">仅订单买卖双方可以发送消息。</p>
            </section>
          </aside>
        </div>
      </template>

      <el-empty
        v-else-if="!loading"
        description="订单不存在或你无权查看"
        class="detail-empty"
      >
        <el-button type="primary" @click="router.push({ name: 'orders' })">
          返回我的订单
        </el-button>
      </el-empty>
    </div>

    <UserReputationDialog
      v-model="reputationVisible"
      :user-id="reputationTarget?.id || 0"
      :user-name="reputationTarget?.nickname || reputationTarget?.username || ''"
      :user="reputationTarget"
    />
  </section>
</template>
