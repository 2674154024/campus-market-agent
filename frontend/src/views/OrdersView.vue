<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { listMyOrders } from '@/api/orders'
import { useAuthStore } from '@/stores/auth'
import { mediaUrl } from '@/config/appRuntime'
import {
  ORDER_ROLE_OPTIONS,
  ORDER_STATUS_OPTIONS,
  formatDateTime,
  formatPrice,
  orderStatusMeta,
} from '@/utils/format'

const router = useRouter()
const auth = useAuthStore()

const orders = ref([])
const loading = ref(true)
const filters = reactive({ role: '', status: '' })
const pagination = reactive({
  page: 1,
  page_size: 8,
  total: 0,
  total_pages: 0,
})

const hasOrders = computed(() => orders.value.length > 0)

async function load() {
  loading.value = true
  try {
    const params = {
      page: pagination.page,
      page_size: pagination.page_size,
    }
    if (filters.role) {
      params.role = filters.role
    }
    if (filters.status) {
      params.status = filters.status
    }
    const data = await listMyOrders(params)
    orders.value = data.items || []
    Object.assign(pagination, data.pagination)

    if (pagination.total_pages >= 1 && pagination.page > pagination.total_pages) {
      pagination.page = pagination.total_pages
      await load()
    }
  } catch {
    orders.value = []
  } finally {
    loading.value = false
  }
}

function applyFilters() {
  pagination.page = 1
  load()
}

function resetFilters() {
  filters.role = ''
  filters.status = ''
  pagination.page = 1
  load()
}

function isBuyer(order) {
  return Boolean(auth.user && order.buyer?.id === auth.user.id)
}

function roleLabel(order) {
  if (isBuyer(order)) {
    return '我买到的'
  }
  if (auth.user && order.seller?.id === auth.user.id) {
    return '我卖出的'
  }
  return '订单'
}

function counterpart(order) {
  const user = isBuyer(order) ? order.seller : order.buyer
  return user?.nickname || user?.username || '同学'
}

function itemRoute(order) {
  return { name: 'item-detail', params: { id: order.item?.id } }
}

function orderRoute(order) {
  return { name: 'order-detail', params: { id: order.id } }
}

function coverImage(order) {
  return mediaUrl(order.item?.image_urls?.[0] || '')
}

onMounted(load)
</script>

<template>
  <section class="page-shell orders-page">
    <div class="page-heading with-action">
      <div>
        <span class="eyebrow">MY ORDERS</span>
        <h1>我的订单</h1>
        <p>跟踪我买到和卖出的交易，确认交易节点，并在交易完成后互评。</p>
      </div>
      <div class="orders-heading-actions">
        <el-button plain round @click="router.push({ name: 'credit' })">
          <el-icon><Medal /></el-icon>
          我的信用
        </el-button>
        <el-button type="primary" round @click="router.push({ name: 'home' })">
          <el-icon><Goods /></el-icon>
          去逛商品
        </el-button>
      </div>
    </div>

    <section class="panel orders-toolbar">
      <div class="list-toolbar orders-toolbar-row">
        <div class="toolbar-copy">
          <strong>订单角色</strong>
          <span>共 {{ pagination.total }} 笔订单</span>
        </div>
        <el-radio-group
          v-model="filters.role"
          class="status-tabs"
          @change="applyFilters"
        >
          <el-radio-button
            v-for="option in ORDER_ROLE_OPTIONS"
            :key="option.value"
            :value="option.value"
          >
            {{ option.label }}
          </el-radio-button>
        </el-radio-group>
      </div>

      <div class="orders-filter-row">
        <el-select
          v-model="filters.status"
          clearable
          placeholder="全部状态"
          class="select-input"
          @change="applyFilters"
        >
          <el-option
            v-for="option in ORDER_STATUS_OPTIONS"
            :key="option.value"
            :label="option.label"
            :value="option.value"
          />
        </el-select>
        <el-button @click="resetFilters">重置筛选</el-button>
      </div>
    </section>

    <div v-loading="loading" class="orders-list">
      <el-empty
        v-if="!loading && !hasOrders"
        description="还没有符合条件的订单"
        class="list-empty"
      >
        <el-button type="primary" @click="resetFilters">查看全部订单</el-button>
        <el-button @click="router.push({ name: 'home' })">去逛商品</el-button>
      </el-empty>

      <article v-for="order in orders" :key="order.id" class="order-card panel">
        <div class="order-item-cover">
          <img v-if="coverImage(order)" :src="coverImage(order)" :alt="order.item?.title" />
          <div v-else class="cover-placeholder">
            <el-icon><Picture /></el-icon>
          </div>
        </div>

        <div class="order-card-body">
          <div class="order-card-head">
            <div class="order-no">
              <span>订单号 {{ order.order_no }}</span>
              <el-tag
                :type="orderStatusMeta(order.status).type"
                effect="light"
                size="small"
              >
                {{ orderStatusMeta(order.status).label }}
              </el-tag>
              <el-tag type="info" effect="plain" size="small">
                {{ roleLabel(order) }}
              </el-tag>
            </div>
            <span class="order-created">{{ formatDateTime(order.created_at) }}</span>
          </div>

          <RouterLink :to="itemRoute(order)" class="order-item-title">
            {{ order.item?.title || '商品信息已不可用' }}
          </RouterLink>

          <div class="order-card-meta">
            <span>数量 {{ order.quantity }} 件</span>
            <span>单价 ¥{{ formatPrice(order.unit_price) }}</span>
            <span>合计 <b>¥{{ formatPrice(order.total_amount) }}</b></span>
            <span>{{ isBuyer(order) ? '卖家' : '买家' }}：{{ counterpart(order) }}</span>
          </div>

          <div class="order-card-foot">
            <span>
              <el-icon><Location /></el-icon>
              {{ order.trade_location || '交易地点待协商' }}
            </span>
            <el-button type="primary" plain round @click="router.push(orderRoute(order))">
              查看订单
              <el-icon><ArrowRight /></el-icon>
            </el-button>
          </div>
        </div>
      </article>
    </div>

    <div v-if="pagination.total > pagination.page_size" class="pagination-wrap">
      <el-pagination
        v-model:current-page="pagination.page"
        :page-size="pagination.page_size"
        :total="pagination.total"
        background
        layout="prev, pager, next, total"
        @current-change="load"
      />
    </div>
  </section>
</template>
