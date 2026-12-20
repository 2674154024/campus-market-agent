<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import { getDemand, listMyDemands } from '@/api/demands'
import { getItem, listMyItems } from '@/api/items'
import {
  answerQuestion,
  assessRisk,
  buildBrief,
  evaluatePrice,
  generateCommunication,
  getAssistantGuide,
  getAssistantStatus,
} from '@/api/assistant'
import AgentTeamPanel from '@/components/AgentTeamPanel.vue'
import AgentTracePanel from '@/components/AgentTracePanel.vue'
import BriefResultCard from '@/components/assistant/BriefResultCard.vue'
import CommunicationResultCard from '@/components/assistant/CommunicationResultCard.vue'
import GuideResultCard from '@/components/assistant/GuideResultCard.vue'
import PriceResultCard from '@/components/assistant/PriceResultCard.vue'
import QaResultCard from '@/components/assistant/QaResultCard.vue'
import RiskResultCard from '@/components/assistant/RiskResultCard.vue'

const route = useRoute()

const MODE_META = {
  price: {
    label: '价格参考',
    kicker: 'PRICE CHECK',
    title: '这笔交易的价格合理吗？',
    note: '同分类样本 + 成色、使用时长与规格',
    action: '评估价格',
    actionNote: '基于同分类在售样本估算，不构成交易承诺',
    placeholderTitle: '先选择一个商品或求购需求',
    placeholder: '系统会结合同分类在售样本和商品特征，给出参考区间、中位价、置信度与影响因素。',
  },
  communication: {
    label: '沟通话术',
    kicker: 'COMMUNICATION',
    title: '这句话该怎么说？',
    note: '不同语气的话术 + 发送前检查',
    action: '生成沟通话术',
    actionNote: '话术只是建议，发送前请结合实际情况修改',
    placeholderTitle: '选择标的，准备一次沟通',
    placeholder: '可以按初次询价、议价、约定见面等场景，生成友好、简洁或坚定三种风格的话术。',
  },
  risk: {
    label: '风险审核',
    kicker: 'RISK CHECK',
    title: '这笔交易安全吗？',
    note: '规则识别 + 可选大模型复核',
    action: '审核风险',
    actionNote: '高风险记录会自动提交管理员复核',
    placeholderTitle: '输入聊天文本开始检查',
    placeholder: '也可先选择一个商品或求购需求；系统会检查站外引导、提前转账、定金等风险信号。',
  },
  qa: {
    label: '知识问答',
    kicker: 'KNOWLEDGE QA',
    title: '有交易规则问题？',
    note: '知识库检索 + 回答来源',
    action: '提交问题',
    actionNote: '回答只基于知识库，可核对来源片段',
    placeholderTitle: '输入你的交易问题',
    placeholder: '例如：遇到要求先付定金怎么办？平台外交易有哪些风险？',
  },
  guide: {
    label: '交易指南',
    kicker: 'TRADE GUIDE',
    title: '按步骤完成一次交易',
    note: '买家 / 卖家各 5 步',
    action: '加载交易指南',
    actionNote: '',
    placeholderTitle: '正在准备交易指南',
    placeholder: '',
  },
  brief: {
    label: '交易简报',
    kicker: 'TRADE BRIEF',
    title: '交易前的一页简报',
    note: '价格 + 话术 + 风险一次汇总',
    action: '生成交易简报',
    actionNote: '价格、沟通与风险一次汇总，适合交易前快速确认',
    placeholderTitle: '选择标的生成交易简报',
    placeholder: '系统会同时给出价格区间、三种沟通话术和风险提示。',
  },
}

const MODE_OPTIONS = Object.entries(MODE_META).map(([value, item]) => ({
  value,
  label: item.label,
}))

const SCENARIO_OPTIONS = [
  { value: 'inquiry', label: '初次询价' },
  { value: 'bargain', label: '议价沟通' },
  { value: 'meetup', label: '约定见面' },
  { value: 'followup', label: '交易跟进' },
]

