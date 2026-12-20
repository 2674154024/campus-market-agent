<script setup>
import { computed, ref, watch } from 'vue'
import { getUserCredit } from '@/api/credits'
import { listUserReviews } from '@/api/reviews'
import { mediaUrl } from '@/config/appRuntime'
import { CREDIT_LEVEL_META, formatDate } from '@/utils/format'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  userId: { type: Number, default: 0 },
  userName: { type: String, default: '' },
  user: { type: Object, default: null },
})

const emit = defineEmits(['update:modelValue'])

const credit = ref(null)
const reviews = ref([])
const reviewTotal = ref(0)
const loading = ref(false)
const failed = ref(false)

const profile = computed(
  () => props.user || credit.value?.user || null,
)
const displayName = computed(
  () => profile.value?.nickname || profile.value?.username || props.userName || '用户',
)

function close() {
  emit('update:modelValue', false)
}

function levelType(level) {
  return CREDIT_LEVEL_META[level]?.type || 'info'
}

function userInitial(user) {
  return (user?.nickname || user?.username || '用').slice(0, 1)
}

async function load() {
  if (!props.userId) {
    return
  }
  loading.value = true
  failed.value = false
  credit.value = null
  reviews.value = []
  reviewTotal.value = 0
  try {
    const [creditData, reviewData] = await Promise.all([
      getUserCredit(props.userId),
      listUserReviews(props.userId, { page: 1, page_size: 5 }),
    ])
    credit.value = creditData
    reviews.value = reviewData.items || []
    reviewTotal.value = reviewData.pagination?.total || 0
  } catch {
    failed.value = true
    credit.value = null
    reviews.value = []
  } finally {
    loading.value = false
  }
}

watch(
  () => [props.modelValue, props.userId],
  ([visible]) => {
    if (visible) {
      load()
    }
  },
)
</script>

<template>
  <el-dialog
    :model-value="modelValue"
    title="用户资料"
    width="min(620px, 92vw)"
    destroy-on-close
    @update:model-value="emit('update:modelValue', $event)"
  >
    <div v-loading="loading" class="reputation-dialog">
      <template v-if="profile">
        <h3 class="reputation-section-title">基本信息</h3>
        <div class="user-profile">
          <el-avatar :size="62" :src="mediaUrl(profile.avatar_url) || undefined" :alt="displayName">
            {{ userInitial(profile) }}
          </el-avatar>
          <div class="user-profile-copy">
            <div class="user-profile-title">
              <h3>{{ displayName }}</h3>
              <span class="user-profile-badge">校园用户</span>
            </div>
            <p>
              <span>@{{ profile.username }}</span>
              <span aria-hidden="true">·</span>
              <span>{{ profile.campus || '校内同学' }}</span>
            </p>
          </div>
        </div>
      </template>

      <template v-if="credit">
        <h3 class="reputation-section-title">信用与评价</h3>
        <div class="reputation-summary">
          <div class="reputation-score">
            <span>信用分</span>
            <strong>{{ credit.score }}</strong>
            <el-tag :type="levelType(credit.level)" effect="light">{{ credit.level }}</el-tag>
          </div>
          <div class="reputation-stats">
            <div>
              <span>完成订单</span>
              <strong>{{ credit.completed_orders }}</strong>
            </div>
            <div>
              <span>取消订单</span>
              <strong>{{ credit.canceled_orders }}</strong>
            </div>
            <div>
              <span>收到评价</span>
              <strong>{{ credit.reviews_received }}</strong>
            </div>
            <div>
              <span>平均评分</span>
              <strong>
                {{ credit.average_rating === null || credit.average_rating === undefined
                  ? '暂无'
                  : credit.average_rating.toFixed(1) }}
              </strong>
            </div>
            <div>
              <span>被举报成立</span>
              <strong>{{ credit.reports_upheld }}</strong>
            </div>
          </div>
        </div>

        <div class="reputation-reviews">
          <div class="reputation-reviews-head">
            <h3>最近评价</h3>
            <span>共 {{ reviewTotal }} 条</span>
          </div>
          <ul v-if="reviews.length" class="reputation-review-list">
            <li v-for="review in reviews" :key="review.id">
              <div class="reputation-review-head">
                <div class="reputation-reviewer">
                  <el-avatar :size="30" :src="mediaUrl(review.reviewer?.avatar_url) || undefined">
                    {{ userInitial(review.reviewer) }}
                  </el-avatar>
                  <strong>{{ review.reviewer?.nickname || review.reviewer?.username }}</strong>
                </div>
                <div class="reputation-review-meta">
                  <el-rate :model-value="review.rating" disabled />
                  <span>{{ formatDate(review.created_at) }}</span>
                </div>
              </div>
              <p>{{ review.content || '未填写评价内容' }}</p>
            </li>
          </ul>
          <el-empty v-else :image-size="70" description="暂无评价" />
        </div>
      </template>

      <el-empty
        v-else-if="failed"
        :image-size="70"
        description="信用信息暂时无法加载"
      >
        <el-button type="primary" @click="load">重试</el-button>
      </el-empty>
    </div>

    <template #footer>
      <el-button @click="close">关闭</el-button>
    </template>
  </el-dialog>
</template>
