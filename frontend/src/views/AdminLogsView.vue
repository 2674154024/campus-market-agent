<script setup>
import { onMounted, reactive, ref } from 'vue'
import { listOperationLogs } from '@/api/admin'
import { formatDateTime } from '@/utils/format'

const ACTION_OPTIONS = [
  { value: 'order.create', label: '创建订单' },
  { value: 'order.accept', label: '接受订单' },
  { value: 'order.reject', label: '拒绝订单' },
  { value: 'order.cancel', label: '取消订单' },
  { value: 'order.complete', label: '完成订单' },
  { value: 'review.create', label: '发布评价' },
  { value: 'report.create', label: '提交举报' },
  { value: 'report.upheld', label: '举报成立' },
  { value: 'report.rejected', label: '举报不成立' },
  { value: 'admin.category.create', label: '创建分类' },
  { value: 'admin.category.update', label: '编辑分类' },
  { value: 'admin.category.delete', label: '删除分类' },
  { value: 'admin.item.status', label: '修改商品状态' },
  { value: 'admin.demand.status', label: '修改需求状态' },
  { value: 'knowledge.create', label: '创建知识文档' },
  { value: 'knowledge.update', label: '更新知识文档' },
  { value: 'knowledge.delete', label: '删除知识文档' },
]

const ACTION_LABELS = Object.fromEntries(ACTION_OPTIONS.map((item) => [item.value, item.label]))

const loading = ref(false)
const logs = ref([])
const filters = reactive({
  action: '',
  keyword: '',
})
const pagination = reactive({
  page: 1,
  page_size: 10,
  total: 0,
  total_pages: 0,
})

async function loadLogs() {
  loading.value = true
  try {
    const params = {
      page: pagination.page,
      page_size: pagination.page_size,
    }
    if (filters.action) {
      params.action = filters.action
    }
    const keyword = filters.keyword.trim()
    if (keyword) {
      params.keyword = keyword
    }
    const data = await listOperationLogs(params)
    logs.value = data.items || []
    Object.assign(pagination, data.pagination)
    if (pagination.total_pages >= 1 && pagination.page > pagination.total_pages) {
      pagination.page = pagination.total_pages
      await loadLogs()
    }
  } catch {
    logs.value = []
  } finally {
    loading.value = false
  }
}

function applyFilters() {
  pagination.page = 1
  loadLogs()
}

function resetFilters() {
  filters.action = ''
  filters.keyword = ''
  pagination.page = 1
  loadLogs()
}

function actionLabel(action) {
  return ACTION_LABELS[action] || action
}

function prettyDetail(detail) {
  if (!detail || !Object.keys(detail).length) {
    return '无附加详情'
  }
  return JSON.stringify(detail, null, 2)
}

onMounted(loadLogs)
</script>

<template>
  <section class="page-shell admin-page admin-logs-page">
    <div class="page-heading with-action">
      <div>
        <span class="eyebrow">AUDIT</span>
        <h1>操作日志</h1>
        <p>查看订单、评价、举报、内容管理和知识库维护等关键操作记录，便于追溯与排查。</p>
      </div>
      <el-button plain round @click="$router.push({ name: 'admin-hub' })">
        <el-icon><ArrowLeft /></el-icon>
        返回管理后台
      </el-button>
    </div>

    <section class="panel admin-toolbar">
      <el-form inline class="filter-form" @submit.prevent>
        <el-form-item label="动作">
          <el-select
            v-model="filters.action"
            clearable
            filterable
            allow-create
            default-first-option
            placeholder="全部动作"
            class="select-input action-select"
          >
            <el-option
              v-for="option in ACTION_OPTIONS"
              :key="option.value"
              :label="option.label"
              :value="option.value"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="关键词">
          <el-input
            v-model="filters.keyword"
            clearable
            maxlength="100"
            placeholder="摘要、动作或对象类型"
            class="keyword-input"
            @keyup.enter="applyFilters"
          />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="applyFilters">查询</el-button>
          <el-button @click="resetFilters">重置</el-button>
        </el-form-item>
      </el-form>
    </section>

    <section class="panel admin-table-panel">
      <div class="table-head">
        <div>
          <span class="section-kicker">LOGS</span>
          <h2>操作记录</h2>
        </div>
        <span class="table-count">共 {{ pagination.total }} 条日志</span>
      </div>
      <el-table
        v-loading="loading"
        :data="logs"
        row-key="id"
        empty-text="暂无操作日志"
        class="admin-table log-table"
      >
        <el-table-column type="expand">
          <template #default="{ row }">
            <div class="log-detail">
              <span class="section-kicker">DETAIL</span>
              <pre class="log-detail-json">{{ prettyDetail(row.detail) }}</pre>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="时间" width="160">
          <template #default="{ row }">
            {{ formatDateTime(row.created_at) }}
          </template>
        </el-table-column>
        <el-table-column label="操作人" min-width="120">
          <template #default="{ row }">
            <template v-if="row.actor">
              {{ row.actor.nickname || row.actor.username }}
              <span class="table-muted">@{{ row.actor.username }}</span>
            </template>
            <span v-else class="table-muted">系统</span>
          </template>
        </el-table-column>
        <el-table-column label="动作" width="170">
          <template #default="{ row }">
            <div class="log-action">
              <strong>{{ actionLabel(row.action) }}</strong>
              <span class="table-muted">{{ row.action }}</span>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="摘要" min-width="280">
          <template #default="{ row }">
            {{ row.summary }}
          </template>
        </el-table-column>
        <el-table-column label="对象" width="130">
          <template #default="{ row }">
            <template v-if="row.target_type">
              {{ row.target_type }} #{{ row.target_id ?? '—' }}
            </template>
            <span v-else class="table-muted">—</span>
          </template>
        </el-table-column>
      </el-table>

      <div v-if="pagination.total > pagination.page_size" class="pagination-wrap">
        <el-pagination
          v-model:current-page="pagination.page"
          :page-size="pagination.page_size"
          :total="pagination.total"
          background
          layout="prev, pager, next, total"
          @current-change="loadLogs"
        />
      </div>
    </section>
  </section>
</template>
