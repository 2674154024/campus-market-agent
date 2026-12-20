<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { getMyCredit } from '@/api/credits'
import { CREDIT_LEVEL_META, formatDateTime } from '@/utils/format'

const router = useRouter()

const credit = ref(null)
const loading = ref(true)

const levelMeta = computed(
  () => CREDIT_LEVEL_META[credit.value?.level] || { type: 'info' },
)
const scorePercent = computed(() => {
  const score = Number(credit.value?.score ?? 0)
  return Math.max(0, Math.min(100, Math.round((score / 120) * 100)))
})
const levelNote = computed(() => {
  const level = credit.value?.level
  if (level === '信用优秀') {
    return '履约记录良好，继续保持，让更多同学放心与你交易。'
  }
  if (level === '信用良好') {
    return '当前信用稳健，完成订单并收到好评可以继续提升。'
  }
  if (level === '信用一般') {
    return '建议按时确认交易、如实描述，并积极处理沟通中的分歧。'
  }
  return '请从按时完成交易、如实描述商品和保持良好沟通做起。'
})
const logs = computed(() => credit.value?.logs || [])

const LOG_CATEGORY_LABELS = {
  order_completed: '订单完成',
  order_canceled: '订单取消',
  review: '收到评价',
  report_upheld: '举报成立',
}

async function load() {
  loading.value = true
  try {
    credit.value = await getMyCredit()
  } catch {
    credit.value = null
  } finally {
    loading.value = false
  }
}

function logCategoryLabel(category) {
  return LOG_CATEGORY_LABELS[category] || category || '信用变动'
}

function formatDelta(delta) {
  const value = Number(delta || 0)
  if (value > 0) {
    return `+${value}`
  }
  return String(value)
}

onMounted(load)
</script>

<template>
  <section class="page-shell credit-page">
    <div class="page-heading with-action">
      <div>
        <span class="eyebrow">CREDIT</span>
        <h1>我的信用</h1>
        <p>信用分来自订单完成、交易评价与举报处理记录，是校内交易的重要参考。</p>
      </div>
      <el-button plain round @click="router.push({ name: 'orders' })">
        <el-icon><List /></el-icon>
        我的订单
      </el-button>
    </div>

    <div v-loading="loading" class="credit-layout">
      <section v-if="credit" class="panel credit-summary-panel">
        <div class="credit-score-wrap">
          <div class="credit-score-ring" :style="{ '--credit-percent': `${scorePercent}%` }">
            <strong>{{ credit.score }}</strong>
            <span>信用分</span>
          </div>
          <div class="credit-score-copy">
            <span class="section-kicker">CREDIT SCORE</span>
            <el-tag :type="levelMeta.type" size="large" effect="dark">
              {{ credit.level }}
            </el-tag>
            <p>{{ levelNote }}</p>
            <small>初始 100 分，满分 120 分，分数范围 0–120。</small>
          </div>
        </div>

        <div class="credit-metrics">
          <div>
            <strong>{{ credit.completed_orders }}</strong>
            <span>完成订单</span>
          </div>
          <div>
            <strong>{{ credit.canceled_orders }}</strong>
            <span>取消订单</span>
          </div>
          <div>
            <strong>{{ credit.reviews_received }}</strong>
            <span>收到评价</span>
          </div>
          <div>
            <strong>{{ credit.average_rating ?? '—' }}</strong>
            <span>平均评分</span>
          </div>
          <div>
            <strong>{{ credit.reports_upheld }}</strong>
            <span>举报成立</span>
          </div>
        </div>
        <p class="credit-updated">
          最近更新：{{ formatDateTime(credit.updated_at) }}
        </p>
      </section>

      <section class="panel credit-rule-panel">
        <span class="section-kicker">HOW SCORE WORKS</span>
        <h2>信用分规则</h2>
        <ul class="credit-rule-list">
          <li><b>完成订单</b><span>交易双方各 +2 分</span></li>
          <li><b>收到评价</b><span>每颗星相对 3 星，±2 分（5 星 +4，1 星 -4）</span></li>
          <li><b>举报成立</b><span>被举报用户 -10 分</span></li>
          <li><b>取消订单</b><span>不扣信用分，但会计入取消记录</span></li>
        </ul>
        <div class="credit-levels">
          <el-tag type="success" effect="light">90+ 信用优秀</el-tag>
          <el-tag type="success" effect="plain">75+ 信用良好</el-tag>
          <el-tag type="warning" effect="light">60+ 信用一般</el-tag>
          <el-tag type="danger" effect="light">60 以下 信用较低</el-tag>
        </div>
      </section>
    </div>

    <section class="panel credit-log-panel">
      <div class="section-heading-row">
        <div>
          <span class="section-kicker">HISTORY</span>
          <h2>信用记录</h2>
        </div>
        <span class="table-count">最近 {{ logs.length }} 条变动</span>
      </div>

      <div v-loading="loading">
        <el-empty
          v-if="!loading && !logs.length"
          description="还没有信用变动记录，完成第一笔订单后就会出现在这里"
          :image-size="90"
        />
        <div v-else class="credit-log-list">
          <article v-for="log in logs" :key="log.id" class="credit-log-item">
            <div class="credit-log-dot" :class="{ 'is-positive': log.delta > 0, 'is-negative': log.delta < 0 }"></div>
            <div class="credit-log-copy">
              <div class="credit-log-head">
                <strong>{{ log.reason }}</strong>
                <el-tag size="small" effect="plain">{{ logCategoryLabel(log.category) }}</el-tag>
              </div>
              <span>{{ formatDateTime(log.created_at) }}</span>
            </div>
            <div class="credit-log-score" :class="{ 'is-positive': log.delta > 0, 'is-negative': log.delta < 0 }">
              <strong>{{ formatDelta(log.delta) }}</strong>
              <span>当前 {{ log.score_after }} 分</span>
            </div>
          </article>
        </div>
      </div>
    </section>
  </section>
</template>
