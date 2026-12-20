<script setup>
import { computed, nextTick, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { listCategories } from '@/api/items'
import {
  createDemand,
  getDemand,
  parseDemand,
  updateDemand,
} from '@/api/demands'
import { useAuthStore } from '@/stores/auth'
import AgentTracePanel from '@/components/AgentTracePanel.vue'
import { CONDITION_OPTIONS } from '@/utils/format'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()

const formRef = ref()
const categories = ref([])
const loading = ref(false)
const saving = ref(false)
const parsing = ref(false)
const tagInput = ref('')
const parseText = ref('')
const parseInfo = ref(null)

const FIELD_LABELS = {
  title: '标题',
  category_id: '分类',
  preferred_brand: '品牌偏好',
  specification: '规格型号',
  condition: '成色',
  budget_min: '预算下限',
  budget_max: '预算上限',
  quantity: '数量',
  location: '交易地点',
  acceptable_time: '可交易时间',
  tags: '标签',
}

const isEdit = computed(() => Boolean(route.params.id))
const formStep = computed(() => (isEdit.value ? '01' : '02'))
const asideStep = computed(() => (isEdit.value ? '02' : '03'))

const form = reactive({
  title: '',
  description: '',
  category_id: null,
  preferred_brand: '',
  specification: '',
  condition: '',
  budget_min: null,
  budget_max: null,
  quantity: 1,
  location: '',
  acceptable_time: '',
  tags: [],
  parse_source: 'manual',
  parse_meta: null,
})

const parserLabel = computed(() => {
  if (parseInfo.value?.parser === 'llm') {
    return '大模型解析'
  }
  if (parseInfo.value?.parser === 'rule') {
    return '规则预填'
  }
  return ''
})

const missingLabels = computed(() =>
  (parseInfo.value?.missingFields || []).map((field) => FIELD_LABELS[field] || field),
)

const confidenceEntries = computed(() =>
  Object.entries(parseInfo.value?.confidence || {})
    .filter(([, score]) => Number(score) > 0)
    .map(([field, score]) => ({
      field,
      label: FIELD_LABELS[field] || field,
      percent: Math.round(Math.max(0, Math.min(1, Number(score))) * 100),
    })),
)

function validateBudget(_rule, _value, callback) {
  const min = form.budget_min
  const max = form.budget_max
  if (
    min !== null
    && min !== undefined
    && max !== null
    && max !== undefined
    && Number(min) > Number(max)
  ) {
    callback(new Error('预算下限不能高于预算上限'))
    return
  }
  callback()
}

const rules = {
  title: [
    { required: true, message: '请输入需求标题', trigger: 'blur' },
    { min: 2, max: 100, message: '标题长度为 2-100 个字符', trigger: 'blur' },
  ],
  category_id: [{ required: true, message: '请选择需求分类', trigger: 'change' }],
  description: [
    { required: true, message: '请输入需求描述', trigger: 'blur' },
    { max: 4000, message: '需求描述不能超过 4000 个字符', trigger: 'blur' },
  ],
  budget_min: [{ validator: validateBudget, trigger: 'change' }],
  budget_max: [{ validator: validateBudget, trigger: 'change' }],
}

function resetForm() {
  Object.assign(form, {
    title: '',
    description: '',
    category_id: null,
    preferred_brand: '',
    specification: '',
    condition: '',
    budget_min: null,
    budget_max: null,
    quantity: 1,
    location: '',
    acceptable_time: '',
    tags: [],
    parse_source: 'manual',
    parse_meta: null,
  })
  tagInput.value = ''
  parseText.value = ''
  parseInfo.value = null
}

async function loadDemand() {
  loading.value = true
  try {
    const demand = await getDemand(route.params.id)
    if (!auth.isAdmin && auth.user?.id !== demand.buyer?.id) {
      ElMessage.warning('只能编辑自己发布的需求')
      await router.replace({ name: 'demand-detail', params: { id: demand.id } })
      return
    }
    Object.assign(form, {
      title: demand.title,
      description: demand.description,
      category_id: demand.category?.id ?? null,
      preferred_brand: demand.preferred_brand || '',
      specification: demand.specification || '',
      condition: demand.condition || '',
      budget_min: demand.budget_min === null || demand.budget_min === undefined
        ? null
        : Number(demand.budget_min),
      budget_max: demand.budget_max === null || demand.budget_max === undefined
        ? null
        : Number(demand.budget_max),
      quantity: demand.quantity,
      location: demand.location || '',
      acceptable_time: demand.acceptable_time || '',
      tags: [...(demand.tags || [])],
      parse_source: demand.parse_source || 'manual',
      parse_meta: demand.parse_meta || null,
    })
  } catch {
    await router.replace({ name: 'demand-list' })
  } finally {
    loading.value = false
  }
}

function addTag() {
  const tag = tagInput.value.trim()
  if (!tag) {
    return
  }
  if (tag.length > 20) {
    ElMessage.warning('单个标签不能超过 20 个字符')
    return
  }
  if (form.tags.length >= 10) {
    ElMessage.warning('标签数量不能超过 10 个')
    return
  }
  if (form.tags.includes(tag)) {
    ElMessage.info('这个标签已经添加过了')
    return
  }
  form.tags.push(tag)
  tagInput.value = ''
}

function removeTag(index) {
  form.tags.splice(index, 1)
}

async function handleParse() {
  const text = parseText.value.trim()
  if (text.length < 2) {
    ElMessage.warning('请先输入至少 2 个字符的求购内容')
    return
  }

  parsing.value = true
  try {
    const result = await parseDemand(text)
    const draft = result.draft || {}
    Object.assign(form, {
      title: draft.title || '',
      description: text,
      category_id: draft.category_id ?? null,
      preferred_brand: draft.preferred_brand || '',
      specification: draft.specification || '',
      condition: draft.condition || '',
      budget_min: draft.budget_min === null || draft.budget_min === undefined
        ? null
        : Number(draft.budget_min),
      budget_max: draft.budget_max === null || draft.budget_max === undefined
        ? null
        : Number(draft.budget_max),
      quantity: draft.quantity || 1,
      location: draft.location || '',
      acceptable_time: draft.acceptable_time || '',
      tags: [...(draft.tags || [])],
      parse_source: result.parser || 'rule',
      parse_meta: {
        confidence: result.confidence || {},
        missing_fields: result.missing_fields || [],
        follow_up_questions: result.follow_up_questions || [],
      },
    })
    parseInfo.value = {
      parser: result.parser || 'rule',
      confidence: result.confidence || {},
      missingFields: result.missing_fields || [],
      questions: result.follow_up_questions || [],
      warnings: result.warnings || [],
      trace: result.agent_trace || null,
    }
    await nextTick()
    formRef.value?.clearValidate()
    ElMessage.success('已生成预填内容，请核对后发布')
  } catch {
    // 错误提示由 axios 拦截器统一处理
  } finally {
    parsing.value = false
  }
}

async function submitForm() {
  form.title = form.title.trim()
  form.description = form.description.trim()
  form.preferred_brand = form.preferred_brand.trim()
  form.specification = form.specification.trim()
  form.location = form.location.trim()
  form.acceptable_time = form.acceptable_time.trim()

  try {
    await formRef.value.validate()
  } catch {
    return
  }

  const payload = {
    title: form.title,
    description: form.description,
    category_id: form.category_id,
    preferred_brand: form.preferred_brand || null,
    specification: form.specification || null,
    condition: form.condition || null,
    budget_min: form.budget_min ?? null,
    budget_max: form.budget_max ?? null,
    quantity: form.quantity,
    location: form.location || null,
    acceptable_time: form.acceptable_time || null,
    tags: form.tags,
    parse_source: form.parse_source,
    parse_meta: form.parse_meta,
  }

  saving.value = true
  try {
    const saved = isEdit.value
      ? await updateDemand(route.params.id, payload)
      : await createDemand(payload)
    ElMessage.success(isEdit.value ? '需求已更新' : '求购需求已发布')
    await router.replace({ name: 'demand-detail', params: { id: saved.id } })
  } catch {
    // 错误提示由 axios 拦截器统一处理
  } finally {
    saving.value = false
  }
}

onMounted(async () => {
  try {
    categories.value = await listCategories()
  } catch {
    categories.value = []
  }
  if (isEdit.value) {
    await loadDemand()
  } else {
    resetForm()
  }
})
</script>

<template>
  <section class="form-page demand-form-page">
    <div class="page-heading">
      <span class="eyebrow">{{ isEdit ? 'EDIT REQUEST' : 'WANTED' }}</span>
      <h1>{{ isEdit ? '编辑求购需求' : '发布求购需求' }}</h1>
      <p>
        {{
          isEdit
            ? '修改需求信息后保存，新的信息会立即展示。'
            : '写下你想找的东西，系统会尝试提取结构化字段，再交给你确认。'
        }}
      </p>
    </div>

    <div v-loading="loading" class="form-layout demand-form-layout">
      <div class="demand-form-main">
        <section v-if="!isEdit" class="panel smart-parse-panel">
          <div class="form-section-head">
            <span class="step-number">01</span>
            <div>
              <h2>智能解析需求</h2>
              <p>用自然语言描述想买什么，解析结果只会用于预填，发布前请再核对一次。</p>
            </div>
          </div>

          <el-input
            v-model="parseText"
            type="textarea"
            :rows="4"
            maxlength="4000"
            show-word-limit
            placeholder="例如：想收一台九成新的华为手机，预算 3000 到 4000 元，内存 256G，最好在东区面交，周末下午方便。"
          />

          <div class="parse-actions">
            <span class="parse-hint">解析不可用时会自动使用规则预填，你也可以直接手动填写。</span>
            <el-button
              type="primary"
              :loading="parsing"
              :disabled="parseText.trim().length < 2"
              @click="handleParse"
            >
              <el-icon><MagicStick /></el-icon>
              智能解析
            </el-button>
          </div>

          <div v-if="parseInfo" class="parse-result">
            <div class="parse-result-head">
              <el-tag :type="parseInfo.parser === 'llm' ? 'success' : 'info'" effect="light">
                {{ parserLabel }}
              </el-tag>
              <span>已把可识别的内容预填到下方表单。</span>
            </div>

            <div v-if="parseInfo.warnings.length" class="parse-alerts">
              <el-alert
                v-for="(warning, index) in parseInfo.warnings"
                :key="index"
                :title="warning"
                type="warning"
                :closable="false"
                show-icon
              />
            </div>

            <el-alert
              v-if="missingLabels.length"
              :title="`还需确认：${missingLabels.join('、')}`"
              type="info"
              :closable="false"
              show-icon
            />

            <div v-if="parseInfo.questions.length" class="parse-questions">
              <strong>可以继续补充：</strong>
              <ul>
                <li v-for="question in parseInfo.questions" :key="question">{{ question }}</li>
              </ul>
            </div>

            <div v-if="confidenceEntries.length" class="parse-confidence">
              <strong>字段识别置信度</strong>
              <div class="parse-confidence-list">
                <span
                  v-for="entry in confidenceEntries"
                  :key="entry.field"
                  class="parse-confidence-item"
                >
                  {{ entry.label }} {{ entry.percent }}%
                </span>
              </div>
            </div>
            <AgentTracePanel v-if="parseInfo.trace" :trace="parseInfo.trace" compact />
          </div>
        </section>

        <el-form
          ref="formRef"
          :model="form"
          :rules="rules"
          label-position="top"
          class="item-form panel"
        >
          <div class="form-section-head">
            <span class="step-number">{{ formStep }}</span>
            <div>
              <h2>需求信息</h2>
              <p>带 * 的为必填项；解析生成的内容可以在这里修改。</p>
            </div>
          </div>

          <el-form-item label="需求标题" prop="title">
            <el-input
              v-model="form.title"
              maxlength="100"
              show-word-limit
              placeholder="例如：求购九成新华为手机"
            />
          </el-form-item>

          <el-form-item label="需求分类" prop="category_id">
            <el-select v-model="form.category_id" placeholder="选择分类" class="full-width">
              <el-option
                v-for="category in categories"
                :key="category.id"
                :label="category.name"
                :value="category.id"
              />
            </el-select>
          </el-form-item>

          <el-form-item label="需求描述" prop="description">
            <el-input
              v-model="form.description"
              type="textarea"
              :rows="5"
              maxlength="4000"
              show-word-limit
              placeholder="描述你想找的物品、用途、成色要求、预算和交易方式等"
            />
          </el-form-item>

          <div class="form-grid-2">
            <el-form-item label="品牌偏好（可选）">
              <el-input
                v-model="form.preferred_brand"
                maxlength="50"
                placeholder="例如：华为、苹果"
              />
            </el-form-item>
            <el-form-item label="规格型号（可选）">
              <el-input
                v-model="form.specification"
                maxlength="100"
                placeholder="例如：256G、13 寸"
              />
            </el-form-item>
          </div>

          <div class="form-grid-2">
            <el-form-item label="成色要求（可选）">
              <el-select v-model="form.condition" placeholder="不限成色" clearable class="full-width">
                <el-option
                  v-for="option in CONDITION_OPTIONS"
                  :key="option.value"
                  :label="option.label"
                  :value="option.value"
                />
              </el-select>
            </el-form-item>
            <el-form-item label="数量" prop="quantity">
              <el-input-number
                v-model="form.quantity"
                :min="1"
                :max="99"
                :controls="false"
                class="full-width"
              />
            </el-form-item>
          </div>

          <div class="form-grid-2">
            <el-form-item label="预算下限（元，可选）" prop="budget_min">
              <el-input-number
                v-model="form.budget_min"
                :min="0"
                :precision="2"
                :controls="false"
                placeholder="0.00"
                class="full-width"
              />
            </el-form-item>
            <el-form-item label="预算上限（元，可选）" prop="budget_max">
              <el-input-number
                v-model="form.budget_max"
                :min="0"
                :precision="2"
                :controls="false"
                placeholder="0.00"
                class="full-width"
              />
            </el-form-item>
          </div>

          <div class="form-grid-2">
            <el-form-item label="交易地点（可选）">
              <el-input
                v-model="form.location"
                maxlength="100"
                placeholder="例如：东区宿舍楼下、图书馆"
              />
            </el-form-item>
            <el-form-item label="可交易时间（可选）">
              <el-input
                v-model="form.acceptable_time"
                maxlength="100"
                placeholder="例如：工作日晚上 / 周末下午"
              />
            </el-form-item>
          </div>

          <el-form-item label="标签（可选）">
            <div class="tag-editor">
              <div v-if="form.tags.length" class="tag-list">
                <el-tag
                  v-for="(tag, index) in form.tags"
                  :key="tag"
                  closable
                  @close="removeTag(index)"
                >
                  {{ tag }}
                </el-tag>
              </div>
              <div class="tag-input-row">
                <el-input
                  v-model="tagInput"
                  maxlength="20"
                  placeholder="输入标签后按回车或点击添加"
                  @keyup.enter.prevent="addTag"
                />
                <el-button @click="addTag">添加</el-button>
              </div>
            </div>
          </el-form-item>

          <div class="form-actions">
            <el-button @click="router.back()">取消</el-button>
            <el-button type="primary" :loading="saving" @click="submitForm">
              {{ isEdit ? '保存修改' : '发布求购' }}
            </el-button>
          </div>
        </el-form>
      </div>

      <aside class="form-aside panel demand-form-aside">
        <div class="form-section-head">
          <span class="step-number">{{ asideStep }}</span>
          <div>
            <h2>发布提示</h2>
            <p>把需求写清楚，更容易被合适的人看到。</p>
          </div>
        </div>

        <div class="aside-tip">
          <strong>描述越具体，匹配越准确</strong>
          <p>尽量写清品类、规格、成色要求、预算范围、交易地点和可交易时间。</p>
        </div>
        <div class="aside-tip">
          <strong>解析结果需要你确认</strong>
          <p>智能解析可能漏掉信息，发布前请核对分类、预算和联系方式等内容。</p>
        </div>
        <div class="aside-tip">
          <strong>保护个人信息</strong>
          <p>不要在公开需求中填写银行卡号、密码或完整联系方式，交易请优先选择校内公共场所。</p>
        </div>
      </aside>
    </div>
  </section>
</template>
