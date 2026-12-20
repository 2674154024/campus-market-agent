<script setup>
import { computed } from 'vue'

const props = defineProps({
  result: { type: Object, required: true },
})

const RISK_LABELS = { low: '低风险', medium: '中风险', high: '高风险' }
const RISK_TYPES = { low: 'success', medium: 'warning', high: 'danger' }

const riskType = computed(() => RISK_TYPES[props.result.risk_level] || 'info')
const targetLine = computed(() => {
  if (!props.result.target) {
    return '仅文本内容'
  }
  const prefix = props.result.target.kind === 'item' ? '商品' : '求购'
  return `${prefix}《${props.result.target.title}》`
})

function pointRiskType(level) {
  return RISK_TYPES[level] || 'info'
}

function pointRiskLabel(level) {
  return RISK_LABELS[level] || level
}
</script>

<template>
  <div class="assistant-result-block">
    <header class="assistant-result-head">
      <div>
        <span class="section-kicker">RISK CHECK</span>
        <h2>风险审核</h2>
        <p class="assistant-target-line">{{ targetLine }}</p>
      </div>
      <div class="assistant-risk-box" :class="result.risk_level">
        <span>风险等级</span>
        <strong>{{ result.risk_label }}</strong>
      </div>
    </header>

    <div class="assistant-tag-row">
      <el-tag :type="riskType" effect="light">{{ result.risk_label }}</el-tag>
      <el-tag :type="result.llm_used ? 'success' : 'info'" effect="plain">
        {{ result.llm_used ? '大模型辅助' : '规则识别' }}
      </el-tag>
      <el-tag v-if="result.requires_admin_review" type="danger" effect="light">
        需人工复核
      </el-tag>
    </div>

    <p class="assistant-summary">{{ result.summary }}</p>

    <ul v-if="result.warnings?.length" class="assistant-warning-list">
      <li v-for="warning in result.warnings" :key="warning">{{ warning }}</li>
    </ul>

    <div v-if="result.requires_admin_review" class="assistant-review-note">
      <el-icon><WarningFilled /></el-icon>
      <span>
        {{ result.review_id
          ? `该记录已提交人工复核（编号 #${result.review_id}），请暂停交易并等待处理。`
          : '该结果建议人工复核，请暂停交易并联系平台管理员。' }}
      </span>
    </div>

    <section v-if="result.points?.length" class="assistant-subsection">
      <h3>风险点与处理建议</h3>
      <div class="assistant-risk-list">
        <article
          v-for="point in result.points"
          :key="point.code"
          class="assistant-risk-point"
        >
          <div class="assistant-risk-point-head">
            <strong>{{ point.label }}</strong>
            <el-tag :type="pointRiskType(point.level)" size="small" effect="light">
              {{ pointRiskLabel(point.level) }}
            </el-tag>
          </div>
          <p>{{ point.detail }}</p>
          <p class="assistant-risk-advice">建议：{{ point.advice }}</p>
        </article>
      </div>
    </section>

    <p v-else class="assistant-empty-note">
      当前文本未检出明显的规则风险信号，但仍请保持交易警惕。
    </p>
  </div>
</template>
