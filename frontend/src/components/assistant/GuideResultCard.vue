<script setup>
defineProps({
  result: { type: Object, required: true },
})
</script>

<template>
  <div class="assistant-result-block">
    <header class="assistant-result-head">
      <div>
        <span class="section-kicker">TRADE GUIDE</span>
        <h2>{{ result.title }}</h2>
        <p class="assistant-target-line">{{ result.intro }}</p>
      </div>
      <el-tag type="info" effect="plain">操作指南</el-tag>
    </header>

    <div class="assistant-guide-steps">
      <article
        v-for="step in result.steps"
        :key="step.step"
        class="assistant-guide-step"
      >
        <span class="assistant-guide-number">{{ String(step.step).padStart(2, '0') }}</span>
        <div class="assistant-guide-copy">
          <h3>{{ step.title }}</h3>
          <p>{{ step.description }}</p>
          <ul v-if="step.tips?.length">
            <li v-for="tip in step.tips" :key="tip">{{ tip }}</li>
          </ul>
        </div>
      </article>
    </div>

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
