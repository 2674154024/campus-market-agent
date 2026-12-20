<script setup>
import { onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { listUsers, setUserStatus } from '@/api/users'
import { useAuthStore } from '@/stores/auth'
import { mediaUrl } from '@/config/appRuntime'
import { formatDate } from '@/utils/format'

const auth = useAuthStore()
const router = useRouter()

const users = ref([])
const loading = ref(true)
const busyId = ref(null)
const filters = reactive({
  keyword: '',
  role: '',
  is_active: '',
})
const pagination = reactive({
  page: 1,
  page_size: 10,
  total: 0,
  total_pages: 0,
})

async function load() {
  loading.value = true
  try {
    const params = {
      page: pagination.page,
      page_size: pagination.page_size,
    }
    const keyword = filters.keyword.trim()
    if (keyword) {
      params.keyword = keyword
    }
    if (filters.role) {
      params.role = filters.role
    }
    if (filters.is_active !== '') {
      params.is_active = filters.is_active
    }

    const data = await listUsers(params)
    users.value = data.users || []
    Object.assign(pagination, data.pagination)

    if (pagination.total_pages >= 1 && pagination.page > pagination.total_pages) {
      pagination.page = pagination.total_pages
      await load()
    }
  } catch {
    users.value = []
  } finally {
    loading.value = false
  }
}

function applyFilters() {
  pagination.page = 1
  load()
}

function resetFilters() {
  filters.keyword = ''
  filters.role = ''
  filters.is_active = ''
  pagination.page = 1
  load()
}

async function toggleUser(user) {
  const actionText = user.is_active ? '停用' : '启用'
  try {
    await ElMessageBox.confirm(
      user.is_active
        ? `停用后，${user.nickname} 将无法登录系统，已发布的商品会保留。确定停用该账号吗？`
        : `启用后，${user.nickname} 可以重新登录并使用平台功能。确定启用该账号吗？`,
      '账号状态',
      {
        type: 'warning',
        confirmButtonText: actionText,
        cancelButtonText: '取消',
      },
    )
  } catch {
    return
  }

  busyId.value = user.id
  try {
    await setUserStatus(user.id, !user.is_active)
    ElMessage.success(`账号已${actionText}`)
    await load()
  } catch {
    // 错误提示由 axios 拦截器统一处理
  } finally {
    busyId.value = null
  }
}

function userInitial(user) {
  return (user.nickname || user.username || '用').slice(0, 1)
}

onMounted(load)
</script>

<template>
  <section class="page-shell admin-page">
    <div class="page-heading with-action">
      <div>
        <span class="eyebrow">ADMIN</span>
        <h1>用户管理</h1>
        <p>查看平台注册用户，管理账号启用状态与平台访问权限。</p>
      </div>
      <el-button plain @click="router.push({ name: 'admin-risk-reviews' })">
        <el-icon><WarningFilled /></el-icon>
        风险复核
      </el-button>
    </div>

    <section class="panel admin-toolbar">
      <el-form inline class="filter-form" @submit.prevent>
        <el-form-item label="关键词">
          <el-input
            v-model="filters.keyword"
            clearable
            maxlength="100"
            placeholder="用户名、昵称或邮箱"
            class="keyword-input"
            @keyup.enter="applyFilters"
          >
            <template #prefix>
              <el-icon><Search /></el-icon>
            </template>
          </el-input>
        </el-form-item>

        <el-form-item label="角色">
          <el-select v-model="filters.role" placeholder="全部角色" class="select-input">
            <el-option label="全部角色" value="" />
            <el-option label="学生用户" value="student" />
            <el-option label="管理员" value="admin" />
          </el-select>
        </el-form-item>

        <el-form-item label="账号状态">
          <el-select v-model="filters.is_active" placeholder="全部状态" class="select-input">
            <el-option label="全部状态" value="" />
            <el-option label="正常" value="true" />
            <el-option label="已停用" value="false" />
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
          <span class="section-kicker">MEMBERS</span>
          <h2>用户列表</h2>
        </div>
        <span class="table-count">共 {{ pagination.total }} 位用户</span>
      </div>

      <el-table
        v-loading="loading"
        :data="users"
        row-key="id"
        empty-text="没有找到匹配的用户"
        class="admin-table"
      >
        <el-table-column label="用户" min-width="230">
          <template #default="{ row }">
            <div class="user-cell">
              <el-avatar :size="38" :src="mediaUrl(row.avatar_url) || undefined">
                {{ userInitial(row) }}
              </el-avatar>
              <div class="user-cell-copy">
                <strong>
                  {{ row.nickname }}
                  <el-tag v-if="row.id === auth.user?.id" size="small" type="info" effect="plain">
                    当前账号
                  </el-tag>
                </strong>
                <span>@{{ row.username }}</span>
              </div>
            </div>
          </template>
        </el-table-column>

        <el-table-column prop="email" label="邮箱" min-width="210" />

        <el-table-column label="角色" width="110">
          <template #default="{ row }">
            <el-tag :type="row.role === 'admin' ? 'warning' : 'success'" effect="light">
              {{ row.role === 'admin' ? '管理员' : '学生用户' }}
            </el-tag>
          </template>
        </el-table-column>

        <el-table-column label="状态" width="100">
          <template #default="{ row }">
            <el-tag :type="row.is_active ? 'success' : 'danger'" effect="light">
              {{ row.is_active ? '正常' : '已停用' }}
            </el-tag>
          </template>
        </el-table-column>

        <el-table-column label="校园信息" min-width="170">
          <template #default="{ row }">
            <div class="user-campus">
              <strong>{{ row.campus || '未填写校区' }}</strong>
              <span v-if="row.student_id">学号 {{ row.student_id }}</span>
            </div>
          </template>
        </el-table-column>

        <el-table-column label="注册时间" width="120">
          <template #default="{ row }">
            {{ formatDate(row.created_at) }}
          </template>
        </el-table-column>

        <el-table-column label="操作" width="110" fixed="right">
          <template #default="{ row }">
            <el-button
              size="small"
              :type="row.is_active ? 'danger' : 'success'"
              plain
              :loading="busyId === row.id"
              :disabled="row.id === auth.user?.id || busyId === row.id"
              @click="toggleUser(row)"
            >
              {{ row.is_active ? '停用' : '启用' }}
            </el-button>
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
          @current-change="load"
        />
      </div>
    </section>
  </section>
</template>
