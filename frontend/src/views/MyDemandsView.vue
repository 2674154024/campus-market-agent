<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { listMyDemands, updateDemand } from '@/api/demands'
import { conditionLabel, formatBudget, formatDate } from '@/utils/format'

const router = useRouter()

const demands = ref([])
const loading = ref(true)
const busyId = ref(null)
const filters = reactive({ status: '' })
const pagination = reactive({
  page: 1,
  page_size: 8,
  total: 0,
  total_pages: 0,
})

const hasDemands = computed(() => demands.value.length > 0)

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

    const data = await listMyDemands(params)
    demands.value = data.items || []
    Object.assign(pagination, data.pagination)

    if (pagination.total_pages >= 1 && pagination.page > pagination.total_pages) {
      pagination.page = pagination.total_pages
      await load()
    }
  } catch {
    demands.value = []
  } finally {
    loading.value = false
  }
}

function handleFilterChange() {
  pagination.page = 1
  load()
}

function detailRoute(demand) {
  return { name: 'demand-detail', params: { id: demand.id } }
}

async function toggleStatus(demand) {
  const nextStatus = demand.status === 'open' ? 'closed' : 'open'
  const actionText = nextStatus === 'closed' ? '关闭' : '重新开启'

  try {
    await ElMessageBox.confirm(
      nextStatus === 'closed'
        ? '关闭后该需求将从需求大厅隐藏，仍可在“我的需求”中重新开启。'
        : '重新开启后，该需求将重新出现在需求大厅。',
      '需求状态',
      {
        type: 'warning',
        confirmButtonText: actionText,
        cancelButtonText: '取消',
      },
    )
  } catch {
    return
  }

  busyId.value = demand.id
  try {
    await updateDemand(demand.id, { status: nextStatus })
    ElMessage.success(`需求已${actionText}`)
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
  <section class="page-shell my-items-page my-demands-page">
    <div class="page-heading with-action">
      <div>
        <span class="eyebrow">YOUR REQUESTS</span>
        <h1>我的需求</h1>
        <p>管理已经发布的求购需求，维护信息、关闭或重新开启需求。</p>
      </div>
      <el-button type="primary" round @click="router.push({ name: 'demand-create' })">
        <el-icon><Plus /></el-icon>
        发布求购
      </el-button>
    </div>

    <div class="list-toolbar panel">
      <div class="toolbar-copy">
        <strong>需求状态</strong>
        <span>共 {{ pagination.total }} 条需求</span>
      </div>
      <el-radio-group v-model="filters.status" class="status-tabs" @change="handleFilterChange">
        <el-radio-button value="">全部</el-radio-button>
        <el-radio-button value="open">求购中</el-radio-button>
        <el-radio-button value="closed">已关闭</el-radio-button>
      </el-radio-group>
    </div>

    <div v-loading="loading" class="my-items-list">
      <el-empty
        v-if="!loading && !hasDemands"
        description="还没有符合条件的求购需求"
        class="list-empty"
      >
        <el-button type="primary" @click="handleFilterChange">查看全部</el-button>
        <el-button @click="router.push({ name: 'demand-create' })">发布第一条需求</el-button>
      </el-empty>

      <article v-for="demand in demands" :key="demand.id" class="my-demand-card panel">
        <div class="my-item-main">
          <div class="my-item-head">
            <div>
              <span class="my-item-category">{{ demand.category?.name || '未分类' }}</span>
              <h2>
                <RouterLink :to="detailRoute(demand)">{{ demand.title }}</RouterLink>
              </h2>
            </div>
            <el-tag :type="demand.status === 'open' ? 'success' : 'info'" effect="light">
              {{ demand.status === 'open' ? '求购中' : '已关闭' }}
            </el-tag>
          </div>

          <div class="my-item-meta">
            <span class="price">{{ formatBudget(demand.budget_min, demand.budget_max) }}</span>
            <span>{{ demand.condition ? conditionLabel(demand.condition) : '成色不限' }}</span>
            <span>发布于 {{ formatDate(demand.created_at) }}</span>
          </div>

          <div class="my-demand-meta">
            <span v-if="demand.preferred_brand">品牌：{{ demand.preferred_brand }}</span>
            <span v-if="demand.specification">规格：{{ demand.specification }}</span>
            <span>数量 {{ demand.quantity }} 件</span>
          </div>

          <div class="my-item-location">
            <el-icon><Location /></el-icon>
            {{ demand.location || '校内面交，地点可协商' }}
            <span v-if="demand.acceptable_time">· {{ demand.acceptable_time }}</span>
          </div>
        </div>

        <div class="my-item-actions">
          <el-button
            round
            @click="router.push({ name: 'demand-edit', params: { id: demand.id } })"
          >
            编辑
          </el-button>
          <el-button
            round
            :type="demand.status === 'open' ? 'danger' : 'success'"
            plain
            :loading="busyId === demand.id"
            @click="toggleStatus(demand)"
          >
            {{ demand.status === 'open' ? '关闭需求' : '重新开启' }}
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
