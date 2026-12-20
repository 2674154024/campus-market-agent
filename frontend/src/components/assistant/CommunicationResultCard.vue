<script setup>
import { ElMessage } from 'element-plus'

const props = defineProps({
  result: { type: Object, required: true },
  compact: { type: Boolean, default: false },
})

async function copyText(content) {
  try {
    if (navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(content)
    } else {
      const textarea = document.createElement('textarea')
      textarea.value = content
      textarea.style.position = 'fixed'
      textarea.style.opacity = '0'
      document.body.appendChild(textarea)
      textarea.select()
      document.execCommand('copy')
      document.body.removeChild(textarea)
    }
    ElMessage.success('话术已复制')
  } catch {
    ElMessage.error('复制失败，请手动选择文本复制')
  }
}
</script>

<template>
  <div class="assistant-result-block">
    <header class="assistant-result-head">
      <div>
        <span class="section-kicker">COMMUNICATION</span>
        <h2>沟通建议</h2>
        <p class="assistant-target-line">
          {{ result.viewer_role_label }}视角 · {{ result.scenario_label }} ·
          《{{ result.target.title }}》
        </p>
      </div>
      <el-tag :type="result.llm_used ? 'success' : 'info'" effect="plain">
        {{ result.llm_used ? '大模型生成' : '规则模板' }}
      </el-tag>
    </header>

    <p class="assistant-summary">
      以下话术按不同语气给出，请结合实际情况修改后再发送。
    </p>

    <ul v-if="result.warnings?.length" class="assistant-warning-list">
      <li v-for="warning in result.warnings" :key="warning">{{ warning }}</li>
    </ul>

    <div class="assistant-variants">
      <article
        v-for="variant in result.variants"
        :key="variant.tone"
        class="assistant-variant"
      >
        <div class="assistant-variant-head">
          <strong>{{ variant.tone_label }}</strong>
          <el-button text size="small" @click="copyText(variant.content)">
            <el-icon><CopyDocument /></el-icon>
            复制
          </el-button>
        </div>
        <p class="assistant-variant-text">{{ variant.content }}</p>
      </article>
    </div>

    <section v-if="!compact && result.checklist?.length" class="assistant-subsection">
      <h3>发送前检查</h3>
      <ul class="assistant-check-list">
        <li v-for="item in result.checklist" :key="item">
          <el-icon><CircleCheck /></el-icon>
          <span>{{ item }}</span>
        </li>
      </ul>
    </section>

    <section v-if="result.safety_tips?.length" class="assistant-subsection">
      <h3>安全提醒</h3>
      <ul class="assistant-safety-list">
        <li v-for="tip in result.safety_tips" :key="tip">
          <el-icon><Warning /></el-icon>
          <span>{{ tip }}</span>
        </li>
      </ul>
    </section>
  </div>
</template>
