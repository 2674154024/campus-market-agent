<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  createKnowledgeDoc,
  deleteKnowledgeDoc,
  getKnowledgeDoc,
  listKnowledgeDocs,
  updateKnowledgeDoc,
} from '@/api/admin'
import { formatDateTime } from '@/utils/format'

const loading = ref(false)
const documents = ref([])
const filters = reactive({
  keyword: '',
  category: '',
  status: '',
})
const pagination = reactive({
  page: 1,
  page_size: 10,
  total: 0,
  total_pages: 0,
})

const dialogVisible = ref(false)
const dialogLoading = ref(false)
const saving = ref(false)
const docForm = reactive({
  id: null,
  title: '',
  category: '',
  content: '',
  status: 'published',
})
const dialogTitle = computed(() => (docForm.id ? '编辑知识文档' : '新建知识文档'))

async function loadDocuments() {
  loading.value = true
  try {
    const params = {
      page: pagination.page,
      page_size: pagination.page_size,
    }
    const keyword = filters.keyword.trim()
    const category = filters.category.trim()
    if (keyword) {
      params.keyword = keyword
    }
    if (category) {
      params.category = category
    }
    if (filters.status) {
      params.status = filters.status
    }
    const data = await listKnowledgeDocs(params)
    documents.value = data.items || []
    Object.assign(pagination, data.pagination)
    if (pagination.total_pages >= 1 && pagination.page > pagination.total_pages) {
      pagination.page = pagination.total_pages
      await loadDocuments()
    }
  } catch {
    documents.value = []
  } finally {
    loading.value = false
  }
}

function applyFilters() {
  pagination.page = 1
  loadDocuments()
}

function resetFilters() {
  filters.keyword = ''
  filters.category = ''
  filters.status = ''
  pagination.page = 1
  loadDocuments()
}

function openCreate() {
  docForm.id = null
  docForm.title = ''
  docForm.category = ''
  docForm.content = ''
  docForm.status = 'published'
  dialogVisible.value = true
}

async function openEdit(doc) {
  dialogVisible.value = true
  dialogLoading.value = true
  try {
    const fresh = await getKnowledgeDoc(doc.id)
    docForm.id = fresh.id
    docForm.title = fresh.title || ''
    docForm.category = fresh.category || ''
    docForm.content = fresh.content || ''
    docForm.status = fresh.status || 'published'
  } catch {
    dialogVisible.value = false
  } finally {
    dialogLoading.value = false
  }
}

async function saveDocument() {
  if (!docForm.title.trim() || docForm.title.trim().length < 2) {
    ElMessage.warning('标题至少需要 2 个字符')
    return
  }
  if (!docForm.category.trim() || docForm.category.trim().length < 2) {
    ElMessage.warning('请填写知识分类，至少 2 个字符')
    return
  }
  if (!docForm.content.trim()) {
    ElMessage.warning('请填写文档正文')
    return
  }
  saving.value = true
  try {
    const payload = {
      title: docForm.title.trim(),
      category: docForm.category.trim(),
      content: docForm.content,
      status: docForm.status,
    }
    if (docForm.id) {
      await updateKnowledgeDoc(docForm.id, payload)
      ElMessage.success('知识文档已更新')
    } else {
      await createKnowledgeDoc(payload)
      ElMessage.success('知识文档已创建')
    }
    dialogVisible.value = false
    await loadDocuments()
  } catch {
    // 错误提示由 axios 拦截器统一处理
  } finally {
    saving.value = false
  }
}

