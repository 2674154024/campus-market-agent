<script setup>
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { getItem, updateItem } from '@/api/items'
import { startChat } from '@/api/chats'
import { useAuthStore } from '@/stores/auth'
import { mediaUrl } from '@/config/appRuntime'
import { conditionLabel, formatDate, formatPrice } from '@/utils/format'
import PurchaseDialog from '@/components/PurchaseDialog.vue'
import ReportDialog from '@/components/ReportDialog.vue'
import UserReputationDialog from '@/components/UserReputationDialog.vue'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()

const item = ref(null)
const activeImage = ref('')
const loading = ref(true)
const purchaseVisible = ref(false)
const reportVisible = ref(false)
const reputationVisible = ref(false)
const startingChat = ref(false)

const images = computed(() => (item.value?.image_urls || []).map(mediaUrl))
const canManage = computed(() => {
  if (!auth.user || !item.value) {
    return false
  }
  return auth.isAdmin || auth.user.id === item.value.seller?.id
})
const isOwner = computed(
  () => Boolean(auth.user && item.value && auth.user.id === item.value.seller?.id),
)
const canPurchase = computed(
  () =>
    Boolean(item.value)
    && item.value.status === 'active'
    && item.value.quantity > 0
    && !isOwner.value,
)
const canReport = computed(
  () => Boolean(auth.isAuthenticated && item.value && !isOwner.value),
)
const sellerName = computed(
  () => item.value?.seller?.nickname || item.value?.seller?.username || '同学',
)

async function load() {
  loading.value = true
  try {
    item.value = await getItem(route.params.id)
    activeImage.value = images.value[0] || ''
  } catch {
    item.value = null
    activeImage.value = ''
  } finally {
    loading.value = false
  }
}

function openPurchase() {
  if (!auth.isAuthenticated) {
    ElMessage.warning('请先登录后再下单')
    router.push({ name: 'login', query: { redirect: route.fullPath } })
    return
  }
  purchaseVisible.value = true
}

async function openChat() {
  if (!auth.isAuthenticated) {
    ElMessage.warning('请先登录后再联系卖家')
    router.push({ name: 'login', query: { redirect: route.fullPath } })
    return
  }
  if (!item.value || startingChat.value) {
    return
  }
  startingChat.value = true
  try {
    const thread = await startChat(item.value.id)
    router.push({ name: 'chat-detail', params: { id: thread.id } })
  } catch {
    // 接口错误由请求拦截器统一提示，避免重复弹出原始报错
  } finally {
    startingChat.value = false
  }
}

function openReport() {
  if (!auth.isAuthenticated) {
    ElMessage.warning('请先登录后再举报')
    router.push({ name: 'login', query: { redirect: route.fullPath } })
    return
  }
  reportVisible.value = true
}

function handleOrderCreated(order) {
  if (order?.id) {
    router.push({ name: 'order-detail', params: { id: order.id } })
  }
}

async function toggleStatus() {
  if (!item.value) {
    return
  }
  const nextStatus = item.value.status === 'active' ? 'offline' : 'active'
  const actionText = nextStatus === 'offline' ? '下架' : '重新上架'
  try {
    await ElMessageBox.confirm(
      nextStatus === 'offline'
        ? '下架后商品将从商品大厅隐藏，你仍然可以在“我的商品”中查看和重新上架。'
        : '重新上架后，商品将重新展示在商品大厅。',
      '商品状态',
      {
        type: 'warning',
        confirmButtonText: actionText,
        cancelButtonText: '取消',
      },
    )
  } catch {
    return
  }

  try {
    item.value = await updateItem(item.value.id, { status: nextStatus })
    ElMessage.success(`商品已${actionText}`)
  } catch {
    // 错误提示由 axios 拦截器统一处理
  }
}

watch(
  () => route.params.id,
  () => {
    load()
  },
  { immediate: true },
)
</script>

