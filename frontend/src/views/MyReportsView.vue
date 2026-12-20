<script setup>
import { onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { listMyReports } from '@/api/reports'
import { mediaUrl } from '@/config/appRuntime'
import {
  REPORT_STATUS_OPTIONS,
  REPORT_TARGET_LABELS,
  formatDateTime,
  reportStatusMeta,
} from '@/utils/format'

const router = useRouter()

const reports = ref([])
const loading = ref(true)
const filters = reactive({ status: '' })
const pagination = reactive({
  page: 1,
  page_size: 10,
  total: 0,
  total_pages: 0,
})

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
    const data = await listMyReports(params)
    reports.value = data.items || []
    Object.assign(pagination, data.pagination)

    if (pagination.total_pages >= 1 && pagination.page > pagination.total_pages) {
      pagination.page = pagination.total_pages
      await load()
    }
  } catch {
    reports.value = []
  } finally {
    loading.value = false
  }
}

function applyFilters() {
  pagination.page = 1
  load()
}

function resetFilters() {
  filters.status = ''
  pagination.page = 1
  load()
}

function targetLabel(report) {
  const label = REPORT_TARGET_LABELS[report.target_type] || '内容'
  return `${label} #${report.target_id}`
}

function targetRoute(report) {
  if (report.target_type === 'item') {
    return { name: 'item-detail', params: { id: report.target_id } }
  }
  if (report.target_type === 'demand') {
    return { name: 'demand-detail', params: { id: report.target_id } }
  }
  return null
}

onMounted(load)
</script>

<template>
  <section class="page-shell admin-page reports-page">
    <div class="page-heading with-action">
      <div>
        <span class="eyebrow">MY REPORTS</span>
        <h1>我的举报</h1>
        <p>查看已提交举报的处理状态、管理员说明和处罚结果。</p>
      </div>
      <el-button plain round @click="router.push({ name: 'home' })">
        <el-icon><Goods /></el-icon>
        返回商品大厅
      </el-button>
    </div>

    <section class="panel admin-toolbar">
      <el-form inline class="filter-form" @submit.prevent>
        <el-form-item label="处理状态">
          <el-select v-model="filters.status" placeholder="全部状态" class="select-input">
            <el-option label="全部状态" value="" />
            <el-option
              v-for="option in REPORT_STATUS_OPTIONS"
              :key="option.value"
              :label="option.label"
              :value="option.value"
            />
          </el-select>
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
          <span class="section-kicker">REPORTS</span>
          <h2>举报记录</h2>
        </div>
        <span class="table-count">共 {{ pagination.total }} 条举报</span>
      </div>

      <el-table
        v-loading="loading"
        :data="reports"
        row-key="id"
        empty-text="你还没有提交过举报"
        class="admin-table"
      >
        <el-table-column type="expand">
          <template #default="{ row }">
            <div class="report-expand">
              <p class="report-expand-text">{{ row.description }}</p>
              <div v-if="row.evidence_urls?.length" class="report-evidence">
                <a
                  v-for="(url, index) in row.evidence_urls"
                  :key="url"
                  :href="mediaUrl(url)"
                  target="_blank"
                  rel="noopener"
                >
                  <img :src="mediaUrl(url)" :alt="`举报证据 ${index + 1}`" />
                </a>
              </div>
              <dl class="report-expand-meta">
                <div v-if="row.admin_note">
                  <dt>管理员说明</dt>
                  <dd>{{ row.admin_note }}</dd>
                </div>
                <div>
                  <dt>被举报用户</dt>
                  <dd>{{ row.target_user?.nickname || row.target_user?.username || '未知用户' }}</dd>
                </div>
                <div v-if="row.handled_at">
                  <dt>处理时间</dt>
                  <dd>{{ formatDateTime(row.handled_at) }}</dd>
                </div>
              </dl>
            </div>
          </template>
        </el-table-column>

        <el-table-column label="举报对象" min-width="150">
          <template #default="{ row }">
            <RouterLink v-if="targetRoute(row)" :to="targetRoute(row)" class="table-link">
              {{ targetLabel(row) }}
            </RouterLink>
            <span v-else>{{ targetLabel(row) }}</span>
          </template>
        </el-table-column>

        <el-table-column prop="reason" label="举报原因" min-width="220" />

        <el-table-column label="状态" width="120">
          <template #default="{ row }">
            <el-tag :type="reportStatusMeta(row.status).type" effect="light">
              {{ reportStatusMeta(row.status).label }}
            </el-tag>
          </template>
        </el-table-column>

        <el-table-column label="提交时间" width="170">
          <template #default="{ row }">
            {{ formatDateTime(row.created_at) }}
          </template>
        </el-table-column>

        <el-table-column label="处理结果" min-width="220">
          <template #default="{ row }">
            <span v-if="row.admin_note" class="table-muted">{{ row.admin_note }}</span>
            <span v-else class="table-muted">尚未填写处理说明</span>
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
          @current-change="load"
        />
      </div>
    </section>
  </section>
</template>
