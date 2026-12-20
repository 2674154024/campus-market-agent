<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import AgentTracePanel from '@/components/AgentTracePanel.vue'
import { listMyDemands } from '@/api/demands'
import { listMyItems } from '@/api/items'
import { matchDemand, matchItem } from '@/api/matches'
import {
  conditionLabel,
  formatBudget,
  formatPrice,
} from '@/utils/format'

const route = useRoute()
const router = useRouter()

const mode = ref(route.query.item ? 'item' : 'demand')
const myDemands = ref([])
const myItems = ref([])
const demandTotal = ref(0)
const itemTotal = ref(0)
const selectedDemandId = ref(null)
const selectedItemId = ref(null)
const result = ref(null)
const loadingTargets = ref(true)
const matching = ref(false)

const targetOptions = computed(() => {
  const source = mode.value === 'demand' ? myDemands.value : myItems.value
  const list = [...source]
  const matchedTarget = result.value
    ? (mode.value === 'demand' ? result.value.demand : result.value.item)
    : null

  if (
    matchedTarget
    && !list.some((option) => option.id === matchedTarget.id)
  ) {
    list.unshift(matchedTarget)
  }
  return list
})

const selectedId = computed({
  get() {
    return mode.value === 'demand' ? selectedDemandId.value : selectedItemId.value
  },
  set(value) {
    if (mode.value === 'demand') {
      selectedDemandId.value = value
    } else {
      selectedItemId.value = value
    }
    result.value = null
  },
})

const targetTotal = computed(() => {
  const total = mode.value === 'demand' ? demandTotal.value : itemTotal.value
  return Math.max(total, targetOptions.value.length)
})

const matchedTarget = computed(() => {
  if (!result.value) {
    return null
  }
  return mode.value === 'demand' ? result.value.demand : result.value.item
})

const rankingModeLabel = computed(() => (
  result.value?.ranking_mode === 'llm' ? '大模型重排' : '规则评分'
))

const embeddingLabel = computed(() => ({
  bge: '本地 BGE',
  hash: '哈希降级',
}[result.value?.embedding_provider] || result.value?.embedding_provider || '—'))

const vectorEngineLabel = computed(() => ({
  chroma: 'ChromaDB',
  memory: '内存检索',
}[result.value?.vector_engine] || result.value?.vector_engine || '—'))

function positiveId(value) {
  const id = Number(value)
  return Number.isInteger(id) && id > 0 ? id : null
}

function optionLabel(option) {
  if (mode.value === 'demand') {
    return `${option.title}${option.status === 'open' ? '' : '（已关闭）'}`
  }
  return `${option.title}${option.status === 'active' ? '' : '（已下架）'}`
}

function targetTitle(match) {
  const target = mode.value === 'demand' ? match.item : match.demand
  return target?.title || '匹配对象'
}

function targetCategory(match) {
  const target = mode.value === 'demand' ? match.item : match.demand
  return target?.category?.name || '未分类'
}

function targetCondition(match) {
  const target = mode.value === 'demand' ? match.item : match.demand
  return target?.condition
}

function targetDescription(match) {
  const target = mode.value === 'demand' ? match.item : match.demand
  return target?.description || ''
}

function targetPrice(match) {
  if (mode.value === 'demand') {
    return match.item?.price == null
      ? '—'
      : `¥${formatPrice(match.item.price)}`
  }
  return match.demand
    ? formatBudget(match.demand.budget_min, match.demand.budget_max)
    : '—'
}

function ownerText(match) {
  const party = mode.value === 'demand' ? match.item?.seller : match.demand?.buyer
  const name = party?.nickname || party?.username || '同学'
  return `${name} · @${party?.username || '未知'}`
}

function scorePercent(score) {
  const value = Math.round(Number(score))
  return Number.isFinite(value) ? Math.max(0, Math.min(100, value)) : 0
}

function matchDetailRoute(match) {
  if (mode.value === 'demand' && match.item?.id) {
    return { name: 'item-detail', params: { id: match.item.id } }
  }
  if (mode.value === 'item' && match.demand?.id) {
    return { name: 'demand-detail', params: { id: match.demand.id } }
  }
  return { name: 'match-center' }
}

async function loadLists() {
  loadingTargets.value = true
  try {
    const [demandsData, itemsData] = await Promise.all([
      listMyDemands({ page: 1, page_size: 50 }),
      listMyItems({ page: 1, page_size: 50 }),
    ])
    myDemands.value = demandsData.items || []
    myItems.value = itemsData.items || []
    demandTotal.value = demandsData.pagination?.total || 0
    itemTotal.value = itemsData.pagination?.total || 0
  } catch {
    myDemands.value = []
    myItems.value = []
    demandTotal.value = 0
    itemTotal.value = 0
  } finally {
    loadingTargets.value = false
  }
}