function modeFromQuery(value) {
  return typeof value === 'string'
    && Object.prototype.hasOwnProperty.call(MODE_META, value)
    ? value
    : null
}

const initialMode = modeFromQuery(route.query.mode) || 'price'
const mode = ref(initialMode)
const status = ref(null)
const statusLoading = ref(true)
const targetsLoading = ref(true)
const myItems = ref([])
const myDemands = ref([])
const extraTarget = ref(null)
const targetKey = ref('none')
const usageMonths = ref(null)
const scenario = ref('bargain')
const context = ref('')
const riskText = ref('')
const question = ref('')
const guideRole = ref('buyer')
const result = ref(null)
const resultMode = ref(initialMode)
const loading = ref(false)

const meta = computed(() => MODE_META[mode.value])
const requiresTarget = computed(() => (
  ['price', 'communication', 'brief'].includes(mode.value)
))
const optionalTarget = computed(() => ['risk', 'qa'].includes(mode.value))
const currentProviderKey = computed(() => status.value?.llm?.provider || '')
const providerPairs = computed(() => Object.entries(status.value?.providers || {}))
const available = computed(() => Boolean(status.value?.llm?.available))
const providerName = computed(() => (
  status.value?.llm?.label || status.value?.llm?.provider || '大模型'
))
const embeddingLabel = computed(() => ({
  bge: '本地 BGE',
  hash: '哈希降级',
}[status.value?.embedding_provider] || status.value?.embedding_provider || '—'))
const vectorLabel = computed(() => ({
  chroma: 'ChromaDB',
  memory: '内存检索',
}[status.value?.vector_engine] || status.value?.vector_engine || '—'))

const targetGroups = computed(() => {
  const groups = []
  const extra = extraTarget.value
  if (extra) {
    groups.push({
      label: '当前关联',
      options: [{
        value: `${extra.kind}-${extra.id}`,
        label: targetOptionLabel(extra, extra.kind),
      }],
    })
  }

  const itemOptions = myItems.value
    .filter((item) => !(extra?.kind === 'item' && extra.id === item.id))
    .map((item) => ({
      value: `item-${item.id}`,
      label: targetOptionLabel(item, 'item'),
    }))
  if (itemOptions.length) {
    groups.push({ label: '我的商品', options: itemOptions })
  }

  const demandOptions = myDemands.value
    .filter((demand) => !(extra?.kind === 'demand' && extra.id === demand.id))
    .map((demand) => ({
      value: `demand-${demand.id}`,
      label: targetOptionLabel(demand, 'demand'),
    }))
  if (demandOptions.length) {
    groups.push({ label: '我的求购', options: demandOptions })
  }
  return groups
})
const hasAnyTarget = computed(() => targetGroups.value.some((group) => group.options.length > 0))

function positiveId(value) {
  const id = Number(value)
  return Number.isInteger(id) && id > 0 ? id : null
}

function targetOptionLabel(target, kind) {
  const suffix = kind === 'item'
    ? (target.status === 'active' ? '' : '（已下架）')
    : (target.status === 'open' ? '' : '（已关闭）')
  return `${target.title}${suffix}`
}

function defaultTargetKey() {
  const item = myItems.value.find((entry) => entry.status === 'active') || myItems.value[0]
  if (item) {
    return `item-${item.id}`
  }
  const demand = myDemands.value.find((entry) => entry.status === 'open') || myDemands.value[0]
  return demand ? `demand-${demand.id}` : 'none'
}

function targetFields() {
  if (targetKey.value === 'none') {
    return {}
  }
  const [kind, rawId] = targetKey.value.split('-')
  const id = Number(rawId)
  if (!Number.isInteger(id) || id <= 0) {
    return {}
  }
  return kind === 'item' ? { item_id: id } : { demand_id: id }
}

function hasTarget(fields) {
  return Boolean(fields.item_id || fields.demand_id)
}

function optionalText(value) {
  const text = value.trim()
  return text || null
}

