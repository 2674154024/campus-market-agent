<script setup>
import { onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { listCategories } from '@/api/items'
import {
  createCategory,
  deleteCategory,
  listAdminDemands,
  listAdminItems,
  setAdminDemandStatus,
  setAdminItemStatus,
  updateCategory,
} from '@/api/admin'
import { mediaUrl } from '@/config/appRuntime'
import { formatBudget, formatDate, formatPrice } from '@/utils/format'

const activeTab = ref('items')

const categories = ref([])
const categoriesLoading = ref(false)
const categoryDialogVisible = ref(false)
const categorySaving = ref(false)
const categoryForm = reactive({
  id: null,
  name: '',
  description: '',
  sort_order: 0,
})

const items = ref([])
const itemsLoading = ref(false)
const itemBusyId = ref(null)
const itemFilters = reactive({
  keyword: '',
  category_id: '',
  status: '',
})
const itemPagination = reactive({
  page: 1,
  page_size: 10,
  total: 0,
  total_pages: 0,
})

const demands = ref([])
const demandsLoading = ref(false)
const demandBusyId = ref(null)
const demandFilters = reactive({
  keyword: '',
  category_id: '',
  status: '',
})
const demandPagination = reactive({
  page: 1,
  page_size: 10,
  total: 0,
  total_pages: 0,
})

async function loadCategories() {
  categoriesLoading.value = true
  try {
    categories.value = (await listCategories()) || []
  } catch {
    categories.value = []
  } finally {
    categoriesLoading.value = false
  }
}

async function loadItems() {
  itemsLoading.value = true
  try {
    const params = {
      page: itemPagination.page,
      page_size: itemPagination.page_size,
    }
    const keyword = itemFilters.keyword.trim()
    if (keyword) {
      params.keyword = keyword
    }
    if (itemFilters.category_id) {
      params.category_id = itemFilters.category_id
    }
    if (itemFilters.status) {
      params.status = itemFilters.status
    }
    const data = await listAdminItems(params)
    items.value = data.items || []
    Object.assign(itemPagination, data.pagination)
    if (itemPagination.total_pages >= 1 && itemPagination.page > itemPagination.total_pages) {
      itemPagination.page = itemPagination.total_pages
      await loadItems()
    }
  } catch {
    items.value = []
  } finally {
    itemsLoading.value = false
  }
}

async function loadDemands() {
  demandsLoading.value = true
  try {
    const params = {
      page: demandPagination.page,
      page_size: demandPagination.page_size,
    }
    const keyword = demandFilters.keyword.trim()
    if (keyword) {
      params.keyword = keyword
    }
    if (demandFilters.category_id) {
      params.category_id = demandFilters.category_id
    }
    if (demandFilters.status) {
      params.status = demandFilters.status
    }
    const data = await listAdminDemands(params)
    demands.value = data.items || []
    Object.assign(demandPagination, data.pagination)
    if (
      demandPagination.total_pages >= 1
      && demandPagination.page > demandPagination.total_pages
    ) {
      demandPagination.page = demandPagination.total_pages
      await loadDemands()
    }
  } catch {
    demands.value = []
  } finally {
    demandsLoading.value = false
  }
}

function applyItemFilters() {
  itemPagination.page = 1
  loadItems()
}

function resetItemFilters() {
  itemFilters.keyword = ''
  itemFilters.category_id = ''
  itemFilters.status = ''
  itemPagination.page = 1
  loadItems()
}

function applyDemandFilters() {
  demandPagination.page = 1
  loadDemands()
}

function resetDemandFilters() {
  demandFilters.keyword = ''
  demandFilters.category_id = ''
  demandFilters.status = ''
  demandPagination.page = 1
  loadDemands()
}

function openCategoryCreate() {
  categoryForm.id = null
  categoryForm.name = ''
  categoryForm.description = ''
  categoryForm.sort_order = 0
  categoryDialogVisible.value = true
}

function openCategoryEdit(category) {
  categoryForm.id = category.id
  categoryForm.name = category.name || ''
  categoryForm.description = category.description || ''
  categoryForm.sort_order = category.sort_order ?? 0
  categoryDialogVisible.value = true
}

async function saveCategory() {
  if (!categoryForm.name.trim()) {
    ElMessage.warning('请填写分类名称')
    return
  }
  categorySaving.value = true
  try {
    const payload = {
      name: categoryForm.name.trim(),
      description: categoryForm.description.trim() || null,
      sort_order: Number(categoryForm.sort_order) || 0,
    }
    if (categoryForm.id) {
      await updateCategory(categoryForm.id, payload)
      ElMessage.success('分类已更新')
    } else {
      await createCategory(payload)
      ElMessage.success('分类已创建')
    }
    categoryDialogVisible.value = false
    await Promise.all([loadCategories(), loadItems(), loadDemands()])
  } catch {
    // 错误提示由 axios 拦截器统一处理
  } finally {
    categorySaving.value = false
  }
}

async function removeCategory(category) {
  try {
    await ElMessageBox.confirm(
      `确定删除分类「${category.name}」吗？分类下仍有商品或需求时无法删除。`,
      '删除分类',
      {
        type: 'warning',
        confirmButtonText: '删除',
        cancelButtonText: '取消',
      },
    )
  } catch {
    return
  }

  try {
    await deleteCategory(category.id)
    ElMessage.success('分类已删除')
    if (Number(itemFilters.category_id) === category.id) {
      itemFilters.category_id = ''
    }
    if (Number(demandFilters.category_id) === category.id) {
      demandFilters.category_id = ''
    }
    await Promise.all([loadCategories(), loadItems(), loadDemands()])
  } catch {
    // 错误提示由 axios 拦截器统一处理
  }
}

async function toggleItemStatus(item) {
  const nextStatus = item.status === 'active' ? 'offline' : 'active'
  try {
    await ElMessageBox.confirm(
      nextStatus === 'offline'
        ? `下架「${item.title}」后，该商品将从商品大厅隐藏。确定下架吗？`
        : `重新上架「${item.title}」后，该商品会重新出现在商品大厅。确定上架吗？`,
      '商品状态',
      {
        type: 'warning',
        confirmButtonText: nextStatus === 'offline' ? '下架' : '上架',
        cancelButtonText: '取消',
      },
    )
  } catch {
    return
  }

  itemBusyId.value = item.id
  try {
    await setAdminItemStatus(item.id, nextStatus)
    ElMessage.success(nextStatus === 'offline' ? '商品已下架' : '商品已上架')
    await loadItems()
  } catch {
    // 错误提示由 axios 拦截器统一处理
  } finally {
    itemBusyId.value = null
  }
}

async function toggleDemandStatus(demand) {
  const nextStatus = demand.status === 'open' ? 'closed' : 'open'
  try {
    await ElMessageBox.confirm(
      nextStatus === 'closed'
        ? `关闭「${demand.title}」后，该需求将从需求大厅隐藏。确定关闭吗？`
        : `重新开启「${demand.title}」后，该需求会重新出现在需求大厅。确定开启吗？`,
      '需求状态',
      {
        type: 'warning',
        confirmButtonText: nextStatus === 'closed' ? '关闭' : '开启',
        cancelButtonText: '取消',
      },
    )
  } catch {
    return
  }

  demandBusyId.value = demand.id
  try {
    await setAdminDemandStatus(demand.id, nextStatus)
    ElMessage.success(nextStatus === 'closed' ? '需求已关闭' : '需求已开启')
    await loadDemands()
  } catch {
    // 错误提示由 axios 拦截器统一处理
  } finally {
    demandBusyId.value = null
  }
}

onMounted(() => {
  loadCategories()
  loadItems()
  loadDemands()
})
</script>

<template>
  <section class="page-shell admin-page admin-content-page">
    <div class="page-heading with-action">
      <div>
        <span class="eyebrow">CONTENT</span>
        <h1>内容管理</h1>
        <p>维护平台分类，管理已发布商品与求购需求的展示状态。</p>
      </div>
      <el-button plain round @click="$router.push({ name: 'admin-hub' })">
        <el-icon><ArrowLeft /></el-icon>
        返回管理后台
      </el-button>
    </div>

    <el-tabs v-model="activeTab" class="admin-content-tabs">
      <el-tab-pane label="商品管理" name="items">
        <section class="panel admin-toolbar">
          <el-form inline class="filter-form" @submit.prevent>
            <el-form-item label="关键词">
              <el-input
                v-model="itemFilters.keyword"
                clearable
                maxlength="100"
                placeholder="标题、描述或品牌"
                class="keyword-input"
                @keyup.enter="applyItemFilters"
              />
            </el-form-item>
            <el-form-item label="分类">
              <el-select v-model="itemFilters.category_id" placeholder="全部分类" class="select-input">
                <el-option label="全部分类" value="" />
                <el-option
                  v-for="category in categories"
                  :key="category.id"
                  :label="category.name"
                  :value="category.id"
                />
              </el-select>
            </el-form-item>
            <el-form-item label="状态">
              <el-select v-model="itemFilters.status" placeholder="全部状态" class="select-input">
                <el-option label="全部状态" value="" />
                <el-option label="在售" value="active" />
                <el-option label="已下架" value="offline" />
              </el-select>
            </el-form-item>
            <el-form-item>
              <el-button type="primary" @click="applyItemFilters">查询</el-button>
              <el-button @click="resetItemFilters">重置</el-button>
            </el-form-item>
          </el-form>
        </section>

        <section class="panel admin-table-panel">
          <div class="table-head">
            <div>
              <span class="section-kicker">ITEMS</span>
              <h2>平台商品</h2>
            </div>
            <span class="table-count">共 {{ itemPagination.total }} 件商品</span>
          </div>
          <el-table
            v-loading="itemsLoading"
            :data="items"
            row-key="id"
            empty-text="没有找到匹配的商品"
            class="admin-table"
          >
            <el-table-column label="商品" min-width="250">
              <template #default="{ row }">
                <div class="order-item-row admin-table-item">
                  <div class="order-item-cover admin-table-cover">
                    <img
                      v-if="row.image_urls?.length"
                      :src="mediaUrl(row.image_urls[0])"
                      :alt="row.title"
                    />
                    <div v-else class="cover-placeholder">
                      <el-icon><Picture /></el-icon>
                    </div>
                  </div>
                  <div class="order-item-copy">
                    <RouterLink
                      :to="{ name: 'item-detail', params: { id: row.id } }"
                      class="table-link"
                    >
                      {{ row.title }}
                    </RouterLink>
                    <span class="table-muted">#{{ row.id }} · {{ row.category?.name || '未分类' }}</span>
                  </div>
                </div>
              </template>
            </el-table-column>
            <el-table-column label="价格" width="110">
              <template #default="{ row }">
                ¥{{ formatPrice(row.price) }}
              </template>
            </el-table-column>
            <el-table-column label="卖家" min-width="130">
              <template #default="{ row }">
                {{ row.seller?.nickname || row.seller?.username || '—' }}
              </template>
            </el-table-column>
            <el-table-column label="状态" width="100">
              <template #default="{ row }">
                <el-tag :type="row.status === 'active' ? 'success' : 'info'" effect="light">
                  {{ row.status === 'active' ? '在售' : '已下架' }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column label="发布时间" width="120">
              <template #default="{ row }">
                {{ formatDate(row.created_at) }}
              </template>
            </el-table-column>
            <el-table-column label="操作" width="110" fixed="right">
              <template #default="{ row }">
                <el-button
                  size="small"
                  :type="row.status === 'active' ? 'danger' : 'success'"
                  plain
                  :loading="itemBusyId === row.id"
                  @click="toggleItemStatus(row)"
                >
                  {{ row.status === 'active' ? '下架' : '上架' }}
                </el-button>
              </template>
            </el-table-column>
          </el-table>

          <div v-if="itemPagination.total > itemPagination.page_size" class="pagination-wrap">
            <el-pagination
              v-model:current-page="itemPagination.page"
              :page-size="itemPagination.page_size"
              :total="itemPagination.total"
              background
              layout="prev, pager, next, total"
              @current-change="loadItems"
            />
          </div>
        </section>
      </el-tab-pane>

      <el-tab-pane label="需求管理" name="demands">
        <section class="panel admin-toolbar">
          <el-form inline class="filter-form" @submit.prevent>
            <el-form-item label="关键词">
              <el-input
                v-model="demandFilters.keyword"
                clearable
                maxlength="100"
                placeholder="标题、描述或品牌"
                class="keyword-input"
                @keyup.enter="applyDemandFilters"
              />
            </el-form-item>
            <el-form-item label="分类">
              <el-select v-model="demandFilters.category_id" placeholder="全部分类" class="select-input">
                <el-option label="全部分类" value="" />
                <el-option
                  v-for="category in categories"
                  :key="category.id"
                  :label="category.name"
                  :value="category.id"
                />
              </el-select>
            </el-form-item>
            <el-form-item label="状态">
              <el-select v-model="demandFilters.status" placeholder="全部状态" class="select-input">
                <el-option label="全部状态" value="" />
                <el-option label="求购中" value="open" />
                <el-option label="已关闭" value="closed" />
              </el-select>
            </el-form-item>
            <el-form-item>
              <el-button type="primary" @click="applyDemandFilters">查询</el-button>
              <el-button @click="resetDemandFilters">重置</el-button>
            </el-form-item>
          </el-form>
        </section>

        <section class="panel admin-table-panel">
          <div class="table-head">
            <div>
              <span class="section-kicker">DEMANDS</span>
              <h2>平台需求</h2>
            </div>
            <span class="table-count">共 {{ demandPagination.total }} 条需求</span>
          </div>
          <el-table
            v-loading="demandsLoading"
            :data="demands"
            row-key="id"
            empty-text="没有找到匹配的需求"
            class="admin-table"
          >
            <el-table-column label="需求" min-width="250">
              <template #default="{ row }">
                <div class="admin-demand-cell">
                  <RouterLink
                    :to="{ name: 'demand-detail', params: { id: row.id } }"
                    class="table-link"
                  >
                    {{ row.title }}
                  </RouterLink>
                  <span class="table-muted">#{{ row.id }} · {{ row.category?.name || '未分类' }}</span>
                </div>
              </template>
            </el-table-column>
            <el-table-column label="预算" width="190">
              <template #default="{ row }">
                {{ formatBudget(row.budget_min, row.budget_max) }}
              </template>
            </el-table-column>
            <el-table-column label="发布者" min-width="130">
              <template #default="{ row }">
                {{ row.buyer?.nickname || row.buyer?.username || '—' }}
              </template>
            </el-table-column>
            <el-table-column label="状态" width="100">
              <template #default="{ row }">
                <el-tag :type="row.status === 'open' ? 'success' : 'info'" effect="light">
                  {{ row.status === 'open' ? '求购中' : '已关闭' }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column label="发布时间" width="120">
              <template #default="{ row }">
                {{ formatDate(row.created_at) }}
              </template>
            </el-table-column>
            <el-table-column label="操作" width="110" fixed="right">
              <template #default="{ row }">
                <el-button
                  size="small"
                  :type="row.status === 'open' ? 'danger' : 'success'"
                  plain
                  :loading="demandBusyId === row.id"
                  @click="toggleDemandStatus(row)"
                >
                  {{ row.status === 'open' ? '关闭' : '开启' }}
                </el-button>
              </template>
            </el-table-column>
          </el-table>

          <div v-if="demandPagination.total > demandPagination.page_size" class="pagination-wrap">
            <el-pagination
              v-model:current-page="demandPagination.page"
              :page-size="demandPagination.page_size"
              :total="demandPagination.total"
              background
              layout="prev, pager, next, total"
              @current-change="loadDemands"
            />
          </div>
        </section>
      </el-tab-pane>

      <el-tab-pane label="分类管理" name="categories">
        <section class="panel admin-table-panel">
          <div class="table-head">
            <div>
              <span class="section-kicker">CATEGORIES</span>
              <h2>商品与需求分类</h2>
            </div>
            <div class="table-head-actions">
              <el-button type="primary" @click="openCategoryCreate">
                <el-icon><Plus /></el-icon>
                新建分类
              </el-button>
            </div>
          </div>
          <el-table
            v-loading="categoriesLoading"
            :data="categories"
            row-key="id"
            empty-text="还没有分类"
            class="admin-table"
          >
            <el-table-column label="排序" width="90" prop="sort_order" />
            <el-table-column label="分类名称" min-width="160">
              <template #default="{ row }">
                <strong>{{ row.name }}</strong>
              </template>
            </el-table-column>
            <el-table-column label="说明" min-width="280">
              <template #default="{ row }">
                <span class="table-muted">{{ row.description || '—' }}</span>
              </template>
            </el-table-column>
            <el-table-column label="操作" width="180" fixed="right">
              <template #default="{ row }">
                <el-button size="small" plain @click="openCategoryEdit(row)">编辑</el-button>
                <el-button size="small" type="danger" plain @click="removeCategory(row)">删除</el-button>
              </template>
            </el-table-column>
          </el-table>
        </section>
      </el-tab-pane>
    </el-tabs>

    <el-dialog
      v-model="categoryDialogVisible"
      :title="categoryForm.id ? '编辑分类' : '新建分类'"
      width="min(520px, 92vw)"
      destroy-on-close
    >
      <el-form label-position="top" @submit.prevent>
        <el-form-item label="分类名称" required>
          <el-input
            v-model="categoryForm.name"
            maxlength="50"
            show-word-limit
            placeholder="例如：数码电子"
          />
        </el-form-item>
        <el-form-item label="分类说明">
          <el-input
            v-model="categoryForm.description"
            type="textarea"
            :rows="3"
            maxlength="200"
            show-word-limit
            placeholder="可选，说明适合放置什么类型的闲置"
          />
        </el-form-item>
        <el-form-item label="排序值">
          <el-input-number v-model="categoryForm.sort_order" :min="0" :max="9999" />
          <span class="form-field-hint">数值越小越靠前</span>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="categoryDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="categorySaving" @click="saveCategory">
          保存
        </el-button>
      </template>
    </el-dialog>
  </section>
</template>