async function runMatch(updateQuery = true) {
  const id = selectedId.value
  if (!id) {
    ElMessage.warning(
      mode.value === 'demand' ? '请先选择一条求购需求' : '请先选择一件闲置商品',
    )
    return
  }

  matching.value = true
  result.value = null
  try {
    result.value = mode.value === 'demand'
      ? await matchDemand(id, { limit: 10 })
      : await matchItem(id, { limit: 10 })

    if (updateQuery) {
      const queryKey = mode.value === 'demand' ? 'demand' : 'item'
      await router.replace({
        name: 'match-center',
        query: { [queryKey]: id },
      })
    }
  } catch {
    result.value = null
  } finally {
    matching.value = false
  }
}

function handleModeChange(nextMode) {
  // 先清空旧结果，再切换模式，避免渲染时把旧结果当作新模式的数据。
  result.value = null
  if (nextMode === 'demand') {
    if (!selectedDemandId.value && myDemands.value.length) {
      selectedDemandId.value = myDemands.value[0].id
    }
  } else if (!selectedItemId.value && myItems.value.length) {
    selectedItemId.value = myItems.value[0].id
  }
  mode.value = nextMode
}

function goCreateTarget() {
  router.push({
    name: mode.value === 'demand' ? 'demand-create' : 'item-create',
  })
}

onMounted(async () => {
  await loadLists()

  const demandQuery = positiveId(route.query.demand)
  const itemQuery = positiveId(route.query.item)

  if (demandQuery) {
    mode.value = 'demand'
    selectedDemandId.value = demandQuery
    await runMatch(false)
  } else if (itemQuery) {
    mode.value = 'item'
    selectedItemId.value = itemQuery
    await runMatch(false)
  } else if (mode.value === 'demand') {
    selectedDemandId.value = myDemands.value[0]?.id ?? null
  } else {
    selectedItemId.value = myItems.value[0]?.id ?? null
  }
})
</script>

