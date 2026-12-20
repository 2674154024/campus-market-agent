<script setup>
import { computed, reactive, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { createReport } from '@/api/reports'
import { uploadImage } from '@/api/uploads'
import { mediaUrl } from '@/config/appRuntime'
import { REPORT_TARGET_LABELS, REPORT_REASON_OPTIONS } from '@/utils/format'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  targetType: { type: String, default: 'item' },
  targetId: { type: Number, default: 0 },
  targetTitle: { type: String, default: '' },
})

const emit = defineEmits(['update:modelValue', 'submitted'])

const form = reactive({
  reason: '',
  description: '',
  evidence_urls: [],
})
const submitting = ref(false)
const uploading = ref(false)

const targetLabel = computed(() => REPORT_TARGET_LABELS[props.targetType] || '内容')
const title = computed(() => `举报${targetLabel.value}`)

function close() {
  emit('update:modelValue', false)
}

function reset() {
  form.reason = ''
  form.description = ''
  form.evidence_urls = []
}

watch(
  () => props.modelValue,
  (visible) => {
    if (visible) {
      reset()
    }
  },
)

async function handleEvidenceUpload(options) {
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
  if (form.evidence_urls.length >= 3) {
    ElMessage.warning('举报证据最多上传 3 张')
    options.onError?.(new Error('图片数量超限'))
    return
  }

  uploading.value = true
  try {
    const result = await uploadImage(file)
    form.evidence_urls.push(result.url)
    options.onSuccess?.(result)
    ElMessage.success('证据图片上传成功')
  } catch (error) {
    options.onError?.(error)
  } finally {
    uploading.value = false
  }
}

function removeEvidence(index) {
  form.evidence_urls.splice(index, 1)
}

async function submit() {
  if (!form.reason) {
    ElMessage.warning('请选择举报原因')
    return
  }
  if (!form.description.trim()) {
    ElMessage.warning('请填写举报说明')
    return
  }
  if (!props.targetId) {
    ElMessage.warning('举报对象无效')
    return
  }

  submitting.value = true
  try {
    await createReport({
      target_type: props.targetType,
      target_id: props.targetId,
      reason: form.reason,
      description: form.description.trim(),
      evidence_urls: form.evidence_urls,
    })
    ElMessage.success('举报已提交，管理员会尽快处理')
    emit('submitted')
    close()
  } catch {
    // 错误提示由 axios 拦截器统一处理
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <el-dialog
    :model-value="modelValue"
    :title="title"
    width="min(540px, 92vw)"
    destroy-on-close
    @update:model-value="emit('update:modelValue', $event)"
  >
    <div class="report-target">
      <span>举报对象</span>
      <strong>{{ targetTitle || `${targetLabel} #${targetId}` }}</strong>
    </div>

    <el-form label-position="top" class="report-form" @submit.prevent>
      <el-form-item label="举报原因" required>
        <el-select v-model="form.reason" placeholder="请选择举报原因">
          <el-option
            v-for="reason in REPORT_REASON_OPTIONS"
            :key="reason"
            :label="reason"
            :value="reason"
          />
        </el-select>
      </el-form-item>

      <el-form-item label="情况说明" required>
        <el-input
          v-model="form.description"
          type="textarea"
          :rows="4"
          maxlength="1000"
          show-word-limit
          placeholder="请描述具体问题，便于管理员核实处理"
        />
      </el-form-item>

      <el-form-item label="证据图片（可选，最多 3 张）">
        <div class="report-evidence-list">
          <div
            v-for="(url, index) in form.evidence_urls"
            :key="url"
            class="report-evidence-item"
          >
            <img :src="mediaUrl(url)" alt="举报证据" />
            <button type="button" aria-label="移除证据" @click="removeEvidence(index)">
              <el-icon><Close /></el-icon>
            </button>
          </div>
          <el-upload
            v-if="form.evidence_urls.length < 3"
            :show-file-list="false"
            accept="image/jpeg,image/png,image/webp"
            :http-request="handleEvidenceUpload"
          >
            <div class="report-evidence-add" :class="{ uploading }">
              <el-icon><Plus /></el-icon>
              <span>{{ uploading ? '上传中' : '添加证据' }}</span>
            </div>
          </el-upload>
        </div>
      </el-form-item>
    </el-form>

    <p class="report-tip">
      <el-icon><InfoFilled /></el-icon>
      请如实提供信息，恶意举报可能影响你的信用记录。
    </p>

    <template #footer>
      <el-button @click="close">取消</el-button>
      <el-button type="primary" :loading="submitting" @click="submit">提交举报</el-button>
    </template>
  </el-dialog>
</template>