<template>
  <section class="detail-page">
    <div class="detail-topbar">
      <el-button text @click="router.back()">
        <el-icon><ArrowLeft /></el-icon>
        返回
      </el-button>
      <span class="detail-crumb">商品详情</span>
    </div>

    <div v-loading="loading" class="detail-layout">
      <template v-if="item">
        <div class="detail-gallery panel">
          <div class="main-image">
            <img v-if="activeImage" :src="activeImage" :alt="item.title" />
            <div v-else class="cover-placeholder large">
              <el-icon><Picture /></el-icon>
              <span>{{ item.category?.name || '暂无图片' }}</span>
            </div>
          </div>

          <div v-if="images.length > 1" class="thumb-row">
            <button
              v-for="(image, index) in images"
              :key="image"
              type="button"
              class="thumb-button"
              :class="{ active: activeImage === image }"
              :aria-label="`查看第 ${index + 1} 张图片`"
              @click="activeImage = image"
            >
              <img :src="image" :alt="`${item.title} 图片 ${index + 1}`" />
            </button>
          </div>
        </div>

        <div class="detail-info">
          <div class="detail-tags">
            <el-tag effect="plain">{{ item.category?.name }}</el-tag>
            <el-tag type="warning" effect="light">{{ conditionLabel(item.condition) }}</el-tag>
            <el-tag v-if="item.status === 'offline'" type="info">已下架</el-tag>
          </div>

          <h1>{{ item.title }}</h1>

          <div class="price-line detail-price-line">
            <span class="price large">¥{{ formatPrice(item.price) }}</span>
            <span v-if="item.original_price" class="original-price">
              原价 ¥{{ formatPrice(item.original_price) }}
            </span>
          </div>

          <p class="item-description">{{ item.description }}</p>

          <div class="spec-grid">
            <div class="spec-item">
              <span>品牌</span>
              <strong>{{ item.brand || '未填写' }}</strong>
            </div>
            <div class="spec-item">
              <span>规格型号</span>
              <strong>{{ item.specification || '未填写' }}</strong>
            </div>
            <div class="spec-item">
              <span>数量</span>
              <strong>{{ item.quantity }} 件</strong>
            </div>
            <div class="spec-item">
              <span>交易地点</span>
              <strong>{{ item.location || '校内面交' }}</strong>
            </div>
            <div class="spec-item">
              <span>可交易时间</span>
              <strong>{{ item.available_time || '协商' }}</strong>
            </div>
            <div class="spec-item">
              <span>发布时间</span>
              <strong>{{ formatDate(item.created_at) }}</strong>
            </div>
          </div>

          <div v-if="item.tags?.length" class="detail-tag-list">
            <span v-for="tag in item.tags" :key="tag">#{{ tag }}</span>
          </div>

          <div class="seller-card">
            <button
              type="button"
              class="seller-profile-trigger"
              aria-label="查看卖家资料"
              title="查看卖家资料"
              @click="reputationVisible = true"
            >
              <el-avatar :size="48" :src="mediaUrl(item.seller?.avatar_url) || undefined">
                {{ sellerName.slice(0, 1) }}
              </el-avatar>
              <span class="seller-copy">
                <strong>{{ sellerName }}</strong>
                <span>@{{ item.seller?.username }} · {{ item.seller?.campus || '校内同学' }}</span>
              </span>
            </button>
            <span class="seller-badge">卖家</span>
            <el-button
              v-if="auth.isAuthenticated"
              text
              size="small"
              class="seller-reputation-link"
              @click="reputationVisible = true"
            >
              信用与评价
            </el-button>
          </div>

          <div v-if="canManage" class="detail-actions">
            <el-button
              plain
              @click="router.push({
                name: 'assistant',
                query: { item: item.id },
              })"
            >
              <el-icon><ChatDotRound /></el-icon>
              交易助手
            </el-button>
            <el-button
              type="primary"
              plain
              @click="router.push({
                name: 'match-center',
                query: { item: item.id },
              })"
            >
              <el-icon><MagicStick /></el-icon>
              智能匹配需求
            </el-button>
            <el-button
              type="primary"
              @click="router.push({ name: 'item-edit', params: { id: item.id } })"
            >
              编辑商品
            </el-button>
            <el-button
              :type="item.status === 'active' ? 'danger' : 'success'"
              plain
              @click="toggleStatus"
            >
              {{ item.status === 'active' ? '下架商品' : '重新上架' }}
            </el-button>
          </div>

          <div v-if="!isOwner" class="detail-actions">
            <el-button
              v-if="canPurchase"
              type="primary"
              size="large"
              @click="openPurchase"
            >
              <el-icon><ShoppingCart /></el-icon>
              立即购买
            </el-button>
            <el-button
              :loading="startingChat"
              plain
              size="large"
              @click="openChat"
            >
              <el-icon><ChatDotRound /></el-icon>
              联系卖家
            </el-button>
            <el-button
              v-if="canReport && !auth.isAdmin"
              plain
              type="danger"
              @click="openReport"
            >
              <el-icon><Warning /></el-icon>
              举报商品
            </el-button>
          </div>

          <p class="detail-note">
            请优先选择校内公共场所面交，仔细验货后再完成交易；涉及转账、押金或站外链接时请提高警惕。
          </p>
        </div>
      </template>

      <el-empty v-else-if="!loading" class="detail-empty" description="商品不存在或已下架">
        <el-button type="primary" @click="router.push({ name: 'home' })">回到商品大厅</el-button>
      </el-empty>
    </div>

    <PurchaseDialog
      v-model="purchaseVisible"
      :item="item"
      @created="handleOrderCreated"
    />
    <ReportDialog
      v-model="reportVisible"
      target-type="item"
      :target-id="item?.id || 0"
      :target-title="item?.title || ''"
    />
    <UserReputationDialog
      v-model="reputationVisible"
      :user-id="item?.seller?.id || 0"
      :user-name="sellerName"
      :user="item?.seller"
    />
  </section>
</template>
