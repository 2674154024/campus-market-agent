<script setup>
import { computed, reactive, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { createOrder } from '@/api/orders'
import { listMyDemands } from '@/api/demands'
import { mediaUrl } from '@/config/appRuntime'
import { conditionLabel, formatBudget, formatPrice } from '@/utils/format'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  item: { type: Object, default: null },
})

const emit = defineEmits(['update:modelValue', 'created'])

const form = reactive({
  quantity: 1,
  demand_id: null,
  trade_location: '',
  remark: '',
})
const demands = ref([])
const loadingDemands = ref(false)
const submitting = ref(false)

const coverImage = computed(() => mediaUrl(props.item?.image_urls?.[0] || ''))
const sellerName = computed(
  () => props.item?.seller?.nickname || props.item?.seller?.username || '同学',
)
const maxQuantity = computed(() => Math.max(1, Number(props.item?.quantity || 1)))
const totalAmount = computed(() => Number(props.item?.price || 0) * Number(form.quantity || 0))

function close() {
  emit('update:modelValue', false)
}

async function loadDemands() {
  loadingDemands.value = true
  try {
    const result = await listMyDemands({ status: 'open', page: 1, page_size: 50 })
    demands.value = result.items || []
  } catch {
    demands.value = []
  } finally {
    loadingDemands.value = false
  }
}

function resetForm() {
  form.quantity = 1
  form.demand_id = null
  form.trade_location = props.item?.location || ''
  form.remark = ''
}

watch(
  () => props.modelValue,
  (visible) => {
    if (visible) {
      resetForm()
      loadDemands()
    }
  },
)

async function submit() {
  if (!props.item) {
    return
  }
  if (!Number.isInteger(form.quantity) || form.quantity < 1) {
    ElMessage.warning('请填写正确的购买数量')
    return
  }
  if (form.quantity > Number(props.item.quantity)) {
    ElMessage.warning('购买数量不能超过当前库存')
    return
  }

  submitting.value = true
  try {
    const order = await createOrder({
      item_id: props.item.id,
      quantity: form.quantity,
      demand_id: form.demand_id || null,
      trade_location: form.trade_location.trim() || null,
      remark: form.remark.trim() || null,
    })
    ElMessage.success('下单成功，等待卖家确认')
    emit('created', order)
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
    title="下单购买"
    width="min(540px, 92vw)"
    destroy-on-close
    @update:model-value="emit('update:modelValue', $event)"
  >
    <div v-if="item" class="purchase-item">
      <div class="purchase-cover">
        <img v-if="coverImage" :src="coverImage" :alt="item.title" />
        <div v-else class="cover-placeholder">
          <el-icon><Picture /></el-icon>
        </div>
      </div>
      <div class="purchase-item-copy">
        <strong>{{ item.title }}</strong>
        <span>{{ conditionLabel(item.condition) }} · {{ sellerName }}</span>
        <div class="purchase-price">
          <b>¥{{ formatPrice(item.price) }}</b>
          <small>库存 {{ item.quantity }} 件</small>
        </div>
      </div>
    </div>

    <el-form label-position="top" class="purchase-form" @submit.prevent>
      <el-form-item label="购买数量" required>
        <el-input-number
          v-model="form.quantity"
          :min="1"
          :max="maxQuantity"
          :step="1"
          step-strictly
        />
        <span class="purchase-total">合计 ¥{{ formatPrice(totalAmount) }}</span>
      </el-form-item>

      <el-form-item label="关联我的求购需求（可选）">
        <el-select
          v-model="form.demand_id"
          clearable
          :loading="loadingDemands"
          placeholder="选择一条求购需求，便于生成信用记录与匹配说明"
        >
          <el-option
            v-for="demand in demands"
            :key="demand.id"
            :label="`${demand.title} · ${formatBudget(demand.budget_min, demand.budget_max)}`"
            :value="demand.id"
          />
        </el-select>
      </el-form-item>

      <el-form-item label="交易地点">
        <el-input
          v-model="form.trade_location"
          maxlength="100"
          placeholder="例如：东区图书馆门口"
        />
      </el-form-item>

      <el-form-item label="备注">
        <el-input
          v-model="form.remark"
          type="textarea"
          :rows="3"
          maxlength="300"
          show-word-limit
          placeholder="例如：希望周末下午交易，可当面验货"
        />
      </el-form-item>
    </el-form>

    <p class="purchase-note">
      <el-icon><InfoFilled /></el-icon>
      下单后将等待卖家确认；卖家接受订单后才会扣减库存，请通过订单会话沟通交付细节。
    </p>

    <template #footer>
      <el-button @click="close">取消</el-button>
      <el-button type="primary" :loading="submitting" @click="submit">
        提交订单
      </el-button>
    </template>
  </el-dialog>
</template>
