<script setup>
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { getDemand, updateDemand } from '@/api/demands'
import { useAuthStore } from '@/stores/auth'
import { mediaUrl } from '@/config/appRuntime'
import { conditionLabel, formatBudget, formatDate } from '@/utils/format'
import ReportDialog from '@/components/ReportDialog.vue'
import UserReputationDialog from '@/components/UserReputationDialog.vue'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()

const demand = ref(null)
const loading = ref(true)
const busy = ref(false)
const reportVisible = ref(false)
const reputationVisible = ref(false)

const buyerName = computed(
  () => demand.value?.buyer?.nickname || demand.value?.buyer?.username || '同学',
)
const canManage = computed(() => {
  if (!auth.user || !demand.value) {
    return false
  }
  return auth.isAdmin || auth.user.id === demand.value.buyer?.id
})
const isOwner = computed(
  () => Boolean(auth.user && demand.value && auth.user.id === demand.value.buyer?.id),
)
const canReport = computed(
  () => Boolean(auth.isAuthenticated && demand.value && !isOwner.value),
)
const parseSourceLabel = computed(() => {
  if (demand.value?.parse_source === 'llm') {
    return '大模型'
  }
  if (demand.value?.parse_source === 'rule') {
    return '规则'
  }
  return ''
})

async function load() {
  loading.value = true
  try {
    demand.value = await getDemand(route.params.id)
  } catch {
    demand.value = null
  } finally {
    loading.value = false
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

async function toggleStatus() {
  if (!demand.value) {
    return
  }
  const nextStatus = demand.value.status === 'open' ? 'closed' : 'open'
  const actionText = nextStatus === 'closed' ? '关闭' : '重新开启'

  try {
    await ElMessageBox.confirm(
      nextStatus === 'closed'
        ? '关闭后该求购需求将从需求大厅隐藏，你可以在“我的需求”中重新开启。'
        : '重新开启后，该求购需求将重新出现在需求大厅。',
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

  busy.value = true
  try {
    demand.value = await updateDemand(demand.value.id, { status: nextStatus })
    ElMessage.success(`需求已${actionText === '关闭' ? '关闭' : '重新开启'}`)
  } catch {
    // 错误提示由 axios 拦截器统一处理
  } finally {
    busy.value = false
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
  <section class="detail-page demand-detail-page">
    <div class="detail-topbar">
      <el-button text @click="router.back()">
        <el-icon><ArrowLeft /></el-icon>
        返回
      </el-button>
      <span class="detail-crumb">需求详情</span>
    </div>

    <div v-loading="loading" class="detail-layout demand-detail-layout">
      <template v-if="demand">
        <div class="detail-info panel demand-detail-info">
          <div class="detail-tags">
            <el-tag effect="plain">{{ demand.category?.name || '未分类' }}</el-tag>
            <el-tag v-if="demand.condition" type="warning" effect="light">
              {{ conditionLabel(demand.condition) }}
            </el-tag>
            <el-tag :type="demand.status === 'open' ? 'success' : 'info'">
              {{ demand.status === 'open' ? '求购中' : '已关闭' }}
            </el-tag>
          </div>

          <h1>{{ demand.title }}</h1>

          <div class="demand-detail-budget">{{ formatBudget(demand.budget_min, demand.budget_max) }}</div>

          <p class="item-description">{{ demand.description }}</p>

          <p v-if="parseSourceLabel" class="demand-parse-note">
            <el-icon><InfoFilled /></el-icon>
            该需求信息由{{ parseSourceLabel }}辅助解析，并经用户确认后发布。
          </p>

          <div class="spec-grid">
            <div class="spec-item">
              <span>品牌偏好</span>
              <strong>{{ demand.preferred_brand || '不限' }}</strong>
            </div>
            <div class="spec-item">
              <span>规格型号</span>
              <strong>{{ demand.specification || '不限' }}</strong>
            </div>
            <div class="spec-item">
              <span>成色要求</span>
              <strong>{{ demand.condition ? conditionLabel(demand.condition) : '不限' }}</strong>
            </div>
            <div class="spec-item">
              <span>数量</span>
              <strong>{{ demand.quantity }} 件</strong>
            </div>
            <div class="spec-item">
              <span>交易地点</span>
              <strong>{{ demand.location || '校内协商' }}</strong>
            </div>
            <div class="spec-item">
              <span>可交易时间</span>
              <strong>{{ demand.acceptable_time || '协商' }}</strong>
            </div>
            <div class="spec-item">
              <span>发布时间</span>
              <strong>{{ formatDate(demand.created_at) }}</strong>
            </div>
            <div class="spec-item">
              <span>当前状态</span>
              <strong>{{ demand.status === 'open' ? '求购中' : '已关闭' }}</strong>
            </div>
          </div>

          <div v-if="demand.tags?.length" class="detail-tag-list">
            <span v-for="tag in demand.tags" :key="tag">#{{ tag }}</span>
          </div>

          <div class="seller-card">
            <button
              type="button"
              class="seller-profile-trigger"
              aria-label="查看求购者资料"
              title="查看求购者资料"
              @click="reputationVisible = true"
            >
              <el-avatar :size="48" :src="mediaUrl(demand.buyer?.avatar_url) || undefined">
                {{ buyerName.slice(0, 1) }}
              </el-avatar>
              <span class="seller-copy">
                <strong>{{ buyerName }}</strong>
                <span>
                  @{{ demand.buyer?.username }} · {{ demand.buyer?.campus || '校内同学' }}
                </span>
              </span>
            </button>
            <span class="seller-badge">求购者</span>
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
                query: { demand: demand.id },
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
                query: { demand: demand.id },
              })"
            >
              <el-icon><MagicStick /></el-icon>
              智能匹配商品
            </el-button>
            <el-button
              type="primary"
              @click="router.push({ name: 'demand-edit', params: { id: demand.id } })"
            >
              编辑需求
            </el-button>
            <el-button
              :type="demand.status === 'open' ? 'danger' : 'success'"
              plain
              :loading="busy"
              @click="toggleStatus"
            >
              {{ demand.status === 'open' ? '关闭需求' : '重新开启' }}
            </el-button>
          </div>

          <div v-if="!canManage && canReport" class="detail-actions">
            <el-button plain type="danger" @click="openReport">
              <el-icon><Warning /></el-icon>
              举报需求
            </el-button>
          </div>

          <p class="detail-note">
            请通过平台内沟通确认需求细节，交易前核实商品情况；遇到要求提前转账、缴纳押金或引导到站外的情况，请提高警惕。
          </p>
        </div>
      </template>

      <el-empty
        v-else-if="!loading"
        class="detail-empty demand-detail-empty"
        description="需求不存在或已关闭"
      >
        <el-button type="primary" @click="router.push({ name: 'demand-list' })">
          回到需求大厅
        </el-button>
      </el-empty>
    </div>

    <ReportDialog
      v-model="reportVisible"
      target-type="demand"
      :target-id="demand?.id || 0"
      :target-title="demand?.title || ''"
    />
    <UserReputationDialog
      v-model="reputationVisible"
      :user-id="demand?.buyer?.id || 0"
      :user-name="buyerName"
      :user="demand?.buyer"
    />
  </section>
</template>
