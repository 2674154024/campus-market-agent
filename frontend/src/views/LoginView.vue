<script setup>
import { reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { isNativeApp } from '@/config/appRuntime'
import { useAuthStore } from '@/stores/auth'
import AppServerSettings from '@/components/AppServerSettings.vue'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()

const formRef = ref()
const loading = ref(false)
const serverSettingsVisible = ref(false)
const form = reactive({
  username: '',
  password: '',
})

const rules = {
  username: [{ required: true, message: '请输入用户名', trigger: 'blur' }],
  password: [{ required: true, message: '请输入密码', trigger: 'blur' }],
}

function resolveRedirect() {
  const redirect = route.query.redirect
  if (typeof redirect === 'string' && redirect.startsWith('/') && !redirect.startsWith('//')) {
    return redirect
  }
  return '/'
}

async function submit() {
  try {
    await formRef.value.validate()
  } catch {
    return
  }

  loading.value = true
  try {
    await auth.login({
      username: form.username.trim(),
      password: form.password,
    })
    ElMessage.success('登录成功')
    await router.replace(resolveRedirect())
  } catch {
    // 错误提示由 axios 拦截器统一处理
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <section class="auth-page">
    <aside class="auth-aside">
      <RouterLink to="/" class="auth-brand">
        <span class="brand-mark light">
          <el-icon><Goods /></el-icon>
        </span>
        <span class="brand-copy">
          <strong>校园集市</strong>
          <small>CAMPUS MARKET</small>
        </span>
      </RouterLink>

      <div class="auth-aside-copy">
        <span class="eyebrow light">WELCOME BACK</span>
        <h1>把闲置，交给<br />下一位同学。</h1>
        <p>发布你的闲置好物，浏览同学的真实需求，让每一件物品在校园里继续被使用。</p>
      </div>

      <div class="auth-points">
        <div class="auth-point">
          <span class="point-index">01</span>
          <div>
            <strong>发布与管理</strong>
            <p>上传图片，填写成色与价格，随时编辑或下架商品。</p>
          </div>
        </div>
        <div class="auth-point">
          <span class="point-index">02</span>
          <div>
            <strong>分类检索</strong>
            <p>按分类、成色、价格和地点筛选，快速找到合适闲置。</p>
          </div>
        </div>
      </div>
    </aside>

    <div class="auth-card">
      <div class="auth-card-head">
        <span class="eyebrow">SIGN IN</span>
        <h2>欢迎回来</h2>
        <p>登录后即可发布闲置、管理商品与个人资料。</p>
      </div>

      <el-form
        ref="formRef"
        :model="form"
        :rules="rules"
        label-position="top"
        class="auth-form"
        @submit.prevent="submit"
      >
        <el-form-item label="用户名" prop="username">
          <el-input
            v-model="form.username"
            size="large"
            placeholder="请输入用户名"
            autocomplete="username"
            clearable
          >
            <template #prefix>
              <el-icon><User /></el-icon>
            </template>
          </el-input>
        </el-form-item>

        <el-form-item label="密码" prop="password">
          <el-input
            v-model="form.password"
            size="large"
            type="password"
            placeholder="请输入密码"
            autocomplete="current-password"
            show-password
          >
            <template #prefix>
              <el-icon><Lock /></el-icon>
            </template>
          </el-input>
        </el-form-item>

        <el-button
          class="auth-submit"
          type="primary"
          size="large"
          native-type="submit"
          :loading="loading"
        >
          登录
        </el-button>
      </el-form>

      <p class="auth-foot">
        还没有账号？
        <RouterLink :to="{ name: 'register', query: route.query }">立即注册</RouterLink>
      </p>

      <p v-if="isNativeApp" class="auth-app-server">
        <el-button text type="primary" @click="serverSettingsVisible = true">
          无法登录？设置服务器地址
        </el-button>
      </p>
    </div>

    <AppServerSettings v-model="serverSettingsVisible" />
  </section>
</template>
