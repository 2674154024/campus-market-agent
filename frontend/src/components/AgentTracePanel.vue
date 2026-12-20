<script setup>
import { computed } from 'vue'
import { formatDateTime } from '@/utils/format'

const props = defineProps({
  trace: {
    type: Object,
    default: null,
  },
  compact: {
    type: Boolean,
    default: false,
  },
})

const statusMeta = {
  completed: { label: '完成', type: 'success' },
  fallback: { label: '规则降级', type: 'warning' },
  skipped: { label: '跳过', type: 'info' },
}

const steps = computed(() => props.trace?.steps || [])

function stepMeta(status) {
  return statusMeta[status] || statusMeta.completed
}
</script>

<template>
  <section v-if="trace?.steps?.length" class="agent-trace" :class="{ compact }">
    <div class="agent-trace-head">
      <div>
        <span class="eyebrow">AGENT TRACE</span>
        <h3>{{ trace.workflow }}</h3>
        <p v-if="trace.summary" class="agent-trace-summary">{{ trace.summary }}</p>
      </div>
      <div class="agent-trace-meta">
        <span class="agent-trace-chip">{{ steps.length }} 个执行步骤</span>
        <span v-if="trace.generated_at" class="agent-trace-time">
          {{ formatDateTime(trace.generated_at) }}
        </span>
      </div>
    </div>

    <ol class="agent-trace-steps">
      <li v-for="(step, index) in steps" :key="`${step.agent_id}-${index}`" class="agent-trace-step">
        <div class="agent-trace-dot">{{ index + 1 }}</div>
        <div class="agent-trace-body">
          <div class="agent-trace-line">
            <strong class="agent-trace-agent">{{ step.agent_name }}</strong>
            <span class="agent-trace-action">{{ step.action }}</span>
            <el-tag size="small" :type="stepMeta(step.status).type" effect="light">
              {{ stepMeta(step.status).label }}
            </el-tag>
            <span v-if="step.provider" class="agent-trace-provider">{{ step.provider }}</span>
          </div>
          <p class="agent-trace-detail">{{ step.detail }}</p>
        </div>
      </li>
    </ol>
  </section>
</template>