function usageValue() {
  if (usageMonths.value === null || usageMonths.value === undefined || usageMonths.value === '') {
    return null
  }
  const value = Number(usageMonths.value)
  return Number.isFinite(value) ? value : null
}

function providerChipText(item, key) {
  if (key === currentProviderKey.value) {
    return item.available ? '当前可用' : '当前未配置'
  }
  return item.available ? '已配置' : '待配置'
}

function providerTooltip(item) {
  const parts = [`${item.label} · ${item.model || '未设置模型'}`]
  if (item.base_url) {
    parts.push(item.base_url)
  }
  if (item.reason) {
    parts.push(item.reason)
  }
  return parts.join(' · ')
}

async function loadStatus() {
  statusLoading.value = true
  try {
    status.value = await getAssistantStatus()
  } catch {
    status.value = null
  } finally {
    statusLoading.value = false
  }
}

async function loadTargets() {
  targetsLoading.value = true
  const [itemsResult, demandsResult] = await Promise.allSettled([
    listMyItems({ page: 1, page_size: 50 }),
    listMyDemands({ page: 1, page_size: 50 }),
  ])
  if (itemsResult.status === 'fulfilled') {
    myItems.value = itemsResult.value.items || []
  }
  if (demandsResult.status === 'fulfilled') {
    myDemands.value = demandsResult.value.items || []
  }
  targetsLoading.value = false
}

async function loadQueryTarget() {
  const itemId = positiveId(route.query.item)
  const demandId = positiveId(route.query.demand)

  if (itemId) {
    try {
      const item = await getItem(itemId)
      extraTarget.value = { ...item, kind: 'item' }
      targetKey.value = `item-${item.id}`
      return true
    } catch {
      return false
    }
  }
  if (demandId) {
    try {
      const demand = await getDemand(demandId)
      extraTarget.value = { ...demand, kind: 'demand' }
      targetKey.value = `demand-${demand.id}`
      return true
    } catch {
      return false
    }
  }
  return false
}

async function execute() {
  if (loading.value) {
    return
  }

  const currentMode = mode.value
  const target = targetFields()
  let payload = null

  if (currentMode === 'price') {
    if (!hasTarget(target)) {
      ElMessage.warning('请先选择要评估的商品或求购需求')
      return
    }
    payload = { ...target, usage_months: usageValue() }
  } else if (currentMode === 'communication') {
    if (!hasTarget(target)) {
      ElMessage.warning('请先选择要沟通的商品或求购需求')
      return
    }
    payload = {
      ...target,
      scenario: scenario.value,
      context: optionalText(context.value),
    }
  } else if (currentMode === 'risk') {
    if (!hasTarget(target) && !riskText.value.trim()) {
      ElMessage.warning('请填写交易文本，或选择一个商品/求购需求')
      return
    }
    payload = { ...target, text: riskText.value.trim() }
  } else if (currentMode === 'qa') {
    if (question.value.trim().length < 2) {
      ElMessage.warning('请输入至少 2 个字的交易问题')
      return
    }
    payload = { question: question.value.trim(), ...target }
  } else if (currentMode === 'brief') {
    if (!hasTarget(target)) {
      ElMessage.warning('请先选择要生成简报的商品或求购需求')
      return
    }
    payload = {
      ...target,
      scenario: scenario.value,
      usage_months: usageValue(),
      context: optionalText(context.value),
    }
  }

  loading.value = true
  result.value = null
  resultMode.value = currentMode

  try {
    let data
    if (currentMode === 'price') {
      data = await evaluatePrice(payload)
    } else if (currentMode === 'communication') {
      data = await generateCommunication(payload)
    } else if (currentMode === 'risk') {
      data = await assessRisk(payload)
    } else if (currentMode === 'qa') {
      data = await answerQuestion(payload)
    } else if (currentMode === 'brief') {
      data = await buildBrief(payload)
    } else {
      data = await getAssistantGuide(guideRole.value)
    }
    result.value = data
  } catch {
    result.value = null
  } finally {
    loading.value = false
  }
}

