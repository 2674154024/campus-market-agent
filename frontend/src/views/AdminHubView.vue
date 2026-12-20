<script setup>
import { useRouter } from 'vue-router'

const router = useRouter()

const entries = [
  {
    name: 'admin-users',
    icon: 'User',
    kicker: 'MEMBERS',
    title: '用户管理',
    description: '查看注册用户，管理账号启用状态与角色权限。',
  },
  {
    name: 'admin-content',
    icon: 'Goods',
    kicker: 'CONTENT',
    title: '内容管理',
    description: '维护分类，管理平台商品与求购需求的展示状态。',
  },
  {
    name: 'admin-reports',
    icon: 'WarningFilled',
    kicker: 'REPORTS',
    title: '举报审核',
    description: '处理用户举报，记录处理结果并联动信用处罚。',
  },
  {
    name: 'admin-risk-reviews',
    icon: 'Warning',
    kicker: 'MODERATION',
    title: '风险复核',
    description: '复核交易助手识别出的高风险内容，保留人工审核记录。',
  },
  {
    name: 'admin-knowledge',
    icon: 'Reading',
    kicker: 'KNOWLEDGE',
    title: '知识文档',
    description: '维护交易规则、流程指引与经验案例，供问答检索使用。',
  },
  {
    name: 'admin-logs',
    icon: 'Tickets',
    kicker: 'AUDIT',
    title: '操作日志',
    description: '查看管理员后台操作记录，支持按动作和关键词检索。',
  },
]
</script>

<template>
  <section class="page-shell admin-page admin-hub-page">
    <div class="page-heading">
      <span class="eyebrow">ADMIN CONSOLE</span>
      <h1>管理后台</h1>
      <p>集中处理用户、内容、举报、知识库与审计记录，保障平台有序运行。</p>
    </div>

    <div class="admin-hub-grid">
      <button
        v-for="entry in entries"
        :key="entry.name"
        type="button"
        class="admin-hub-card panel"
        @click="router.push({ name: entry.name })"
      >
        <span class="admin-hub-icon">
          <el-icon><component :is="entry.icon" /></el-icon>
        </span>
        <span class="admin-hub-copy">
          <small>{{ entry.kicker }}</small>
          <strong>{{ entry.title }}</strong>
          <span>{{ entry.description }}</span>
        </span>
        <el-icon class="admin-hub-arrow"><ArrowRight /></el-icon>
      </button>
    </div>

    <section class="panel admin-hub-note">
      <el-icon><InfoFilled /></el-icon>
      <p>
        用户举报成立或风险复核触发人工处理时，相关操作会自动写入操作日志；知识文档保存后会自动参与交易助手的检索。
      </p>
    </section>
  </section>
</template>
