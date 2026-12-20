<script setup>
import { onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { listAdminReports, reviewReport } from '@/api/admin'
import { mediaUrl } from '@/config/appRuntime'
import {
  REPORT_STATUS_OPTIONS,
  REPORT_TARGET_LABELS,
  formatDateTime,
  reportStatusMeta,
} from '@/utils/format'

const loading = ref(false)
const reports = ref([])
const filters = reactive({ status: '' })
const pagination = reactive({
  page: 1,
  page_size: 10,
  total: 0,
  total_pages: 0,
})

const detailVisible = ref(false)
const current = ref(null)
const saving = ref(false)
const reviewForm = reactive({
  action: 'uphold',
  admin_note: '',
})

async function loadReports() {
  loading.value = true
  try {
    const params = {
      page: pagination.page,
      page_size: pagination.page_size,
    }
    if (filters.status) {
      params.status = filters.status
    }
    const data = await listAdminReports(params)
    reports.value = data.items || []
    Object.assign(pagination, data.pagination)
    if (pagination.total_pages >= 1 && pagination.page > pagination.total_pages) {
      pagination.page = pagination.total_pages
      await loadReports()
    }
  } catch {
    reports.value = []
  } finally {
    loading.value = false
  }
}

function applyFilters() {
  pagination.page = 1
  loadReports()
}

function resetFilters() {
  filters.status = ''
  pagination.page = 1
  loadReports()
}

function targetText(report) {
  const label = REPORT_TARGET_LABELS[report.target_type] || report.target_type
  return `${label} #${report.target_id}`
}

function targetRoute(report) {
  if (report.target_type === 'item') {
    return { name: 'item-detail', params: { id: report.target_id } }
  }
  if (report.target_type === 'demand') {
    return { name: 'demand-detail', params: { id: report.target_id } }
  }
  if (report.target_type === 'order') {
    return { name: 'order-detail', params: { id: report.target_id } }
  }
  return null
}

function openDetail(report) {
  current.value = report
  reviewForm.action = 'uphold'
  reviewForm.admin_note = ''
  detailVisible.value = true
}

async function submitReview() {
  if (!current.value || saving.value) {
    return
  }
  saving.value = true
  try {
    const payload = {
      action: reviewForm.action,
      admin_note: reviewForm.admin_note.trim() || null,
    }
    await reviewReport(current.value.id, payload)
    ElMessage.success(
      reviewForm.action === 'uphold' ? '举报已判定成立' : '举报已判定不成立',
    )
    detailVisible.value = false
    await loadReports()
  } catch {
    // 错误提示由 axios 拦截器统一处理
  } finally {
    saving.value = false
  }
}

onMounted(loadReports)
</script>

<template>
  <section class="page-shell admin-page admin-reports-page">
    <div class="page-heading with-action">
      <div>
        <span class="eyebrow">MODERATION</span>
        <h1>举报审核</h1>
        <p>查看用户提交的举报材料，判定举报是否成立，并记录处理意见。</p>
      </div>
      <el-button plain round @click="$router.push({ name: 'admin-hub' })">
        <el-icon><ArrowLeft /></el-icon>
        返回管理后台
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
        <span class="table-count">共 {{ pagination.total }} 条记录</span>
      </div>
      <el-table
        v-loading="loading"
        :data="reports"
        row-key="id"
        empty-text="暂无举报记录"
        class="admin-table"
      >
        <el-table-column label="编号" width="70" prop="id" />
        <el-table-column label="举报对象" min-width="140">
          <template #default="{ row }">
            <RouterLink v-if="targetRoute(row)" :to="targetRoute(row)" class="table-link">
              {{ targetText(row) }}
            </RouterLink>
            <span v-else class="table-muted">{{ targetText(row) }}</span>
          </template>
        </el-table-column>
        <el-table-column label="举报人" min-width="120">
          <template #default="{ row }">
            {{ row.reporter?.nickname || row.reporter?.username || '—' }}
          </template>
        </el-table-column>
        <el-table-column label="被举报用户" min-width="120">
          <template #default="{ row }">
            {{ row.target_user?.nickname || row.target_user?.username || '—' }}
          </template>
        </el-table-column>
        <el-table-column label="举报原因与说明" min-width="260">
          <template #default="{ row }">
            <div class="report-cell">
              <strong>{{ row.reason }}</strong>
              <span class="report-cell-desc">{{ row.description }}</span>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="110">
          <template #default="{ row }">
            <el-tag :type="reportStatusMeta(row.status).type" effect="light">
              {{ reportStatusMeta(row.status).label }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="提交时间" width="150">
          <template #default="{ row }">
            {{ formatDateTime(row.created_at) }}
          </template>
        </el-table-column>
        <el-table-column label="操作" width="90" fixed="right">
          <template #default="{ row }">
            <el-button
              size="small"
              :type="row.status === 'pending' ? 'primary' : 'default'"
              :plain="row.status === 'pending'"
              @click="openDetail(row)"
            >
              {{ row.status === 'pending' ? '审核' : '查看' }}
            </el-button>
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
          @current-change="loadReports"
        />
      </div>
    </section>

    <el-dialog
      v-model="detailVisible"
      :title="current ? `举报审核 #${current.id}` : '举报审核'"
      width="min(760px, 94vw)"
      destroy-on-close
    >
      <template v-if="current">
        <div class="report-detail-grid">
          <div>
            <span class="report-detail-label">举报对象</span>
            <RouterLink v-if="targetRoute(current)" :to="targetRoute(current)" class="table-link">
              {{ targetText(current) }}
            </RouterLink>
            <span v-else>{{ targetText(current) }}</span>
          </div>
          <div>
            <span class="report-detail-label">提交时间</span>
            <span>{{ formatDateTime(current.created_at) }}</span>
          </div>
          <div>
            <span class="report-detail-label">举报人</span>
            <span>
              {{ current.reporter?.nickname || current.reporter?.username }}
              <span class="table-muted">@{{ current.reporter?.username }}</span>
            </span>
          </div>
          <div>
            <span class="report-detail-label">被举报用户</span>
            <span>
              {{ current.target_user?.nickname || current.target_user?.username }}
              <span class="table-muted">@{{ current.target_user?.username }}</span>
            </span>
          </div>
        </div>

        <div class="report-detail-block">
          <span class="report-detail-label">举报原因</span>
          <p>{{ current.reason }}</p>
        </div>
        <div class="report-detail-block">
          <span class="report-detail-label">情况说明</span>
          <p class="report-detail-text">{{ current.description }}</p>
        </div>

        <div v-if="current.evidence_urls?.length" class="report-detail-block">
          <span class="report-detail-label">证据图片</span>
          <div class="report-detail-images">
            <el-image
              v-for="(url, index) in current.evidence_urls"
              :key="url"
              :src="mediaUrl(url)"
              :preview-src-list="current.evidence_urls.map(mediaUrl)"
              :initial-index="index"
              fit="cover"
              class="report-detail-image"
              preview-teleported
            />
          </div>
        </div>

        <div v-if="current.status === 'pending'" class="report-review-box">
          <div class="report-review-row">
            <span class="report-detail-label">处理结果</span>
            <el-radio-group v-model="reviewForm.action">
              <el-radio-button value="uphold">举报成立</el-radio-button>
              <el-radio-button value="reject">举报不成立</el-radio-button>
            </el-radio-group>
          </div>
          <el-input
            v-model="reviewForm.admin_note"
            type="textarea"
            :rows="3"
            maxlength="1000"
            show-word-limit
            placeholder="填写处理说明或备注（可选）"
          />
          <p class="report-review-hint">
            判定举报成立时，系统会按规则扣减被举报用户的信用分；判定不成立不会扣分。
          </p>
        </div>
        <div v-else class="report-handled-note">
          <el-tag :type="reportStatusMeta(current.status).type" effect="light">
            {{ reportStatusMeta(current.status).label }}
          </el-tag>
          <span>{{ formatDateTime(current.handled_at) }}</span>
          <span v-if="current.handled_by" class="table-muted">
            处理人：{{ current.handled_by.nickname || current.handled_by.username }}
          </span>
          <p v-if="current.admin_note" class="report-handled-note-text">
            {{ current.admin_note }}
          </p>
        </div>
      </template>
      <template #footer>
        <el-button @click="detailVisible = false">
          {{ current?.status === 'pending' ? '取消' : '关闭' }}
        </el-button>
        <el-button
          v-if="current?.status === 'pending'"
          type="primary"
          :loading="saving"
          @click="submitReview"
        >
          提交处理
        </el-button>
      </template>
    </el-dialog>
  </section>
</template>