function handleModeChange(nextMode) {
  result.value = null
  resultMode.value = nextMode
  if (requiresTarget.value && targetKey.value === 'none') {
    targetKey.value = defaultTargetKey()
  }
  if (nextMode === 'guide') {
    execute()
  }
}

function handleGuideRoleChange() {
  if (mode.value === 'guide') {
    execute()
  }
}

function applyMode(nextMode) {
  mode.value = nextMode
  resultMode.value = nextMode
  result.value = null
  if (requiresTarget.value && targetKey.value === 'none') {
    targetKey.value = defaultTargetKey()
  }
}

watch(targetKey, () => {
  if (mode.value !== 'guide') {
    result.value = null
  }
})

watch(
  () => route.query.mode,
  (value) => {
    const nextMode = modeFromQuery(value)
    if (!nextMode || nextMode === mode.value) {
      return
    }
    applyMode(nextMode)
    if (nextMode === 'guide') {
      execute()
    }
  },
)

onMounted(async () => {
  await Promise.all([loadStatus(), loadTargets()])
  const hasQueryTarget = await loadQueryTarget()
  const queryMode = modeFromQuery(route.query.mode)

  if (queryMode || hasQueryTarget) {
    applyMode(queryMode || 'price')
  }
  if (requiresTarget.value && targetKey.value === 'none') {
    targetKey.value = defaultTargetKey()
  }

  if ((hasQueryTarget && targetKey.value !== 'none') || queryMode === 'guide') {
    await execute()
  }
})
</script>

