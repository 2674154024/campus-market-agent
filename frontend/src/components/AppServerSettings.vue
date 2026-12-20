<script setup>
import { computed, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import {
  DEFAULT_SERVER_ORIGIN,
  getServerOrigin,
  normalizeServerOrigin,
  setServerOrigin,
} from '@/config/appRuntime'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
})
const emit = defineEmits(['update:modelValue'])

const visible = computed({
  get: () => props.modelValue,
  set: (value) => emit('update:modelValue', value),
})
const server = ref('')
const testing = ref(false)
const statusText = ref('')
const statusOk = ref(false)

watch(
  () => props.modelValue,
  (opened) => {
    if (opened) {
      server.value = getServerOrigin() || DEFAULT_SERVER_ORIGIN
      statusText.value = ''
      statusOk.value = false
    }
  },
)

async function testConnection() {
  const origin = normalizeServerOrigin(server.value)
  if (!origin) {
    ElMessage.warning('请输入正确的服务器地址')
    return
  }
  testing.value = true
  statusText.value = ''
  try {
    const controller = new AbortController()
    const timer = window.setTimeout(() => controller.abort(), 5000)
    const response = await fetch(`${origin}/api/health`, { signal: controller.signal })
    window.clearTimeout(timer)
    const payload = response.ok ? await response.json() : null
    if (!payload?.success) {
      throw new Error('health check failed')
    }
    statusOk.value = true
    statusText.value = '连接成功，可以保存使用'
  } catch {
    statusOk.value = false
    statusText.value = '连接失败，请检查服务器地址、电脑端后端和局域网'
  } finally {
    testing.value = false
  }
}

function useDefault() {
  server.value = DEFAULT_SERVER_ORIGIN
  statusText.value = ''
  statusOk.value = false
}

function save() {
  const origin = normalizeServerOrigin(server.value)
  if (!origin) {
    ElMessage.warning('请输入正确的服务器地址')
    return
  }
  if (!setServerOrigin(origin)) {
    ElMessage.error('服务器地址保存失败')
    return
  }
  visible.value = false
  ElMessage.success('服务器地址已保存')
  window.location.reload()
}
</script>

<template>
  <el-dialog
    v-model="visible"
    title="App 服务器设置"
    width="min(92vw, 520px)"
    align-center
    append-to-body
  >
    <p class="server-settings-tip">
      填写运行后端服务的电脑地址。手机与电脑需要连接同一个 Wi-Fi；Android 模拟器使用
      <code>http://10.0.2.2:8000</code>。
    </p>
    <el-form label-position="top" @submit.prevent="testConnection">
      <el-form-item label="服务器地址">
        <el-input
          v-model="server"
          size="large"
          placeholder="http://192.168.1.10:8000"
          clearable
          @keyup.enter="testConnection"
        />
      </el-form-item>
    </el-form>
    <p v-if="statusText" class="server-settings-status" :class="{ 'is-ok': statusOk }">
      {{ statusText }}
    </p>
    <template #footer>
      <div class="server-settings-actions">
        <el-button text @click="useDefault">使用默认地址</el-button>
        <div>
          <el-button :loading="testing" @click="testConnection">测试连接</el-button>
          <el-button type="primary" :loading="testing" @click="save">保存并重载</el-button>
        </div>
      </div>
    </template>
  </el-dialog>
</template>
