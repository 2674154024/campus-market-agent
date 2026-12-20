<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { changePassword, updateMe } from '@/api/users'
import { uploadImage } from '@/api/uploads'
import { isAppTarget, isNativeApp, mediaUrl } from '@/config/appRuntime'
import { useAuthStore } from '@/stores/auth'
import { formatDate } from '@/utils/format'
import AppServerSettings from '@/components/AppServerSettings.vue'

const auth = useAuthStore()

const profileFormRef = ref()
const passwordFormRef = ref()
const profileSaving = ref(false)
const passwordSaving = ref(false)
const avatarUploading = ref(false)
const serverSettingsVisible = ref(false)

const profileForm = reactive({
  email: '',
  nickname: '',
  phone: '',
  student_id: '',
  campus: '',
})

const passwordForm = reactive({
  old_password: '',
  new_password: '',
  confirm_password: '',
})

const roleLabel = computed(() => (auth.isAdmin ? '管理员' : '学生用户'))
const profileCompletionItems = computed(() => [
  { label: '头像', done: Boolean(auth.user?.avatar_url) },
  { label: '昵称', done: Boolean(auth.user?.nickname) },
  { label: '邮箱', done: Boolean(auth.user?.email) },
  { label: '校园信息', done: Boolean(auth.user?.campus) },
])

function validateNewPassword(_rule, value, callback) {
  if (!value) {
    callback()
    return
  }
  if (new TextEncoder().encode(value).length > 72) {
    callback(new Error('新密码不能超过 72 个字节'))
    return
  }
  callback()
}

function validateConfirmPassword(_rule, value, callback) {
  if (!value) {
    callback(new Error('请再次输入新密码'))
    return
  }
  if (value !== passwordForm.new_password) {
    callback(new Error('两次输入的密码不一致'))
    return
  }
  callback()
}

const profileRules = {
  email: [
    { required: true, message: '请输入邮箱', trigger: 'blur' },
    { type: 'email', message: '邮箱格式不正确', trigger: ['blur', 'change'] },
  ],
  nickname: [
    { required: true, message: '请输入昵称', trigger: 'blur' },
    { min: 2, max: 50, message: '昵称长度为 2-50 个字符', trigger: 'blur' },
  ],
  phone: [{ max: 20, message: '手机号不能超过 20 个字符', trigger: 'blur' }],
  student_id: [{ max: 30, message: '学号不能超过 30 个字符', trigger: 'blur' }],
  campus: [{ max: 100, message: '校区信息不能超过 100 个字符', trigger: 'blur' }],
}

const passwordRules = {
  old_password: [{ required: true, message: '请输入当前密码', trigger: 'blur' }],
  new_password: [
    { required: true, message: '请输入新密码', trigger: 'blur' },
    { min: 8, max: 72, message: '新密码长度为 8-72 个字符', trigger: 'blur' },
    { validator: validateNewPassword, trigger: 'blur' },
  ],
  confirm_password: [{ validator: validateConfirmPassword, trigger: 'blur' }],
}

function syncProfileForm() {
  const user = auth.user || {}
  Object.assign(profileForm, {
    email: user.email || '',
    nickname: user.nickname || '',
    phone: user.phone || '',
    student_id: user.student_id || '',
    campus: user.campus || '',
  })
}

async function saveProfile() {
  try {
    await profileFormRef.value.validate()
  } catch {
    return
  }

  profileSaving.value = true
  try {
    const updated = await updateMe({
      email: profileForm.email.trim(),
      nickname: profileForm.nickname.trim(),
      phone: profileForm.phone.trim(),
      student_id: profileForm.student_id.trim(),
      campus: profileForm.campus.trim(),
    })
    auth.setUser(updated)
    syncProfileForm()
    ElMessage.success('个人资料已保存')
  } catch {
    // 错误提示由 axios 拦截器统一处理
  } finally {
    profileSaving.value = false
  }
}

