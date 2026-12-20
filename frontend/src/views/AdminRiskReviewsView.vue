<script setup>
import { onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { listRiskReviews, reviewRiskReview } from '@/api/assistant'
import { formatDate } from '@/utils/format'

const router = useRouter()

const reviews = ref([])
const loading = ref(true)
const reviewing = ref(false)
const dialogVisible = ref(false)
const activeReview = ref(null)
const adminNote = ref('')
const filters = reactive({
  status: '',
})
const pagination = reactive({
  page: 1,
  page_size: 10,
  total: 0,
  total_pages: 0,
})

const RISK_META = {
  high: { label: '高风险', type: 'danger' },
  medium: { label: '中风险', type: 'warning' },
  low: { label: '低风险', type: 'success' },
}

function riskMeta(level) {
  return RISK_META[level] || { label: level || '未知', type: 'info' }
}

function statusLabel(status) {
  return status === 'reviewed' ? '已复核' : '待复核'
}

function userName(user) {
  return user?.nickname || user?.username || '未知用户'
}

function targetLabel(review) {
  if (review.target_title) {
    return review.target_title
  }
  if (review.item_id) {
    return `商品 #${review.item_id}`
  }
  if (review.demand_id) {
    return `需求 #${review.demand_id}`
  }
  return '仅文本'
}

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
    const data = await listRiskReviews(params)
    reviews.value = data.items || []
    Object.assign(pagination, data.pagination)

    if (pagination.total_pages >= 1 && pagination.page > pagination.total_pages) {
      pagination.page = pagination.total_pages
      await load()
    }
  } catch {
    reviews.value = []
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

function openReview(review) {
  activeReview.value = review
  adminNote.value = review.admin_note || ''
  dialogVisible.value = true
}

async function submitReview() {
  if (!activeReview.value || reviewing.value) {
    return
  }
  reviewing.value = true
  try {
    const updated = await reviewRiskReview(activeReview.value.id, {
      admin_note: adminNote.value.trim(),
    })
    activeReview.value = updated
    ElMessage.success('复核结果已保存')
    await load()
  } catch {
    // 错误提示由 axios 拦截器统一处理
  } finally {
    reviewing.value = false
  }
}

onMounted(load)
</script>

<template>
  <section class="page-shell admin-page">
    <div class="page-heading with-action">
      <div>
        <span class="eyebrow">MODERATION</span>
        <h1>风险复核</h1>
        <p>集中查看交易助手识别出的高风险内容，人工确认后保留复核记录。</p>
      </div>
      <el-button plain @click="router.push({ name: 'admin-users' })">
        <el-icon><User /></el-icon>
        用户管理
      </el-button>
    </div>

    <section class="panel admin-toolbar">
      <el-form inline class="filter-form" @submit.prevent>
        <el-form-item label="复核状态">
          <el-select
            v-model="filters.status"
            placeholder="全部状态"
            class="select-input"
            @change="applyFilters"
          >
            <el-option label="全部状态" value="" />
            <el-option label="待复核" value="pending" />
            <el-option label="已复核" value="reviewed" />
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
          <span class="section-kicker">RISK REVIEWS</span>
          <h2>复核记录</h2>
        </div>
        <span class="table-count">共 {{ pagination.total }} 条记录</span>
      </div>

      <el-table
        v-loading="loading"
        :data="reviews"
        row-key="id"
        empty-text="暂无风险复核记录"
        class="admin-table"
      >
        <el-table-column label="提交用户" min-width="160">
          <template #default="{ row }">
            <div class="risk-user-cell">
              <strong>{{ userName(row.user) }}</strong>
              <span>@{{ row.user?.username }}</span>
            </div>
          </template>
        </el-table-column>

        <el-table-column label="关联标的" min-width="180">
          <template #default="{ row }">
            <span class="risk-target-text">{{ targetLabel(row) }}</span>
          </template>
        </el-table-column>

        <el-table-column label="风险等级" width="110">
          <template #default="{ row }">
            <el-tag :type="riskMeta(row.risk_level).type" effect="light">
              {{ riskMeta(row.risk_level).label }}
            </el-tag>
          </template>
        </el-table-column>

        <el-table-column label="摘要" min-width="220">
          <template #default="{ row }">
            <span class="risk-summary"> {{ row.summary }} </span>
          </template>
        </el-table-column>

        <el-table-column label="状态" width="100">
          <template #default="{ row }">
            <el-tag :type="row.status === 'reviewed' ? 'success' : 'warning'" effect="plain">
              {{ statusLabel(row.status) }}
            </el-tag>
          </template>
        </el-table-column>

        <el-table-column label="提交时间" width="130">
          <template #default="{ row }">
            {{ formatDate(row.created_at) }}
          </template>
        </el-table-column>

        <el-table-column label="操作" width="110" fixed="right">
          <template #default="{ row }">
            <el-button size="small" type="primary" plain @click="openReview(row)">
              {{ row.status === 'reviewed' ? '查看' : '复核' }}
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
          @current-change="load"
        />
      </div>
    </section>

    <el-dialog
      v-model="dialogVisible"
      title="风险复核详情"
      width="min(720px, 92vw)"
      destroy-on-close
    >
      <template v-if="activeReview">
        <div class="risk-detail-head">
          <el-tag :type="riskMeta(activeReview.risk_level).type" effect="dark">
            {{ riskMeta(activeReview.risk_level).label }}
          </el-tag>
          <el-tag :type="activeReview.status === 'reviewed' ? 'success' : 'warning'" effect="plain">
            {{ statusLabel(activeReview.status) }}
          </el-tag>
          <span class="risk-detail-id">记录 #{{ activeReview.id }}</span>
        </div>

        <p class="risk-detail-summary">{{ activeReview.summary }}</p>

        <div class="risk-detail-grid">
          <div>
            <span>提交用户</span>
            <strong>{{ userName(activeReview.user) }} @{{ activeReview.user?.username }}</strong>
          </div>
          <div>
            <span>关联标的</span>
            <strong>{{ targetLabel(activeReview) }}</strong>
          </div>
          <div>
            <span>提交时间</span>
            <strong>{{ formatDate(activeReview.created_at) }}</strong>
          </div>
          <div>
            <span>当前处理人</span>
            <strong>
              {{ activeReview.reviewer ? userName(activeReview.reviewer) : '尚未复核' }}
            </strong>
          </div>
        </div>

        <div class="risk-detail-block">
          <h3>风险点</h3>
          <ul v-if="activeReview.risk_points?.length" class="risk-point-list">
            <li v-for="point in activeReview.risk_points" :key="point.code">
              <div>
                <strong>{{ point.label }}</strong>
                <el-tag :type="riskMeta(point.level).type" size="small" effect="plain">
                  {{ riskMeta(point.level).label }}
                </el-tag>
              </div>
              <p>{{ point.detail }}</p>
              <small>建议：{{ point.advice }}</small>
            </li>
          </ul>
          <p v-else class="risk-detail-empty">未识别出明确风险点。</p>
        </div>

        <div class="risk-detail-block">
          <h3>提交文本</h3>
          <p class="risk-detail-text">{{ activeReview.text || '仅关联标的，未提交补充文本' }}</p>
        </div>

        <div v-if="activeReview.status === 'reviewed'" class="risk-detail-block">
          <h3>复核记录</h3>
          <p class="risk-detail-text">{{ activeReview.admin_note || '未填写复核备注' }}</p>
          <p v-if="activeReview.reviewed_at" class="risk-detail-meta">
            复核时间：{{ formatDate(activeReview.reviewed_at) }}
          </p>
        </div>

        <div v-else class="risk-detail-block">
          <h3>复核备注</h3>
          <el-input
            v-model="adminNote"
            type="textarea"
            :rows="3"
            maxlength="500"
            show-word-limit
            placeholder="可填写处理说明或后续跟进建议"
          />
        </div>
      </template>

      <template #footer>
        <el-button @click="dialogVisible = false">关闭</el-button>
        <el-button
          v-if="activeReview?.status !== 'reviewed'"
          type="primary"
          :loading="reviewing"
          @click="submitReview"
        >
          完成复核
        </el-button>
      </template>
    </el-dialog>
  </section>
</template>
