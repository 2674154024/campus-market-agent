<script setup>
import { onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { listCategories } from '@/api/items'
import { listDemands } from '@/api/demands'
import { useAuthStore } from '@/stores/auth'
import { mediaUrl } from '@/config/appRuntime'
import {
  CONDITION_OPTIONS,
  DEMAND_SORT_OPTIONS,
  conditionLabel,
  formatBudget,
  formatDate,
} from '@/utils/format'

const router = useRouter()
const auth = useAuthStore()

const categories = ref([])
const demands = ref([])
const loading = ref(false)
const pagination = reactive({
  page: 1,
  page_size: 9,
  total: 0,
  total_pages: 0,
})

const filters = reactive({
  keyword: '',
  category_id: null,
  condition: '',
  min_budget: null,
  max_budget: null,
  location: '',
  sort: 'latest',
})

function buyerName(demand) {
  return demand.buyer?.nickname || demand.buyer?.username || '同学'
}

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
  if (filters.min_budget !== null && filters.min_budget !== undefined) {
    params.min_budget = filters.min_budget
  }
  if (filters.max_budget !== null && filters.max_budget !== undefined) {
    params.max_budget = filters.max_budget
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

async function loadDemands() {
  if (
    filters.min_budget !== null
    && filters.min_budget !== undefined
    && filters.max_budget !== null
    && filters.max_budget !== undefined
    && Number(filters.min_budget) > Number(filters.max_budget)
  ) {
    ElMessage.warning('最低预算不能高于最高预算')
    return
  }

  loading.value = true
  try {
    const data = await listDemands(buildParams())
    demands.value = data.items || []
    Object.assign(pagination, data.pagination)

    if (pagination.total_pages >= 1 && pagination.page > pagination.total_pages) {
      pagination.page = pagination.total_pages
      await loadDemands()
    }
  } catch {
    demands.value = []
  } finally {
    loading.value = false
  }
}

function search() {
  pagination.page = 1
  loadDemands()
}

function selectCategory(categoryId) {
  filters.category_id = categoryId
  search()
}

function resetFilters() {
  filters.keyword = ''
  filters.category_id = null
  filters.condition = ''
  filters.min_budget = null
  filters.max_budget = null
  filters.location = ''
  filters.sort = 'latest'
  search()
}

function handlePageChange(page) {
  pagination.page = page
  loadDemands()
  window.scrollTo({ top: 0, behavior: 'smooth' })
}

function goPublish() {
  if (auth.isAuthenticated) {
    router.push({ name: 'demand-create' })
  } else {
    router.push({ name: 'login', query: { redirect: '/demands/new' } })
  }
}

onMounted(() => {
  loadCategories()
  loadDemands()
})
</script>

<template>
  <section class="page-shell demand-page">
    <div class="page-heading with-action">
      <div>
        <span class="eyebrow">WANTED</span>
        <h1>求购需求</h1>
        <p>看看同学们正在找什么。写下你的需求，让合适的人更快找到你。</p>
      </div>
      <el-button type="primary" round @click="goPublish">
        <el-icon><Plus /></el-icon>
        发布求购
      </el-button>
    </div>

    <div class="demand-search-row">
      <el-input
        v-model="filters.keyword"
        size="large"
        placeholder="搜索需求标题、描述或标签，例如：教材、自行车、耳机"
        clearable
        @keyup.enter="search"
      >
        <template #prefix>
          <el-icon><Search /></el-icon>
        </template>
      </el-input>
      <el-button type="primary" size="large" @click="search">搜索需求</el-button>
    </div>

    <div class="category-chips" aria-label="需求分类">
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

    <div class="section-heading demand-section-heading">
      <div>
        <span class="eyebrow">REQUESTS</span>
        <h2>正在求购</h2>
      </div>
      <span class="result-count">共 {{ pagination.total }} 条求购需求</span>
    </div>

    <div class="filter-panel">
      <div class="filter-grid">
        <div class="filter-item">
          <label>成色要求</label>
          <el-select v-model="filters.condition" placeholder="不限成色" clearable>
            <el-option
              v-for="option in CONDITION_OPTIONS"
              :key="option.value"
              :label="option.label"
              :value="option.value"
            />
          </el-select>
        </div>

        <div class="filter-item">
          <label>预算区间</label>
          <div class="price-range">
            <el-input-number
              v-model="filters.min_budget"
              :min="0"
              :precision="2"
              :controls="false"
              placeholder="最低预算"
            />
            <span>—</span>
            <el-input-number
              v-model="filters.max_budget"
              :min="0"
              :precision="2"
              :controls="false"
              placeholder="最高预算"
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
              v-for="option in DEMAND_SORT_OPTIONS"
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

    <div v-loading="loading" class="items-area demand-list-area">
      <el-empty
        v-if="!loading && demands.length === 0"
        description="暂时没有符合条件的需求，换个关键词或筛选条件试试看。"
      >
        <el-button @click="resetFilters">清空筛选</el-button>
        <el-button type="primary" @click="goPublish">发布求购</el-button>
      </el-empty>

      <div v-else class="demand-grid">
        <article v-for="demand in demands" :key="demand.id" class="demand-card panel">
          <div class="demand-card-top">
            <div class="demand-card-tags">
              <el-tag effect="plain">{{ demand.category?.name || '未分类' }}</el-tag>
              <el-tag v-if="demand.condition" type="warning" effect="light">
                {{ conditionLabel(demand.condition) }}
              </el-tag>
            </div>
            <span class="demand-card-date">{{ formatDate(demand.created_at) }}</span>
          </div>

          <h2>
            <RouterLink :to="{ name: 'demand-detail', params: { id: demand.id } }">
              {{ demand.title }}
            </RouterLink>
          </h2>

          <p class="demand-card-desc">{{ demand.description }}</p>

          <div class="demand-card-budget">{{ formatBudget(demand.budget_min, demand.budget_max) }}</div>

          <div v-if="demand.preferred_brand || demand.specification" class="demand-card-specs">
            <span v-if="demand.preferred_brand">品牌：{{ demand.preferred_brand }}</span>
            <span v-if="demand.specification">规格：{{ demand.specification }}</span>
          </div>

          <div class="demand-card-meta">
            <span>数量 {{ demand.quantity }} 件</span>
            <span v-if="demand.location">{{ demand.location }}</span>
            <span v-if="demand.acceptable_time">{{ demand.acceptable_time }}</span>
          </div>

          <div v-if="demand.tags?.length" class="demand-card-tag-list">
            <span v-for="tag in demand.tags" :key="tag">#{{ tag }}</span>
          </div>

          <div class="demand-card-footer">
            <div class="demand-buyer">
              <el-avatar :size="28" :src="mediaUrl(demand.buyer?.avatar_url) || undefined">
                {{ buyerName(demand).slice(0, 1) }}
              </el-avatar>
              <span>{{ buyerName(demand) }}</span>
            </div>
            <RouterLink
              :to="{ name: 'demand-detail', params: { id: demand.id } }"
              class="demand-card-link"
            >
              查看详情 →
            </RouterLink>
          </div>
        </article>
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
</template>