async function handleAvatarUpload(options) {
  const file = options.file
  const allowedTypes = ['image/jpeg', 'image/png', 'image/webp']

  if (!allowedTypes.includes(file.type)) {
    ElMessage.warning('头像仅支持 JPG、PNG、WebP 格式')
    options.onError?.(new Error('头像格式不支持'))
    return
  }
  if (file.size > 5 * 1024 * 1024) {
    ElMessage.warning('头像大小不能超过 5 MB')
    options.onError?.(new Error('头像过大'))
    return
  }

  avatarUploading.value = true
  try {
    const result = await uploadImage(file)
    const updated = await updateMe({ avatar_url: result.url })
    auth.setUser(updated)
    options.onSuccess?.(result)
    ElMessage.success('头像已更新')
  } catch (error) {
    options.onError?.(error)
  } finally {
    avatarUploading.value = false
  }
}

async function savePassword() {
  try {
    await passwordFormRef.value.validate()
  } catch {
    return
  }

  passwordSaving.value = true
  try {
    await changePassword({
      old_password: passwordForm.old_password,
      new_password: passwordForm.new_password,
    })
    passwordFormRef.value.resetFields()
    ElMessage.success('密码已更新，请妥善保管新密码')
  } catch {
    // 错误提示由 axios 拦截器统一处理
  } finally {
    passwordSaving.value = false
  }
}

onMounted(syncProfileForm)
</script>

