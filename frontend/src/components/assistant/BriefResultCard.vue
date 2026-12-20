<script setup>
import CommunicationResultCard from './CommunicationResultCard.vue'
import PriceResultCard from './PriceResultCard.vue'
import RiskResultCard from './RiskResultCard.vue'

defineProps({
  result: { type: Object, required: true },
})
</script>

<template>
  <div class="assistant-result-block">
    <header class="assistant-result-head">
      <div>
        <span class="section-kicker">TRADE BRIEF</span>
        <h2>交易简报</h2>
        <p class="assistant-target-line">
          {{ result.viewer_role_label }}视角 · 《{{ result.target.title }}》
        </p>
      </div>
      <el-tag type="success" effect="plain">一次生成</el-tag>
    </header>

    <p class="assistant-summary">{{ result.summary }}</p>

    <div class="assistant-brief-sections">
      <PriceResultCard :result="result.price" compact />
      <CommunicationResultCard :result="result.communication" compact />
      <RiskResultCard :result="result.risk" />
    </div>
  </div>
</template>
