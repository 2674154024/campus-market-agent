<script setup>
import { nextTick, onMounted, reactive, ref } from 'vue'
import AgentTeamPanel from '@/components/AgentTeamPanel.vue'
import ItemCard from '@/components/ItemCard.vue'
import { listAgents } from '@/api/agents'
import { listCategories, listItems } from '@/api/items'
import { CONDITION_OPTIONS, SORT_OPTIONS } from '@/utils/format'

const categories = ref([])
const agents = ref([])
const items = ref([])
const loading = ref(false)
const itemsArea = ref(null)
const pagination = reactive({
  page: 1,
  page_size: 12,
  total: 0,
  total_pages: 0,
})

const filters = reactive({
  keyword: '',
  category_id: null,
  condition: '',
  min_price: null,
  max_price: null,
  location: '',
  sort: 'latest',
})

function buildParams() {
  const params = {
    page: pagination.page,
    page_size: pagination.page_size,
    sort: filters.sort,
  }

  const keyword = filters.keyword.trim()
  if (keyword) {
    params.keyword = keyword
  }
  if (filters.category_id) {
    params.category_id = filters.category_id
  }
  if (filters.condition) {
    params.condition = filters.condition
  }
  if (filters.min_price !== null && filters.min_price !== undefined) {
    params.min_price = filters.min_price
  }
  if (filters.max_price !== null && filters.max_price !== undefined) {
    params.max_price = filters.max_price
  }
  const location = filters.location.trim()
  if (location) {
    params.location = location
  }
  return params
}

async function loadCategories() {
  try {
    categories.value = await listCategories()
  } catch {
    categories.value = []
  }
}

async function loadItems() {
  loading.value = true
  try {
    const data = await listItems(buildParams())
    items.value = data.items
    Object.assign(pagination, data.pagination)
  } catch {
    items.value = []
  } finally {
    loading.value = false
  }
}

function scrollToResults() {
  nextTick(() => {
    const area = itemsArea.value
    if (!area) return
    const headerOffset = 96
    const top = area.getBoundingClientRect().top + window.scrollY - headerOffset
    window.scrollTo({ top: Math.max(0, top), behavior: 'smooth' })
  })
}

function search() {
  pagination.page = 1
  scrollToResults()
  loadItems()
}

function selectCategory(categoryId) {
  filters.category_id = categoryId
  search()
}

function resetFilters() {
  filters.keyword = ''
  filters.category_id = null
  filters.condition = ''
  filters.min_price = null
  filters.max_price = null
  filters.location = ''
  filters.sort = 'latest'
  search()
}

function handlePageChange(page) {
  pagination.page = page
  loadItems()
  window.scrollTo({ top: 0, behavior: 'smooth' })
}

function scrollToAgents() {
  const section = document.getElementById('agents')
  if (!section) {
    return
  }
  const top = section.getBoundingClientRect().top + window.scrollY - 96
  window.scrollTo({ top: Math.max(0, top), behavior: 'smooth' })
}

async function loadAgents() {
  try {
    agents.value = await listAgents()
  } catch {
    agents.value = []
  }
}

onMounted(() => {
  loadCategories()
  loadItems()
  loadAgents()
})
</script>

<template>
  <div class="home-page">
    <section class="hero">
      <div class="hero-inner">
        <span class="eyebrow light">CAMPUS MARKET · 校园二手集市</span>
        <h1>让闲置，<br />遇见需要它的人。</h1>
        <p class="hero-desc">
          发布你的闲置好物，或者找到下一件刚好需要的东西。校园里的物品，值得再被使用一次。
        </p>

        <div class="hero-search">
          <el-input
            v-model="filters.keyword"
            size="large"
            placeholder="搜索商品、品牌或关键词，例如：耳机、教材、自行车"
            clearable
            @keyup.enter="search"
          >
            <template #prefix>
              <el-icon><Search /></el-icon>
            </template>
          </el-input>
          <el-button type="primary" size="large" @click="search">搜索</el-button>
        </div>

        <div class="hero-footer">
          <div class="hero-footer-links">
            <RouterLink to="/items/new" class="hero-link">
              有闲置要发布？
              <span>去发布 →</span>
            </RouterLink>
            <RouterLink to="/demands" class="hero-link">
              想找点什么？
              <span>去需求大厅 →</span>
            </RouterLink>
            <button type="button" class="hero-link hero-link-button" @click="scrollToAgents">
              多智能体协作
              <span>看 6 个 Agent →</span>
            </button>
          </div>
          <span class="hero-note">校内信息 · 分类检索 · 图片展示</span>
        </div>
      </div>
    </section>

    <section v-if="agents.length" id="agents" class="page-shell home-agent-section">
      <AgentTeamPanel :agents="agents" />
    </section>

    <section class="browse-section">
      <div class="section-heading">
        <div>
          <span class="eyebrow">BROWSE</span>
          <h2>浏览在售商品</h2>
        </div>
        <span class="result-count">共 {{ pagination.total }} 件在售好物</span>
      </div>

      <div class="category-chips" aria-label="商品分类">
        <button
          type="button"
          class="category-chip"
          :class="{ active: filters.category_id === null }"
          @click="selectCategory(null)"
        >
          全部
        </button>
        <button
          v-for="category in categories"
          :key="category.id"
          type="button"
          class="category-chip"
          :class="{ active: filters.category_id === category.id }"
          @click="selectCategory(category.id)"
        >
          {{ category.name }}
        </button>
      </div>

      <div class="filter-panel">
        <div class="filter-grid">
          <div class="filter-item">
            <label>成色</label>
            <el-select v-model="filters.condition" placeholder="全部成色" clearable>
              <el-option
                v-for="option in CONDITION_OPTIONS"
                :key="option.value"
                :label="option.label"
                :value="option.value"
              />
            </el-select>
          </div>

          <div class="filter-item">
            <label>价格区间</label>
            <div class="price-range">
              <el-input-number
                v-model="filters.min_price"
                :min="0"
                :precision="2"
                :controls="false"
                placeholder="最低价"
              />
              <span>—</span>
              <el-input-number
                v-model="filters.max_price"
                :min="0"
                :precision="2"
                :controls="false"
                placeholder="最高价"
              />
            </div>
          </div>

          <div class="filter-item">
            <label>交易地点</label>
            <el-input
              v-model="filters.location"
              placeholder="例如：东区、图书馆"
              clearable
              @keyup.enter="search"
            />
          </div>

          <div class="filter-item">
            <label>排序</label>
            <el-select v-model="filters.sort">
              <el-option
                v-for="option in SORT_OPTIONS"
                :key="option.value"
                :label="option.label"
                :value="option.value"
              />
            </el-select>
          </div>
        </div>

        <div class="filter-actions">
          <el-button @click="resetFilters">重置筛选</el-button>
          <el-button type="primary" @click="search">应用筛选</el-button>
        </div>
      </div>

      <div ref="itemsArea" v-loading="loading" class="items-area">
        <el-empty
          v-if="!loading && items.length === 0"
          description="暂时没有找到合适的商品，换个关键词或筛选条件试试看。"
        >
          <el-button type="primary" @click="resetFilters">清空筛选</el-button>
        </el-empty>

        <div v-else class="item-grid">
          <ItemCard v-for="item in items" :key="item.id" :item="item" />
        </div>
      </div>

      <div v-if="pagination.total > pagination.page_size" class="pagination-wrap">
        <el-pagination
          background
          layout="prev, pager, next"
          :current-page="pagination.page"
          :page-size="pagination.page_size"
          :total="pagination.total"
          @current-change="handlePageChange"
        />
      </div>
    </section>
  </div>
</template>