<template>
  <section class="page-shell match-page">
    <div class="page-heading with-action">
      <div>
        <span class="eyebrow">SMART MATCH</span>
        <h1>智能匹配</h1>
        <p>从你的求购需求或闲置商品出发，看看谁和你的目标最接近。</p>
      </div>
      <el-button type="primary" round @click="goCreateTarget">
        <el-icon><Plus /></el-icon>
        {{ mode === 'demand' ? '发布求购' : '发布闲置' }}
      </el-button>
    </div>

    <div class="match-mode-bar">
      <el-radio-group
        :model-value="mode"
        class="status-tabs match-mode-tabs"
        @change="handleModeChange"
      >
        <el-radio-button value="demand">按需求找商品</el-radio-button>
        <el-radio-button value="item">按商品找需求</el-radio-button>
      </el-radio-group>
      <span class="match-mode-note">
        {{ mode === 'demand'
          ? '从我的求购需求出发，匹配在售商品'
          : '从我的闲置商品出发，匹配正在求购的同学' }}
      </span>
    </div>

    <div v-loading="loadingTargets" class="match-content">
      <div
        v-if="targetOptions.length > 0 || selectedId"
        class="match-console panel"
      >
        <div class="match-console-head">
          <div>
            <span class="section-kicker">MATCH ENGINE</span>
            <h2>{{ mode === 'demand' ? '选择一条求购需求' : '选择一件闲置商品' }}</h2>
          </div>
          <span class="match-total-note">
            共 {{ targetTotal }} 条{{ targetTotal > 50 ? '，显示最近 50 条' : '' }}
          </span>
        </div>

        <div class="match-console-row">
          <el-select
            v-model="selectedId"
            filterable
            placeholder="请选择匹配对象"
            class="match-target-select"
          >
            <el-option
              v-for="option in targetOptions"
              :key="option.id"
              :label="optionLabel(option)"
              :value="option.id"
            />
          </el-select>
          <el-button
            type="primary"
            size="large"
            :loading="matching"
            :disabled="!selectedId || matching"
            @click="runMatch()"
          >
            <el-icon v-if="!matching"><MagicStick /></el-icon>
            {{ matching ? '正在匹配' : '开始匹配' }}
          </el-button>
        </div>

        <p class="match-console-hint">
          匹配会先过滤分类、预算与状态等硬条件，再综合语义相似度、成色、地点、时间等因素排序；
          配置大模型后，会对靠前的结果进行重排并给出理由。匹配由 <strong>供需匹配 Agent</strong> 执行，
          本人发布的候选会被排除，结果下方会展示 Agent 的真实执行步骤。
        </p>
      </div>

      <div
        v-else-if="!loadingTargets"
        class="match-empty panel"
      >
        <el-empty
          :description="mode === 'demand'
            ? '你还没有发布求购需求，发布后就可以让系统帮你找匹配商品。'
            : '你还没有发布闲置商品，发布后就可以从这里寻找正在求购的同学。'"
        >
          <el-button type="primary" @click="goCreateTarget">
            {{ mode === 'demand' ? '去发布求购' : '去发布闲置' }}
          </el-button>
        </el-empty>
      </div>

      <div
        v-if="targetOptions.length > 0 || selectedId"
        v-loading="matching"
        class="match-result-area"
      >
        <template v-if="result">
          <div class="match-result-head">
            <div>
              <span class="section-kicker">RESULTS</span>
              <h2>{{ mode === 'demand' ? '为这条需求找到的商品' : '为这件商品找到的需求' }}</h2>
              <p class="match-result-target">
                匹配对象：{{ matchedTarget?.title }}
              </p>
            </div>
            <div class="match-meta">
              <span>候选 {{ result.total_candidates }}</span>
              <span v-if="result.excluded_self_count">排除本人 {{ result.excluded_self_count }}</span>
              <span>语义召回 {{ result.recall_count }}</span>
              <span>{{ rankingModeLabel }}</span>
              <span>{{ embeddingLabel }}</span>
              <span>{{ vectorEngineLabel }}</span>
            </div>
          </div>

          <div v-if="result.warnings?.length" class="match-alert-stack">
            <el-alert
              v-for="warning in result.warnings"
              :key="warning"
              :title="warning"
              type="warning"
              :closable="false"
              show-icon
            />
          </div>

          <AgentTracePanel v-if="result.agent_trace" :trace="result.agent_trace" compact />

          <div v-if="result.matches?.length" class="match-results">
            <article
              v-for="match in result.matches"
              :key="`${mode}-${match.rank}-${match.item?.id || match.demand?.id}`"
              class="match-card panel"
            >
              <div class="match-card-head">
                <div class="match-rank" aria-hidden="true">
                  <span>TOP</span>
                  <strong>{{ String(match.rank).padStart(2, '0') }}</strong>
                </div>

                <div class="match-card-title">
                  <div class="match-card-tags">
                    <el-tag size="small" effect="plain">
                      {{ targetCategory(match) }}
                    </el-tag>
                    <span class="match-condition">
                      {{ conditionLabel(targetCondition(match)) }}
                    </span>
                  </div>
                  <h3>
                    <RouterLink :to="matchDetailRoute(match)">
                      {{ targetTitle(match) }}
                    </RouterLink>
                  </h3>
                  <div class="match-card-price">
                    <strong>{{ targetPrice(match) }}</strong>
                    <span>{{ mode === 'demand' ? '商品售价' : '求购预算' }}</span>
                  </div>
                </div>

                <div class="match-score">
                  <div class="match-score-number">
                    {{ scorePercent(match.score) }}<small>分</small>
                  </div>
                  <div class="match-score-label">匹配度</div>
                  <el-progress
                    class="match-score-bar"
                    :percentage="scorePercent(match.score)"
                    :show-text="false"
                    :stroke-width="5"
                  />
                  <div class="match-score-note">
                    规则分 {{ Number(match.rule_score).toFixed(1) }}
                  </div>
                </div>
              </div>

              <p class="match-card-desc">
                {{ targetDescription(match) }}
              </p>

              <div class="match-reasons">
                <span
                  v-for="reason in match.reasons"
                  :key="reason"
                  class="match-reason"
                >
                  <el-icon><CircleCheck /></el-icon>
                  {{ reason }}
                </span>
              </div>

              <div v-if="match.warnings?.length" class="match-card-warnings">
                <span v-for="warning in match.warnings" :key="warning">
                  <el-icon><Warning /></el-icon>
                  {{ warning }}
                </span>
              </div>

              <div class="match-card-foot">
                <span class="match-owner">{{ ownerText(match) }}</span>
                <RouterLink :to="matchDetailRoute(match)" class="match-link">
                  查看{{ mode === 'demand' ? '商品' : '需求' }} →
                </RouterLink>
              </div>
            </article>
          </div>

          <div v-else class="match-empty-result panel">
            <el-empty description="暂时没有符合硬性条件的匹配结果，可以完善需求或调整预算后重试。" />
          </div>
        </template>

        <div v-else class="match-placeholder panel">
          <div class="match-placeholder-icon">
            <el-icon><MagicStick /></el-icon>
          </div>
          <h2>开始一次智能匹配</h2>
          <p>
            选择你的{{ mode === 'demand' ? '求购需求' : '闲置商品' }}，
            系统会先按条件过滤候选，再从语义、成色、地点与时间等维度给出解释。
          </p>
        </div>
      </div>
    </div>
  </section>
</template>
