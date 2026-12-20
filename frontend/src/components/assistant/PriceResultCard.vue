<script setup>
import { computed } from 'vue'
import { formatPrice } from '@/utils/format'

const props = defineProps({
  result: { type: Object, required: true },
  compact: { type: Boolean, default: false },
})

const confidenceType = computed(() => ({
  high: 'success',
  medium: 'warning',
  low: 'info',
}[props.result.confidence] || 'info'))

const target = computed(() => props.result.target)
const targetKind = computed(() => (target.value?.kind === 'item' ? '商品' : '求购'))
const priceLabel = computed(() => {
  if (!props.result.available) {
    return '暂无区间'
  }
  return `¥${formatPrice(props.result.low)} – ¥${formatPrice(props.result.high)}`
})
const sampleCount = computed(() => props.result.comparables?.length || 0)

function factorSymbol(impact) {
  if (impact === 'up') {
    return '↑'
  }
  if (impact === 'down') {
    return '↓'
  }
  return '•'
}
</script>

<template>
  <div class="assistant-result-block">
    <header class="assistant-result-head">
      <div>
        <span class="section-kicker">PRICE REFERENCE</span>
        <h2>价格参考</h2>
        <p class="assistant-target-line">
          {{ targetKind }}《{{ target.title }}》
          <template v-if="target.category_name"> · {{ target.category_name }}</template>
          <template v-if="target.location"> · {{ target.location }}</template>
        </p>
      </div>
      <div class="assistant-price-box" :class="{ unavailable: !result.available }">
        <span>参考区间</span>
        <strong>{{ priceLabel }}</strong>
        <small v-if="result.available">中位价 ¥{{ formatPrice(result.mid) }}</small>
      </div>
    </header>

    <div class="assistant-tag-row">
      <el-tag :type="confidenceType" effect="light">
        置信度 {{ result.confidence_label }}
      </el-tag>
      <el-tag type="info" effect="plain">同类样本 {{ sampleCount }} 条</el-tag>
      <el-tag :type="result.llm_used ? 'success' : 'info'" effect="plain">
        {{ result.llm_used ? '大模型辅助' : '规则估算' }}
      </el-tag>
    </div>

    <p class="assistant-summary">{{ result.summary }}</p>

    <ul v-if="result.warnings?.length" class="assistant-warning-list">
      <li v-for="warning in result.warnings" :key="warning">{{ warning }}</li>
    </ul>

    <template v-if="!compact">
      <section v-if="result.factors?.length" class="assistant-subsection">
        <h3>价格影响因素</h3>
        <ul class="assistant-factor-list">
          <li v-for="factor in result.factors" :key="factor.label">
            <span class="assistant-factor-symbol" :class="factor.impact">
              {{ factorSymbol(factor.impact) }}
            </span>
            <div>
              <strong>{{ factor.label }}</strong>
              <p>{{ factor.detail }}</p>
            </div>
          </li>
        </ul>
      </section>

      <section v-if="result.comparables?.length" class="assistant-subsection">
        <h3>同类在售样本</h3>
        <div class="assistant-comparable-grid">
          <div
            v-for="comparable in result.comparables"
            :key="comparable.id"
            class="assistant-comparable"
          >
            <strong>¥{{ formatPrice(comparable.price) }}</strong>
            <span>{{ comparable.title }}</span>
            <small>
              {{ comparable.condition_label }}
              <template v-if="comparable.location"> · {{ comparable.location }}</template>
            </small>
          </div>
        </div>
      </section>
    </template>

    <p class="assistant-disclaimer">{{ result.disclaimer }}</p>
  </div>
</template>