<template>
  <section class="page-shell assistant-page">
    <div class="page-heading">
      <span class="eyebrow">TRADE ASSISTANT</span>
      <h1>交易助手</h1>
      <p>把价格、沟通和风险放在一起看，让每一次校园交易更从容。</p>
    </div>

    <section v-loading="statusLoading" class="assistant-status panel">
      <div class="assistant-status-main">
        <span class="assistant-status-dot" :class="{ ready: available }"></span>
        <div class="assistant-status-copy">
          <span class="section-kicker">MODEL STATUS</span>
          <strong>
            {{ status ? `${providerName} · ${status.llm.model}` : '正在读取模型状态' }}
          </strong>
          <p v-if="status">
            {{ available
              ? '当前模型接口已配置；生成失败时会自动降级为规则结果。'
              : '当前模型接口未配置，交易助手将使用规则结果。' }}
          </p>
        </div>
        <div class="assistant-status-facts">
          <span class="assistant-status-chip">知识库 {{ status?.knowledge_chunks ?? 0 }} 段</span>
          <span class="assistant-status-chip">{{ embeddingLabel }}</span>
          <span class="assistant-status-chip">{{ vectorLabel }}</span>
        </div>
      </div>

      <div v-if="providerPairs.length" class="assistant-provider-row">
        <span class="assistant-provider-label">双模型接口</span>
        <el-tooltip
          v-for="[key, item] in providerPairs"
          :key="key"
          :content="providerTooltip(item)"
          placement="bottom"
        >
          <span
            class="assistant-provider-chip"
            :class="{
              current: key === currentProviderKey,
              configured: item.available,
            }"
          >
            <i></i>{{ item.label }}<em>{{ providerChipText(item, key) }}</em>
          </span>
        </el-tooltip>
        <span class="assistant-provider-note">
          DeepSeek 云端与本地模型可在服务端配置中切换；本地模式需启动对应模型服务
        </span>
      </div>
    </section>

    <el-alert
      v-if="status && !available"
      class="assistant-alert"
      type="warning"
      :closable="false"
      show-icon
      title="当前大模型接口未配置，交易助手会使用规则模式提供结果。"
    />

    <AgentTeamPanel
      v-if="status?.agents?.length"
      :agents="status.agents"
      compact
      class="assistant-agent-team"
    />

    <div class="assistant-mode-bar">
      <el-radio-group
        v-model="mode"
        class="status-tabs assistant-mode-tabs"
        :disabled="loading"
        @change="handleModeChange"
      >
        <el-radio-button
          v-for="option in MODE_OPTIONS"
          :key="option.value"
          :value="option.value"
        >
          {{ option.label }}
        </el-radio-button>
      </el-radio-group>
      <span class="assistant-mode-note">{{ meta.note }}</span>
    </div>

    <section class="assistant-console panel">
      <div class="assistant-console-head">
        <div>
          <span class="section-kicker">{{ meta.kicker }}</span>
          <h2>{{ meta.title }}</h2>
        </div>
        <span class="assistant-console-note">{{ meta.actionNote }}</span>
      </div>

      <div class="assistant-form-grid">
        <template v-if="mode === 'guide'">
          <div class="assistant-field assistant-field-full">
            <div class="assistant-field-head">
              <span class="assistant-field-label">我的角色</span>
              <em>按角色查看对应的操作步骤</em>
            </div>
            <el-radio-group
              v-model="guideRole"
              class="status-tabs"
              :disabled="loading"
              @change="handleGuideRoleChange"
            >
              <el-radio-button value="buyer">我是买家</el-radio-button>
              <el-radio-button value="seller">我是卖家</el-radio-button>
            </el-radio-group>
          </div>
        </template>

        <template v-else>
          <div class="assistant-field assistant-field-full">
            <div class="assistant-field-head">
              <span class="assistant-field-label">关联标的</span>
              <em v-if="optionalTarget">可选，不选则只分析下方文本</em>
              <em v-else>选择我的商品或求购需求</em>
            </div>
            <el-select
              v-model="targetKey"
              filterable
              :loading="targetsLoading"
              :disabled="loading || targetsLoading"
              :placeholder="optionalTarget ? '可选：关联一个商品或求购需求' : '请选择商品或求购需求'"
              class="full-width"
            >
              <el-option
                v-if="optionalTarget"
                label="不关联标的（仅使用文本）"
                value="none"
              />
              <el-option-group
                v-for="group in targetGroups"
                :key="group.label"
                :label="group.label"
              >
                <el-option
                  v-for="option in group.options"
                  :key="option.value"
                  :label="option.label"
                  :value="option.value"
                />
              </el-option-group>
            </el-select>
            <div
              v-if="requiresTarget && !hasAnyTarget && !targetsLoading"
              class="assistant-inline-empty"
            >
              <span>还没有可关联的商品或求购需求。</span>
              <RouterLink to="/items/new">发布闲置</RouterLink>
              <RouterLink to="/demands/new">发布求购</RouterLink>
            </div>
          </div>

          <template v-if="mode === 'price'">
            <div class="assistant-field">
              <div class="assistant-field-head">
                <span class="assistant-field-label">使用时长（月）</span>
                <em>可选</em>
              </div>
              <el-input-number
                v-model="usageMonths"
                :min="0"
                :max="600"
                :controls="false"
                :value-on-clear="null"
                :disabled="loading"
                placeholder="例如 6"
                class="full-width"
              />
              <span class="assistant-field-hint">
                成色相同的情况下，使用越久，参考价通常越低。
              </span>
            </div>
          </template>

          <template v-else-if="mode === 'communication'">
            <div class="assistant-field">
              <div class="assistant-field-head">
                <span class="assistant-field-label">沟通场景</span>
              </div>
              <el-select v-model="scenario" :disabled="loading" class="full-width">
                <el-option
                  v-for="option in SCENARIO_OPTIONS"
                  :key="option.value"
                  :label="option.label"
                  :value="option.value"
                />
              </el-select>
            </div>
            <div class="assistant-field assistant-field-full">
              <div class="assistant-field-head">
                <span class="assistant-field-label">补充背景</span>
                <em>可选</em>
              </div>
              <el-input
                v-model="context"
                type="textarea"
                :rows="3"
                maxlength="1000"
                show-word-limit
                :disabled="loading"
                placeholder="例如：预算 1500 元，想约今天下午在东区图书馆验货。"
              />
            </div>
          </template>

          <template v-else-if="mode === 'risk'">
            <div class="assistant-field assistant-field-full">
              <div class="assistant-field-head">
                <span class="assistant-field-label">交易文本</span>
                <em>选填；未关联标的时必填</em>
              </div>
              <el-input
                v-model="riskText"
                type="textarea"
                :rows="4"
                maxlength="4000"
                show-word-limit
                :disabled="loading"
                placeholder="粘贴对方发来的聊天内容或交易描述，例如：先付定金，加微信聊。"
              />
            </div>
          </template>

          <template v-else-if="mode === 'qa'">
            <div class="assistant-field assistant-field-full">
              <div class="assistant-field-head">
                <span class="assistant-field-label">你的问题</span>
                <em>只基于校园交易知识库回答</em>
              </div>
              <el-input
                v-model="question"
                type="textarea"
                :rows="3"
                maxlength="1000"
                show-word-limit
                :disabled="loading"
                placeholder="例如：遇到要求先付定金怎么办？"
              />
            </div>
          </template>

          <template v-else-if="mode === 'brief'">
            <div class="assistant-field">
              <div class="assistant-field-head">
                <span class="assistant-field-label">沟通场景</span>
              </div>
              <el-select v-model="scenario" :disabled="loading" class="full-width">
                <el-option
                  v-for="option in SCENARIO_OPTIONS"
                  :key="option.value"
                  :label="option.label"
                  :value="option.value"
                />
              </el-select>
            </div>
            <div class="assistant-field">
              <div class="assistant-field-head">
                <span class="assistant-field-label">使用时长（月）</span>
                <em>可选</em>
              </div>
              <el-input-number
                v-model="usageMonths"
                :min="0"
                :max="600"
                :controls="false"
                :value-on-clear="null"
                :disabled="loading"
                placeholder="例如 6"
                class="full-width"
              />
            </div>
            <div class="assistant-field assistant-field-full">
              <div class="assistant-field-head">
                <span class="assistant-field-label">补充背景</span>
                <em>可选</em>
              </div>
              <el-input
                v-model="context"
                type="textarea"
                :rows="3"
                maxlength="1000"
                show-word-limit
                :disabled="loading"
                placeholder="例如：想先确认成色和配件，再约时间验货。"
              />
            </div>
          </template>
        </template>
      </div>

      <div class="assistant-form-actions">
        <span class="assistant-action-note">{{ meta.actionNote }}</span>
        <el-button
          type="primary"
          size="large"
          :loading="loading"
          @click="execute"
        >
          <el-icon v-if="!loading"><MagicStick /></el-icon>
          {{ meta.action }}
        </el-button>
      </div>
    </section>

    <div v-loading="loading" class="assistant-result-area">
      <template v-if="result">
        <div class="assistant-result panel">
          <PriceResultCard v-if="resultMode === 'price'" :result="result" />
          <CommunicationResultCard
            v-else-if="resultMode === 'communication'"
            :result="result"
          />
          <RiskResultCard v-else-if="resultMode === 'risk'" :result="result" />
          <QaResultCard v-else-if="resultMode === 'qa'" :result="result" />
          <GuideResultCard v-else-if="resultMode === 'guide'" :result="result" />
          <BriefResultCard v-else-if="resultMode === 'brief'" :result="result" />
        </div>
        <AgentTracePanel
          v-if="result.agent_trace"
          :trace="result.agent_trace"
          class="assistant-trace"
        />
      </template>
      <div v-else class="assistant-placeholder panel">
        <div class="assistant-placeholder-icon">
          <el-icon><ChatDotRound /></el-icon>
        </div>
        <h2>{{ meta.placeholderTitle }}</h2>
        <p>{{ meta.placeholder }}</p>
      </div>
    </div>

    <p class="assistant-page-note">
      交易助手的所有结果仅供参考，不构成交易承诺；价格与风险审核不能替代当面验货。
    </p>
  </section>
</template>
