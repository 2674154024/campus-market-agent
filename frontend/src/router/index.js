import { createRouter, createWebHistory } from 'vue-router'
import { ElMessage } from 'element-plus'
import { useAuthStore } from '@/stores/auth'

const routes = [
  {
    path: '/',
    name: 'home',
    component: () => import('@/views/HomeView.vue'),
  },
  {
    path: '/demands',
    name: 'demand-list',
    component: () => import('@/views/DemandListView.vue'),
  },
  {
    path: '/demands/new',
    name: 'demand-create',
    component: () => import('@/views/DemandFormView.vue'),
    meta: { requiresAuth: true },
  },
  {
    path: '/demands/:id(\\d+)/edit',
    name: 'demand-edit',
    component: () => import('@/views/DemandFormView.vue'),
    meta: { requiresAuth: true },
  },
  {
    path: '/demands/:id(\\d+)',
    name: 'demand-detail',
    component: () => import('@/views/DemandDetailView.vue'),
  },
  {
    path: '/my/demands',
    name: 'my-demands',
    component: () => import('@/views/MyDemandsView.vue'),
    meta: { requiresAuth: true },
  },
  {
    path: '/orders',
    name: 'orders',
    component: () => import('@/views/OrdersView.vue'),
    meta: { requiresAuth: true },
  },
  {
    path: '/orders/:id(\\d+)',
    name: 'order-detail',
    component: () => import('@/views/OrderDetailView.vue'),
    meta: { requiresAuth: true },
  },
  {
    path: '/messages',
    name: 'messages',
    component: () => import('@/views/MessagesView.vue'),
    meta: { requiresAuth: true },
  },
  {
    path: '/messages/:id(\\d+)',
    name: 'chat-detail',
    component: () => import('@/views/ChatView.vue'),
    meta: { requiresAuth: true },
  },
  {
    path: '/my/reports',
    name: 'my-reports',
    component: () => import('@/views/MyReportsView.vue'),
    meta: { requiresAuth: true },
  },
  {
    path: '/me/credit',
    name: 'credit',
    component: () => import('@/views/CreditView.vue'),
    meta: { requiresAuth: true },
  },
  {
    path: '/matches',
    name: 'match-center',
    component: () => import('@/views/MatchCenterView.vue'),
    meta: { requiresAuth: true },
  },
  {
    path: '/assistant',
    name: 'assistant',
    component: () => import('@/views/AssistantView.vue'),
    meta: { requiresAuth: true },
  },
  {
    path: '/items/new',
    name: 'item-create',
    component: () => import('@/views/ItemFormView.vue'),
    meta: { requiresAuth: true },
  },
  {
    path: '/items/:id(\\d+)/edit',
    name: 'item-edit',
    component: () => import('@/views/ItemFormView.vue'),
    meta: { requiresAuth: true },
  },
  {
    path: '/items/:id(\\d+)',
    name: 'item-detail',
    component: () => import('@/views/ItemDetailView.vue'),
  },
  {
    path: '/my/items',
    name: 'my-items',
    component: () => import('@/views/MyItemsView.vue'),
    meta: { requiresAuth: true },
  },
  {
    path: '/me',
    name: 'profile',
    component: () => import('@/views/ProfileView.vue'),
    meta: { requiresAuth: true },
  },
  {
    path: '/admin',
    name: 'admin-hub',
    component: () => import('@/views/AdminHubView.vue'),
    meta: { requiresAuth: true, requiresAdmin: true },
  },
  {
    path: '/admin/content',
    name: 'admin-content',
    component: () => import('@/views/AdminContentView.vue'),
    meta: { requiresAuth: true, requiresAdmin: true },
  },
  {
    path: '/admin/reports',
    name: 'admin-reports',
    component: () => import('@/views/AdminReportsView.vue'),
    meta: { requiresAuth: true, requiresAdmin: true },
  },
  {
    path: '/admin/knowledge',
    name: 'admin-knowledge',
    component: () => import('@/views/AdminKnowledgeView.vue'),
    meta: { requiresAuth: true, requiresAdmin: true },
  },
  {
    path: '/admin/logs',
    name: 'admin-logs',
    component: () => import('@/views/AdminLogsView.vue'),
    meta: { requiresAuth: true, requiresAdmin: true },
  },
  {
    path: '/admin/users',
    name: 'admin-users',
    component: () => import('@/views/AdminUsersView.vue'),
    meta: { requiresAuth: true, requiresAdmin: true },
  },
  {
    path: '/admin/risk-reviews',
    name: 'admin-risk-reviews',
    component: () => import('@/views/AdminRiskReviewsView.vue'),
    meta: { requiresAuth: true, requiresAdmin: true },
  },
  {
    path: '/login',
    name: 'login',
    component: () => import('@/views/LoginView.vue'),
    meta: { guestOnly: true },
  },
  {
    path: '/register',
    name: 'register',
    component: () => import('@/views/RegisterView.vue'),
    meta: { guestOnly: true },
  },
  {
    path: '/:pathMatch(.*)*',
    redirect: '/',
  },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
  scrollBehavior(to, from, savedPosition) {
    if (savedPosition) {
      return savedPosition
    }
    return { top: 0 }
  },
})

router.beforeEach(async (to) => {
  const auth = useAuthStore()
  await auth.ensureReady()

  if (to.meta.requiresAuth && !auth.isAuthenticated) {
    return { name: 'login', query: { redirect: to.fullPath } }
  }

  if (to.meta.requiresAdmin && !auth.isAdmin) {
    ElMessage.warning('需要管理员权限才能访问该页面')
    return { name: 'home' }
  }

  if (to.meta.guestOnly && auth.isAuthenticated) {
    return { name: 'home' }
  }

  return true
})

export default router
