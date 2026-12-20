<script setup>
import { computed } from 'vue'
import { mediaUrl } from '@/config/appRuntime'
import { conditionLabel, formatPrice } from '@/utils/format'

const props = defineProps({
  item: {
    type: Object,
    required: true,
  },
})

const cover = computed(() => mediaUrl(props.item.image_urls?.[0] || ''))
const sellerName = computed(() => props.item.seller?.nickname || props.item.seller?.username || '同学')
</script>

<template>
  <RouterLink :to="{ name: 'item-detail', params: { id: item.id } }" class="item-card">
    <div class="item-cover">
      <img v-if="cover" :src="cover" :alt="item.title" loading="lazy" />
      <div v-else class="cover-placeholder">
        <el-icon><Picture /></el-icon>
        <span>{{ item.category?.name || '闲置好物' }}</span>
      </div>
      <span class="condition-pill">{{ conditionLabel(item.condition) }}</span>
    </div>

    <div class="item-body">
      <div class="item-category">{{ item.category?.name || '未分类' }}</div>
      <h3 class="item-title">{{ item.title }}</h3>
      <div class="price-line">
        <span class="price">¥{{ formatPrice(item.price) }}</span>
        <span v-if="item.original_price" class="original-price">
          ¥{{ formatPrice(item.original_price) }}
        </span>
      </div>
      <div class="item-meta">
        <span>
          <el-icon><Location /></el-icon>
          {{ item.location || '校内面交' }}
        </span>
        <span class="seller-name">{{ sellerName }}</span>
      </div>
      <div v-if="item.tags?.length" class="item-tags">
        <span v-for="tag in item.tags.slice(0, 3)" :key="tag">#{{ tag }}</span>
      </div>
    </div>
  </RouterLink>
</template>