<template>
  <section class="page-shell profile-page">
    <div class="page-heading">
      <span class="eyebrow">ACCOUNT</span>
      <h1>个人中心</h1>
      <p>维护你的联系方式和校园信息，让交易沟通更顺利。</p>
    </div>

    <section v-if="isAppTarget" class="panel mobile-account-panel">
      <div class="section-title-row">
        <div>
          <span class="section-kicker">APP SHORTCUTS</span>
          <h2>手机端快捷入口</h2>
        </div>
        <span class="section-note">也可以从顶部头像菜单进入</span>
      </div>
      <div class="mobile-account-grid">
        <RouterLink to="/my/items" class="mobile-account-link">
          <el-icon><Box /></el-icon>
          <span>我的商品</span>
        </RouterLink>
        <RouterLink to="/my/demands" class="mobile-account-link">
          <el-icon><List /></el-icon>
          <span>我的求购</span>
        </RouterLink>
        <RouterLink to="/me/credit" class="mobile-account-link">
          <el-icon><Star /></el-icon>
          <span>信用与评价</span>
        </RouterLink>
        <RouterLink to="/my/reports" class="mobile-account-link">
          <el-icon><Warning /></el-icon>
          <span>我的举报</span>
        </RouterLink>
        <RouterLink to="/matches" class="mobile-account-link">
          <el-icon><MagicStick /></el-icon>
          <span>智能匹配</span>
        </RouterLink>
        <RouterLink to="/assistant" class="mobile-account-link">
          <el-icon><ChatLineRound /></el-icon>
          <span>交易助手</span>
        </RouterLink>
        <RouterLink v-if="auth.isAdmin" to="/admin" class="mobile-account-link">
          <el-icon><Management /></el-icon>
          <span>管理后台</span>
        </RouterLink>
        <button
          v-if="isNativeApp"
          type="button"
          class="mobile-account-link"
          @click="serverSettingsVisible = true"
        >
          <el-icon><Setting /></el-icon>
          <span>服务器设置</span>
        </button>
      </div>
    </section>

    <div class="profile-layout">
      <aside class="profile-aside panel">
        <div class="profile-card">
          <el-avatar :size="96" :src="mediaUrl(auth.user?.avatar_url) || undefined" class="profile-avatar">
            {{ auth.displayName.slice(0, 1) }}
          </el-avatar>
          <h2>{{ auth.displayName }}</h2>
          <span class="profile-username">@{{ auth.user?.username }}</span>
          <div class="profile-role-row">
            <el-tag :type="auth.isAdmin ? 'warning' : 'success'" effect="light">
              {{ roleLabel }}
            </el-tag>
            <el-tag v-if="auth.user?.campus" type="info" effect="plain">
              {{ auth.user.campus }}
            </el-tag>
          </div>

          <el-upload
            class="avatar-uploader"
            :show-file-list="false"
            :http-request="handleAvatarUpload"
            :disabled="avatarUploading"
            accept="image/jpeg,image/png,image/webp"
          >
            <el-button round :loading="avatarUploading">
              <el-icon><Upload /></el-icon>
              更换头像
            </el-button>
          </el-upload>
          <p class="avatar-hint">支持 JPG / PNG / WebP，单张不超过 5 MB</p>
        </div>

        <div class="profile-facts">
          <div class="profile-fact">
            <span>注册时间</span>
            <strong>{{ formatDate(auth.user?.created_at) }}</strong>
          </div>
          <div class="profile-fact">
            <span>账号状态</span>
            <strong class="status-ok">正常使用</strong>
          </div>
        </div>

        <div class="profile-completion">
          <span class="completion-label">资料完整度</span>
          <div class="completion-list">
            <span
              v-for="item in profileCompletionItems"
              :key="item.label"
              class="completion-item"
              :class="{ done: item.done }"
            >
              <el-icon><CircleCheckFilled /></el-icon>
              {{ item.label }}
            </span>
          </div>
        </div>
      </aside>

      <div class="profile-main">
        <section class="panel profile-section">
          <div class="section-title-row">
            <div>
              <span class="section-kicker">BASIC INFO</span>
              <h2>基本资料</h2>
            </div>
            <span class="section-note">用户名不可修改</span>
          </div>

          <el-form
            ref="profileFormRef"
            :model="profileForm"
            :rules="profileRules"
            label-position="top"
            class="profile-form"
          >
            <div class="form-grid-2">
              <el-form-item label="用户名">
                <el-input :model-value="auth.user?.username || ''" disabled />
              </el-form-item>
              <el-form-item label="昵称" prop="nickname">
                <el-input v-model="profileForm.nickname" maxlength="50" placeholder="展示给其他同学的名字" />
              </el-form-item>
            </div>

            <el-form-item label="邮箱" prop="email">
              <el-input v-model="profileForm.email" maxlength="254" placeholder="用于登录和账号联系" />
            </el-form-item>

            <div class="form-grid-3">
              <el-form-item label="手机号（可选）" prop="phone">
                <el-input v-model="profileForm.phone" maxlength="20" placeholder="方便交易联系" />
              </el-form-item>
              <el-form-item label="学号（可选）" prop="student_id">
                <el-input v-model="profileForm.student_id" maxlength="30" placeholder="选填" />
              </el-form-item>
              <el-form-item label="校区（可选）" prop="campus">
                <el-input v-model="profileForm.campus" maxlength="100" placeholder="例如：东校区" />
              </el-form-item>
            </div>

            <div class="form-actions">
              <el-button @click="syncProfileForm">重置</el-button>
              <el-button type="primary" :loading="profileSaving" @click="saveProfile">
                保存资料
              </el-button>
            </div>
          </el-form>
        </section>

        <section class="panel profile-section">
          <div class="section-title-row">
            <div>
              <span class="section-kicker">SECURITY</span>
              <h2>修改密码</h2>
            </div>
            <span class="section-note">修改后请使用新密码登录</span>
          </div>

          <el-form
            ref="passwordFormRef"
            :model="passwordForm"
            :rules="passwordRules"
            label-position="top"
            class="profile-form"
          >
            <el-form-item label="当前密码" prop="old_password">
              <el-input
                v-model="passwordForm.old_password"
                type="password"
                show-password
                autocomplete="current-password"
                placeholder="输入当前使用的密码"
              />
            </el-form-item>

            <div class="form-grid-2">
              <el-form-item label="新密码" prop="new_password">
                <el-input
                  v-model="passwordForm.new_password"
                  type="password"
                  show-password
                  autocomplete="new-password"
                  placeholder="至少 8 个字符"
                />
              </el-form-item>
              <el-form-item label="确认新密码" prop="confirm_password">
                <el-input
                  v-model="passwordForm.confirm_password"
                  type="password"
                  show-password
                  autocomplete="new-password"
                  placeholder="再次输入新密码"
                />
              </el-form-item>
            </div>

            <div class="form-actions">
              <el-button type="primary" :loading="passwordSaving" @click="savePassword">
                更新密码
              </el-button>
            </div>
          </el-form>
        </section>
      </div>
    </div>

    <AppServerSettings v-model="serverSettingsVisible" />
  </section>
</template>
