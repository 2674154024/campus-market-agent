export const CONDITION_LABELS = {
  new: '全新',
  like_new: '几乎全新',
  good: '成色良好',
  fair: '有使用痕迹',
}

export const CONDITION_OPTIONS = Object.entries(CONDITION_LABELS).map(([value, label]) => ({
  value,
  label,
}))

export const SORT_OPTIONS = [
  { value: 'latest', label: '最新发布' },
  { value: 'price_asc', label: '价格从低到高' },
  { value: 'price_desc', label: '价格从高到低' },
]

export const DEMAND_SORT_OPTIONS = [
  { value: 'latest', label: '最新发布' },
  { value: 'budget_asc', label: '预算从低到高' },
  { value: 'budget_desc', label: '预算从高到低' },
]

export function conditionLabel(value) {
  return CONDITION_LABELS[value] || value || '—'
}

export function formatPrice(value) {
  const amount = Number(value)
  return Number.isFinite(amount) ? amount.toFixed(2) : '0.00'
}

export function formatBudget(min, max) {
  const low = min === null || min === undefined || min === '' ? null : Number(min)
  const high = max === null || max === undefined || max === '' ? null : Number(max)
  const validLow = Number.isFinite(low) ? low : null
  const validHigh = Number.isFinite(high) ? high : null

  if (validLow === null && validHigh === null) {
    return '预算面议'
  }
  if (validLow !== null && validHigh !== null) {
    return validLow === validHigh
      ? `预算 ¥${formatPrice(validLow)}`
      : `预算 ¥${formatPrice(validLow)} – ¥${formatPrice(validHigh)}`
  }
  if (validLow !== null) {
    return `预算 ¥${formatPrice(validLow)} 起`
  }
  return `预算 ¥${formatPrice(validHigh)} 以内`
}

function toDate(value) {
  if (!value) {
    return null
  }
  let input = value
  if (
    typeof input === 'string'
    && /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?$/.test(input)
  ) {
    input = `${input}Z`
  }
  const date = new Date(input)
  return Number.isNaN(date.getTime()) ? null : date
}

export function formatDate(value) {
  const date = toDate(value)
  if (!date) {
    return '—'
  }
  return new Intl.DateTimeFormat('zh-CN', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).format(date)
}

export function formatDateTime(value) {
  const date = toDate(value)
  if (!date) {
    return '—'
  }
  return new Intl.DateTimeFormat('zh-CN', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  }).format(date)
}

export const ORDER_STATUS_META = {
  pending: { label: '待卖家确认', type: 'warning' },
  accepted: { label: '交易中', type: 'primary' },
  completed: { label: '已完成', type: 'success' },
  canceled: { label: '已取消', type: 'info' },
  rejected: { label: '已拒绝', type: 'danger' },
}

export const ORDER_STATUS_OPTIONS = Object.entries(ORDER_STATUS_META).map(([value, meta]) => ({
  value,
  label: meta.label,
}))

export const ORDER_ROLE_OPTIONS = [
  { value: '', label: '全部订单' },
  { value: 'buyer', label: '我买到的' },
  { value: 'seller', label: '我卖出的' },
]

export const ORDER_ACTION_LABELS = {
  accept: '接受订单',
  reject: '拒绝订单',
  complete: '确认完成',
  cancel: '取消订单',
}

export function orderStatusMeta(status) {
  return ORDER_STATUS_META[status] || { label: status || '未知状态', type: 'info' }
}

export const REPORT_TARGET_LABELS = {
  item: '商品',
  demand: '需求',
  user: '用户',
  order: '订单',
}

export const REPORT_STATUS_META = {
  pending: { label: '待处理', type: 'warning' },
  upheld: { label: '举报成立', type: 'danger' },
  rejected: { label: '举报不成立', type: 'info' },
}

export const REPORT_STATUS_OPTIONS = Object.entries(REPORT_STATUS_META).map(([value, meta]) => ({
  value,
  label: meta.label,
}))

export function reportStatusMeta(status) {
  return REPORT_STATUS_META[status] || { label: status || '未知状态', type: 'info' }
}

export const REPORT_REASON_OPTIONS = [
  '疑似虚假描述',
  '疑似违禁物品',
  '疑似诈骗或诱导站外交易',
  '疑似骚扰或不当言论',
  '其他不当内容',
]

export const CREDIT_LEVEL_META = {
  信用优秀: { type: 'success' },
  信用良好: { type: 'success' },
  信用一般: { type: 'warning' },
  信用较低: { type: 'danger' },
}