async function removeDocument(doc) {
  try {
    await ElMessageBox.confirm(
      `确定删除知识文档「${doc.title}」吗？删除后，交易助手的知识库将不再检索该文档。`,
      '删除知识文档',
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
    await deleteKnowledgeDoc(doc.id)
    ElMessage.success('知识文档已删除')
    await loadDocuments()
  } catch {
    // 错误提示由 axios 拦截器统一处理
  }
}

onMounted(loadDocuments)
</script>

<template>
  <section class="page-shell admin-page admin-knowledge-page">
    <div class="page-heading with-action">
      <div>
        <span class="eyebrow">KNOWLEDGE</span>
        <h1>知识文档</h1>
        <p>维护交易规则、验货与安全指引、常见问答等知识内容，交易助手会检索已发布文档。</p>
      </div>
      <div class="page-heading-actions">
        <el-button plain round @click="$router.push({ name: 'admin-hub' })">
          <el-icon><ArrowLeft /></el-icon>
          返回管理后台
        </el-button>
        <el-button type="primary" @click="openCreate">
          <el-icon><Plus /></el-icon>
          新建文档
        </el-button>
      </div>
    </div>

    <section class="panel admin-toolbar">
      <el-form inline class="filter-form" @submit.prevent>
        <el-form-item label="关键词">
          <el-input
            v-model="filters.keyword"
            clearable
            maxlength="100"
            placeholder="标题或正文"
            class="keyword-input"
            @keyup.enter="applyFilters"
          />
        </el-form-item>
        <el-form-item label="知识分类">
          <el-input
            v-model="filters.category"
            clearable
            maxlength="50"
            placeholder="例如：交易规则"
            class="select-input"
            @keyup.enter="applyFilters"
          />
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="filters.status" placeholder="全部状态" class="select-input">
            <el-option label="全部状态" value="" />
            <el-option label="已发布" value="published" />
            <el-option label="草稿" value="draft" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="applyFilters">查询</el-button>
          <el-button @click="resetFilters">重置</el-button>
        </el-form-item>
      </el-form>
    </section>

    <section class="panel admin-table-panel">
      <div class="table-head">
        <div>
          <span class="section-kicker">DOCUMENTS</span>
          <h2>交易知识库</h2>
        </div>
        <span class="table-count">共 {{ pagination.total }} 篇文档</span>
      </div>
      <el-table
        v-loading="loading"
        :data="documents"
        row-key="id"
        empty-text="还没有知识文档"
        class="admin-table"
      >
        <el-table-column label="标题" min-width="240">
          <template #default="{ row }">
            <div class="knowledge-cell">
              <strong>{{ row.title }}</strong>
              <span class="table-muted">{{ row.content.slice(0, 60) }}{{ row.content.length > 60 ? '…' : '' }}</span>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="分类" width="130" prop="category" />
        <el-table-column label="状态" width="100">
          <template #default="{ row }">
            <el-tag :type="row.status === 'published' ? 'success' : 'info'" effect="light">
              {{ row.status === 'published' ? '已发布' : '草稿' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="作者" min-width="120">
          <template #default="{ row }">
            {{ row.author?.nickname || row.author?.username || '—' }}
          </template>
        </el-table-column>
        <el-table-column label="更新时间" width="150">
          <template #default="{ row }">
            {{ formatDateTime(row.updated_at) }}
          </template>
        </el-table-column>
        <el-table-column label="操作" width="160" fixed="right">
          <template #default="{ row }">
            <el-button size="small" plain @click="openEdit(row)">编辑</el-button>
            <el-button size="small" type="danger" plain @click="removeDocument(row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>

      <div v-if="pagination.total > pagination.page_size" class="pagination-wrap">
        <el-pagination
          v-model:current-page="pagination.page"
          :page-size="pagination.page_size"
          :total="pagination.total"
          background
          layout="prev, pager, next, total"
          @current-change="loadDocuments"
        />
      </div>
    </section>

    <el-dialog
      v-model="dialogVisible"
      :title="dialogTitle"
      width="min(760px, 94vw)"
      destroy-on-close
    >
      <div v-loading="dialogLoading">
        <el-form label-position="top" @submit.prevent>
          <el-form-item label="标题" required>
            <el-input
              v-model="docForm.title"
              maxlength="150"
              show-word-limit
              placeholder="例如：校内二手交易验货与安全指引"
            />
          </el-form-item>
          <div class="knowledge-form-row">
            <el-form-item label="知识分类" required>
              <el-input
                v-model="docForm.category"
                maxlength="50"
                placeholder="例如：交易规则"
              />
            </el-form-item>
            <el-form-item label="发布状态" required>
              <el-select v-model="docForm.status" class="knowledge-status-select">
                <el-option label="已发布" value="published" />
                <el-option label="草稿" value="draft" />
              </el-select>
            </el-form-item>
          </div>
          <el-form-item label="正文" required>
            <el-input
              v-model="docForm.content"
              type="textarea"
              :rows="14"
              maxlength="20000"
              show-word-limit
              class="knowledge-content-input"
              placeholder="填写知识内容。建议分成小标题和短段落，方便检索与引用。"
            />
          </el-form-item>
        </el-form>
      </div>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="saveDocument">保存</el-button>
      </template>
    </el-dialog>
  </section>
</template>
