<script setup>
import { computed } from 'vue'

const props = defineProps({
  agents: {
    type: Array,
    default: () => [],
  },
  compact: {
    type: Boolean,
    default: false,
  },
})

const flow = computed(() => props.agents)
</script>

<template>
  <section v-if="agents.length" class="agent-team" :class="{ compact }">
    <div class="agent-team-head">
      <div>
        <span class="eyebrow">MULTI-AGENT TEAM</span>
        <h2>{{ compact ? '协同工作的六个智能体' : '不是一个人，而是一支智能体小队' }}</h2>
        <p>
          需求理解、商品解析、供需匹配、价格评估、沟通辅助与风险审核各有专职。
          每次关键操作都会留下可核对的 Agent 执行轨迹。
        </p>
      </div>
      <div class="agent-team-count">
        <strong>{{ agents.length }}</strong>
        <span>个 Agent 已接入</span>
      </div>
    </div>

    <div v-if="!compact" class="agent-team-flow" aria-label="智能体协作流程">
      <template v-for="(agent, index) in flow" :key="agent.id">
        <span class="agent-flow-step">
          <small>{{ String(index + 1).padStart(2, '0') }}</small>
          <strong>{{ agent.name }}</strong>
        </span>
        <el-icon v-if="index < flow.length - 1" class="agent-flow-arrow">
          <ArrowRight />
        </el-icon>
      </template>
    </div>

    <div class="agent-team-grid">
      <article
        v-for="(agent, index) in agents"
        :key="agent.id"
        class="agent-card"
        :class="{ primary: agent.id === 'supply_demand_matching' }"
      >
        <div class="agent-card-top">
          <span class="agent-card-index">{{ String(index + 1).padStart(2, '0') }}</span>
          <span class="agent-card-stage">{{ agent.stage }}</span>
        </div>
        <h3 class="agent-card-name">{{ agent.name }}</h3>
        <p class="agent-card-role">{{ agent.role }}</p>
        <p v-if="!compact" class="agent-card-desc">{{ agent.description }}</p>
        <div v-if="!compact && agent.tools?.length" class="agent-card-tools">
          <span v-for="tool in agent.tools" :key="tool" class="agent-tool">{{ tool }}</span>
        </div>
        <RouterLink
          v-if="agent.route"
          :to="agent.route"
          class="agent-card-link"
        >
          体验这个智能体
          <el-icon><ArrowRight /></el-icon>
        </RouterLink>
      </article>
    </div>
  </section>
</template>
