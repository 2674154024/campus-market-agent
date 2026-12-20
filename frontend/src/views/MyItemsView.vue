<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { listMyItems, updateItem } from '@/api/items'
import { mediaUrl } from '@/config/appRuntime'
import { conditionLabel, formatDate, formatPrice } from '@/utils/format'

const router = useRouter()

const items = ref([])
const loading = ref(true)
const busyId = ref(null)
const filters = reactive({ status: '' })
const pagination = reactive({
  page: 1,
  page_size: 8,
  total: 0,
  total_pages: 0,
})

const hasItems = computed(() => items.value.length > 0)

async function load() {
  loading.value = true
  try {
    const params = {
      page: pagination.page,
      page_size: pagination.page_size,
    }
    if (filters.status) {
      params.status = filters.status
    }

    const data = await listMyItems(params)
    items.value = data.items || []
    Object.assign(pagination, data.pagination)

    if (pagination.total_pages >= 1 && pagination.page > pagination.total_pages) {
      pagination.page = pagination.total_pages
      await load()
    }
  } catch {
    items.value = []
  } finally {
    loading.value = false
  }
}

function handleFilterChange() {
  pagination.page = 1
  load()
}

function detailRoute(item) {
  return { name: 'item-detail', params: { id: item.id } }
}

async function toggleStatus(item) {
  const nextStatus = item.status === 'active' ? 'offline' : 'active'
  const actionText = nextStatus === 'offline' ? '下架' : '重新上架'

  try {
    await ElMessageBox.confirm(
      nextStatus === 'offline'
        ? '下架后商品将从商品大厅隐藏，仍可在“我的商品”中重新上架。'
        : '重新上架后，商品将重新出现在商品大厅。',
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

  busyId.value = item.id
  try {
    await updateItem(item.id, { status: nextStatus })
    ElMessage.success(`商品已${actionText}`)
    await load()
  } catch {
    // 错误提示由 axios 拦截器统一处理
  } finally {
    busyId.value = null
  }
}

onMounted(load)
</script>

<template>
  <section class="page-shell my-items-page">
    <div class="page-heading with-action">
      <div>
        <span class="eyebrow">YOUR ITEMS</span>
        <h1>我的商品</h1>
        <p>管理已经发布的闲置，维护信息、上架或下架商品。</p>
      </div>
      <el-button type="primary" round @click="router.push({ name: 'item-create' })">
        <el-icon><Plus /></el-icon>
        发布闲置
      </el-button>
    </div>

    <div class="list-toolbar panel">
      <div class="toolbar-copy">
        <strong>商品状态</strong>
        <span>共 {{ pagination.total }} 件商品</span>
      </div>
      <el-radio-group v-model="filters.status" class="status-tabs" @change="handleFilterChange">
        <el-radio-button value="">全部</el-radio-button>
        <el-radio-button value="active">在售</el-radio-button>
        <el-radio-button value="offline">已下架</el-radio-button>
      </el-radio-group>
    </div>

    <div v-loading="loading" class="my-items-list">
      <el-empty
        v-if="!loading && !hasItems"
        description="还没有符合条件的商品"
        class="list-empty"
      >
        <el-button type="primary" @click="handleFilterChange">查看全部</el-button>
        <el-button @click="router.push({ name: 'item-create' })">发布第一件闲置</el-button>
      </el-empty>

      <article v-for="item in items" :key="item.id" class="my-item-card panel">
        <RouterLink :to="detailRoute(item)" class="my-item-cover">
          <img
            v-if="item.image_urls?.length"
            :src="mediaUrl(item.image_urls[0])"
            :alt="item.title"
          />
          <div v-else class="cover-placeholder">
            <el-icon><Picture /></el-icon>
            <span>{{ item.category?.name || '暂无图片' }}</span>
          </div>
        </RouterLink>

        <div class="my-item-main">
          <div class="my-item-head">
            <div>
              <span class="my-item-category">{{ item.category?.name || '未分类' }}</span>
              <h2>
                <RouterLink :to="detailRoute(item)">{{ item.title }}</RouterLink>
              </h2>
            </div>
            <el-tag :type="item.status === 'active' ? 'success' : 'info'" effect="light">
              {{ item.status === 'active' ? '在售' : '已下架' }}
            </el-tag>
          </div>

          <div class="my-item-meta">
            <span class="price">¥{{ formatPrice(item.price) }}</span>
            <span>{{ conditionLabel(item.condition) }}</span>
            <span>发布于 {{ formatDate(item.created_at) }}</span>
          </div>

          <div class="my-item-location">
            <el-icon><Location /></el-icon>
            {{ item.location || '校内面交，地点可协商' }}
          </div>
        </div>

        <div class="my-item-actions">
          <el-button
            round
            @click="router.push({ name: 'item-edit', params: { id: item.id } })"
          >
            编辑
          </el-button>
          <el-button
            round
            :type="item.status === 'active' ? 'danger' : 'success'"
            plain
            :loading="busyId === item.id"
            @click="toggleStatus(item)"
          >
            {{ item.status === 'active' ? '下架' : '重新上架' }}
          </el-button>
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
