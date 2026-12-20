<script setup>
import { computed, nextTick, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import AgentTracePanel from '@/components/AgentTracePanel.vue'
import {
  createItem,
  getItem,
  listCategories,
  parseItem,
  updateItem,
} from '@/api/items'
import { uploadImage } from '@/api/uploads'
import { useAuthStore } from '@/stores/auth'
import { mediaUrl } from '@/config/appRuntime'
import { CONDITION_OPTIONS } from '@/utils/format'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()

const formRef = ref()
const categories = ref([])
const loading = ref(false)
const saving = ref(false)
const uploadingCount = ref(0)
const tagInput = ref('')
const parsing = ref(false)
const parseText = ref('')
const parseInfo = ref(null)

const FIELD_LABELS = {
  title: '商品标题',
  description: '商品描述',
  category_id: '商品分类',
  price: '售价',
  original_price: '原价',
  condition: '成色',
  quantity: '数量',
  brand: '品牌',
  specification: '规格型号',
  location: '交易地点',
  available_time: '可交易时间',
  tags: '标签',
}

const isEdit = computed(() => Boolean(route.params.id))
const uploading = computed(() => uploadingCount.value > 0)
const formStep = computed(() => (isEdit.value ? '01' : '02'))
const supplementStep = computed(() => (isEdit.value ? '02' : '03'))
const asideStep = computed(() => (isEdit.value ? '03' : '04'))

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

const form = reactive({
  title: '',
  description: '',
  category_id: null,
  price: null,
  original_price: null,
  condition: 'good',
  quantity: 1,
  brand: '',
  specification: '',
  location: '',
  available_time: '',
  tags: [],
  image_urls: [],
})

function validatePrice(_rule, value, callback) {
  const amount = Number(value)
  if (value === null || value === undefined || value === '' || !Number.isFinite(amount) || amount <= 0) {
    callback(new Error('请输入大于 0 的价格'))
    return
  }
  callback()
}

function validateOriginalPrice(_rule, value, callback) {
  if (value === null || value === undefined || value === '') {
    callback()
    return
  }
  const amount = Number(value)
  if (!Number.isFinite(amount) || amount <= 0) {
    callback(new Error('原价需大于 0，或留空'))
    return
  }
  callback()
}

const rules = {
  title: [
    { required: true, message: '请输入商品标题', trigger: 'blur' },
    { min: 2, max: 100, message: '标题长度为 2-100 个字符', trigger: 'blur' },
  ],
  category_id: [{ required: true, message: '请选择商品分类', trigger: 'change' }],
  price: [{ validator: validatePrice, trigger: 'change' }],
  original_price: [{ validator: validateOriginalPrice, trigger: 'change' }],
  condition: [{ required: true, message: '请选择成色', trigger: 'change' }],
  description: [
    { required: true, message: '请输入商品描述', trigger: 'blur' },
    { max: 4000, message: '商品描述不能超过 4000 个字符', trigger: 'blur' },
  ],
}

function resetForm() {
  Object.assign(form, {
    title: '',
    description: '',
    category_id: null,
    price: null,
    original_price: null,
    condition: 'good',
    quantity: 1,
    brand: '',
    specification: '',
    location: '',
    available_time: '',
    tags: [],
    image_urls: [],
  })
  tagInput.value = ''
}

async function loadItem() {
  loading.value = true
  try {
    const item = await getItem(route.params.id)
    if (!auth.isAdmin && auth.user?.id !== item.seller?.id) {
      ElMessage.warning('只能编辑自己发布的商品')
      await router.replace({ name: 'item-detail', params: { id: item.id } })
      return
    }
    Object.assign(form, {
      title: item.title,
      description: item.description,
      category_id: item.category?.id ?? null,
      price: Number(item.price),
      original_price: item.original_price === null || item.original_price === undefined
        ? null
        : Number(item.original_price),
      condition: item.condition,
      quantity: item.quantity,
      brand: item.brand || '',
      specification: item.specification || '',
      location: item.location || '',
      available_time: item.available_time || '',
      tags: [...(item.tags || [])],
      image_urls: [...(item.image_urls || [])],
    })
  } catch {
    await router.replace({ name: 'home' })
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

function removeImage(index) {
  form.image_urls.splice(index, 1)
}

async function handleParse() {
  const text = parseText.value.trim()
  if (text.length < 2) {
    ElMessage.warning('请先输入至少 2 个字符的商品描述')
    return
  }

  parsing.value = true
  try {
    const result = await parseItem(text)
    const draft = result.draft || {}
    Object.assign(form, {
      title: draft.title || '',
      description: draft.description || text,
      category_id: draft.category_id ?? null,
      price: draft.price === null || draft.price === undefined ? null : Number(draft.price),
      original_price: draft.original_price === null || draft.original_price === undefined
        ? null
        : Number(draft.original_price),
      condition: draft.condition || 'good',
      quantity: draft.quantity || 1,
      brand: draft.brand || '',
      specification: draft.specification || '',
      location: draft.location || '',
      available_time: draft.available_time || '',
      tags: [...(draft.tags || [])],
    })
    parseInfo.value = {
      parser: result.parser || 'rule',
      confidence: result.confidence || {},
      missingFields: result.missing_fields || [],
      warnings: result.warnings || [],
      trace: result.agent_trace || null,
    }
    await nextTick()
    formRef.value?.clearValidate()
    ElMessage.success('已生成商品预填内容，请核对后发布')
  } catch {
    // 错误提示由 axios 拦截器统一处理
  } finally {
    parsing.value = false
  }
}

async function handleUpload(options) {
  const file = options.file
  const allowedTypes = ['image/jpeg', 'image/png', 'image/webp']

  if (!allowedTypes.includes(file.type)) {
    ElMessage.warning('仅支持 JPG、PNG、WebP 格式的图片')
    options.onError?.(new Error('图片格式不支持'))
    return
  }
  if (file.size > 5 * 1024 * 1024) {
    ElMessage.warning('图片大小不能超过 5 MB')
    options.onError?.(new Error('图片过大'))
    return
  }
  if (form.image_urls.length + uploadingCount.value >= 9) {
    ElMessage.warning('商品图片最多上传 9 张')
    options.onError?.(new Error('图片数量超限'))
    return
  }

  uploadingCount.value += 1
  try {
    const result = await uploadImage(file)
    form.image_urls.push(result.url)
    options.onSuccess?.(result)
    ElMessage.success('图片上传成功')
  } catch (error) {
    options.onError?.(error)
  } finally {
    uploadingCount.value -= 1
  }
}

async function submitForm() {
  form.title = form.title.trim()
  form.description = form.description.trim()
  form.brand = form.brand.trim()
  form.specification = form.specification.trim()
  form.location = form.location.trim()
  form.available_time = form.available_time.trim()

  try {
    await formRef.value.validate()
  } catch {
    return
  }

  const payload = {
    title: form.title,
    description: form.description,
    category_id: form.category_id,
    price: form.price,
    original_price: form.original_price ?? null,
    condition: form.condition,
    quantity: form.quantity,
    brand: form.brand || null,
    specification: form.specification || null,
    location: form.location || null,
    available_time: form.available_time || null,
    tags: form.tags,
    image_urls: form.image_urls,
  }

  saving.value = true
  try {
    const saved = isEdit.value
      ? await updateItem(route.params.id, payload)
      : await createItem(payload)
    ElMessage.success(isEdit.value ? '商品已更新' : '商品发布成功')
    await router.replace({ name: 'item-detail', params: { id: saved.id } })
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
    await loadItem()
  } else {
    resetForm()
  }
})
</script>

<template>
  <section class="form-page">
    <div class="page-heading">
      <span class="eyebrow">{{ isEdit ? 'EDIT ITEM' : 'SELL YOUR IDLE' }}</span>
      <h1>{{ isEdit ? '编辑商品' : '发布闲置' }}</h1>
      <p>
        {{
          isEdit
            ? '修改商品信息后保存，新的信息会立即展示。'
            : '把商品信息描述得越清楚，越容易找到真正需要它的人。'
        }}
      </p>
    </div>

    <div v-loading="loading" class="form-layout">
      <div class="item-form-main">
        <section v-if="!isEdit" class="panel smart-parse-panel">
          <div class="form-section-head">
            <span class="step-number">01</span>
            <div>
              <h2>商品智能解析</h2>
              <p>用自然语言描述你要卖的闲置，解析结果只会用于预填，发布前请再核对一次。</p>
            </div>
          </div>

          <el-input
            v-model="parseText"
            type="textarea"
            :rows="4"
            maxlength="4000"
            show-word-limit
            placeholder="例如：出一台用了半年的红米 K90 手机，12G+256G，九成新，带原装充电器和保护壳，售价 1200 元，东区图书馆面交。"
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
            <h2>基本信息</h2>
            <p>填写商品的核心信息，带 * 的为必填项。</p>
          </div>
        </div>

        <el-form-item label="商品标题" prop="title">
          <el-input
            v-model="form.title"
            maxlength="100"
            show-word-limit
            placeholder="例如：九成新索尼降噪耳机"
          />
        </el-form-item>

        <el-form-item label="商品分类" prop="category_id">
          <el-select v-model="form.category_id" placeholder="选择分类" class="full-width">
            <el-option
              v-for="category in categories"
              :key="category.id"
              :label="category.name"
              :value="category.id"
            />
          </el-select>
        </el-form-item>

        <div class="form-grid-2">
          <el-form-item label="售价（元）" prop="price">
            <el-input-number
              v-model="form.price"
              :min="0.01"
              :precision="2"
              :controls="false"
              placeholder="0.00"
              class="full-width"
            />
          </el-form-item>

          <el-form-item label="原价（元，可选）" prop="original_price">
            <el-input-number
              v-model="form.original_price"
              :min="0.01"
              :precision="2"
              :controls="false"
              placeholder="0.00"
              class="full-width"
            />
          </el-form-item>
        </div>

        <div class="form-grid-2">
          <el-form-item label="成色" prop="condition">
            <el-select v-model="form.condition" class="full-width">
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

        <el-form-item label="商品描述" prop="description">
          <el-input
            v-model="form.description"
            type="textarea"
            :rows="5"
            maxlength="4000"
            show-word-limit
            placeholder="描述商品的使用情况、成色细节、附件和交易要求等"
          />
        </el-form-item>

        <div class="form-section-head second">
          <span class="step-number">{{ supplementStep }}</span>
          <div>
            <h2>补充信息</h2>
            <p>这些信息可以帮助买家更快了解商品。</p>
          </div>
        </div>

        <div class="form-grid-2">
          <el-form-item label="品牌（可选）">
            <el-input v-model="form.brand" maxlength="50" placeholder="例如：索尼、苹果" />
          </el-form-item>
          <el-form-item label="规格型号（可选）">
            <el-input v-model="form.specification" maxlength="100" placeholder="例如：WH-1000XM5" />
          </el-form-item>
        </div>

        <div class="form-grid-2">
          <el-form-item label="交易地点（可选）">
            <el-input v-model="form.location" maxlength="100" placeholder="例如：东区宿舍楼下" />
          </el-form-item>
          <el-form-item label="可交易时间（可选）">
            <el-input
              v-model="form.available_time"
              maxlength="100"
              placeholder="例如：工作日晚上 / 周末"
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
            {{ isEdit ? '保存修改' : '发布商品' }}
          </el-button>
        </div>
        </el-form>
      </div>

      <aside class="form-aside panel">
        <div class="form-section-head">
          <span class="step-number">{{ asideStep }}</span>
          <div>
            <h2>商品图片</h2>
            <p>最多 9 张，JPG / PNG / WebP，单张不超过 5 MB。</p>
          </div>
        </div>

        <div class="image-grid">
          <div v-for="(image, index) in form.image_urls" :key="image" class="image-item">
            <img :src="mediaUrl(image)" alt="商品图片预览" />
            <span v-if="index === 0" class="image-cover-label">封面</span>
            <button
              type="button"
              class="image-remove"
              aria-label="删除图片"
              @click="removeImage(index)"
            >
              <el-icon><Close /></el-icon>
            </button>
          </div>

          <el-upload
            v-if="form.image_urls.length < 9"
            class="image-uploader"
            :show-file-list="false"
            :http-request="handleUpload"
            :disabled="uploading"
            accept="image/jpeg,image/png,image/webp"
            multiple
          >
            <div class="image-upload-box">
              <el-icon v-if="!uploading"><Plus /></el-icon>
              <el-icon v-else class="is-loading"><Loading /></el-icon>
              <span>{{ uploading ? '上传中...' : '上传图片' }}</span>
            </div>
          </el-upload>
        </div>

        <div class="aside-tip">
          <strong>一个小建议</strong>
          <p>清晰的实拍图、诚实的成色描述和明确的交易地点，能减少很多来回沟通。</p>
        </div>
      </aside>
    </div>
  </section>
</template>
