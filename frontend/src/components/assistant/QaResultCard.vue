<script setup>
const props = defineProps({
  result: { type: Object, required: true },
})

function sourceScore(score) {
  const value = Number(score)
  if (!Number.isFinite(value)) {
    return '—'
  }
  return `${Math.round(Math.max(0, Math.min(1, value)) * 100)}%`
}
</script>

<template>
  <div class="assistant-result-block">
    <header class="assistant-result-head">
      <div>
        <span class="section-kicker">KNOWLEDGE QA</span>
        <h2>知识问答</h2>
        <p class="assistant-target-line">
          {{ result.mode === 'llm' ? '大模型结合知识库回答' : '知识库检索回答' }}
        </p>
      </div>
      <el-tag :type="result.mode === 'llm' ? 'success' : 'info'" effect="plain">
        {{ result.mode === 'llm' ? '大模型 + 知识库' : '规则检索' }}
      </el-tag>
    </header>

    <ul v-if="result.warnings?.length" class="assistant-warning-list">
      <li v-for="warning in result.warnings" :key="warning">{{ warning }}</li>
    </ul>

    <div class="assistant-qa-answer">{{ result.answer }}</div>

    <section v-if="result.sources?.length" class="assistant-subsection">
      <h3>参考来源</h3>
      <div class="assistant-source-list">
        <article
          v-for="source in result.sources"
          :key="source.chunk_id"
          class="assistant-source"
        >
          <div class="assistant-source-head">
            <strong>{{ source.document }} · {{ source.section }}</strong>
            <span>相关度 {{ sourceScore(source.score) }}</span>
          </div>
          <p>{{ source.excerpt }}</p>
        </article>
      </div>
    </section>
  </div>
</template>
