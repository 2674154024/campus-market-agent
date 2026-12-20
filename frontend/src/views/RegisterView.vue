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
  email: '',
  nickname: '',
  password: '',
  confirmPassword: '',
})

function validatePasswordLength(_rule, value, callback) {
  if (!value) {
    callback()
    return
  }
  if (new TextEncoder().encode(value).length > 72) {
    callback(new Error('密码长度不能超过 72 个字节'))
    return
  }
  callback()
}

function validateNickname(_rule, value, callback) {
  const nickname = (value || '').trim()
  if (!nickname) {
    callback()
    return
  }
  if (nickname.length < 2 || nickname.length > 50) {
    callback(new Error('昵称长度为 2-50 个字符'))
    return
  }
  callback()
}

function validateConfirmPassword(_rule, value, callback) {
  if (!value) {
    callback(new Error('请再次输入密码'))
    return
  }
  if (value !== form.password) {
    callback(new Error('两次输入的密码不一致'))
    return
  }
  callback()
}

const rules = {
  username: [
    { required: true, message: '请输入用户名', trigger: 'blur' },
    {
      pattern: /^[A-Za-z0-9_\u4e00-\u9fff]{3,30}$/,
      message: '用户名需为 3-30 位字母、数字、下划线或中文',
      trigger: 'blur',
    },
  ],
  email: [
    { required: true, message: '请输入邮箱', trigger: 'blur' },
    { type: 'email', message: '请输入正确的邮箱地址', trigger: 'blur' },
  ],
  nickname: [{ validator: validateNickname, trigger: 'blur' }],
  password: [
    { required: true, message: '请输入密码', trigger: 'blur' },
    { min: 8, max: 72, message: '密码长度为 8-72 个字符', trigger: 'blur' },
    { validator: validatePasswordLength, trigger: 'blur' },
  ],
  confirmPassword: [{ validator: validateConfirmPassword, trigger: 'blur' }],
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
    const payload = {
      username: form.username.trim(),
      email: form.email.trim(),
      password: form.password,
    }
    if (form.nickname.trim()) {
      payload.nickname = form.nickname.trim()
    }
    await auth.register(payload)
    ElMessage.success('注册成功，已自动登录')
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
        <span class="eyebrow light">JOIN THE MARKET</span>
        <h1>从一件闲置开始，<br />让校园更多一点循环。</h1>
        <p>注册一个校园账号，发布商品、管理信息，和同学之间完成更直接的闲置流转。</p>
      </div>

      <div class="auth-points">
        <div class="auth-point">
          <span class="point-index">01</span>
          <div>
            <strong>属于自己的商品页</strong>
            <p>随时编辑价格、成色、地点与图片，掌握商品状态。</p>
          </div>
        </div>
        <div class="auth-point">
          <span class="point-index">02</span>
          <div>
            <strong>真实的校园信息</strong>
            <p>面向校内同学的二手交易信息，让沟通更直接。</p>
          </div>
        </div>
      </div>
    </aside>

    <div class="auth-card">
      <div class="auth-card-head">
        <span class="eyebrow">CREATE ACCOUNT</span>
        <h2>注册校园账号</h2>
        <p>填写基本信息，开始发布你的第一件闲置。</p>
      </div>

      <el-form
        ref="formRef"
        :model="form"
        :rules="rules"
        label-position="top"
        class="auth-form"
        @submit.prevent="submit"
      >
        <div class="auth-form-grid">
          <el-form-item label="用户名" prop="username">
            <el-input
              v-model="form.username"
              placeholder="3-30 位字母、数字、下划线或中文"
              autocomplete="username"
              clearable
            >
              <template #prefix>
                <el-icon><User /></el-icon>
              </template>
            </el-input>
          </el-form-item>

          <el-form-item label="昵称（可选）" prop="nickname">
            <el-input
              v-model="form.nickname"
              placeholder="展示给其他同学"
              maxlength="50"
              clearable
            >
              <template #prefix>
                <el-icon><UserFilled /></el-icon>
              </template>
            </el-input>
          </el-form-item>
        </div>

        <el-form-item label="邮箱" prop="email">
          <el-input
            v-model="form.email"
            placeholder="用于账号信息与通知"
            autocomplete="email"
            clearable
          >
            <template #prefix>
              <el-icon><Message /></el-icon>
            </template>
          </el-input>
        </el-form-item>

        <div class="auth-form-grid">
          <el-form-item label="密码" prop="password">
            <el-input
              v-model="form.password"
              type="password"
              placeholder="至少 8 位"
              autocomplete="new-password"
              show-password
            >
              <template #prefix>
                <el-icon><Lock /></el-icon>
              </template>
            </el-input>
          </el-form-item>

          <el-form-item label="确认密码" prop="confirmPassword">
            <el-input
              v-model="form.confirmPassword"
              type="password"
              placeholder="再次输入密码"
              autocomplete="new-password"
              show-password
            >
              <template #prefix>
                <el-icon><Lock /></el-icon>
              </template>
            </el-input>
          </el-form-item>
        </div>

        <el-button
          class="auth-submit"
          type="primary"
          size="large"
          native-type="submit"
          :loading="loading"
        >
          注册并登录
        </el-button>
      </el-form>

      <p class="auth-foot">
        已经有账号？
        <RouterLink :to="{ name: 'login', query: route.query }">返回登录</RouterLink>
      </p>

      <p v-if="isNativeApp" class="auth-app-server">
        <el-button text type="primary" @click="serverSettingsVisible = true">
          无法使用？设置服务器地址
        </el-button>
      </p>
    </div>

    <AppServerSettings v-model="serverSettingsVisible" />
  </section>
</template>
