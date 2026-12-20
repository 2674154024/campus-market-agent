<script setup>
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { isAppTarget } from '@/config/appRuntime'
import AppFooter from './components/AppFooter.vue'
import AppHeader from './components/AppHeader.vue'
import MobileTabBar from './components/MobileTabBar.vue'

const route = useRoute()
const HIDDEN_APP_TAB_ROUTES = new Set([
  'login',
  'register',
  'chat-detail',
  'order-detail',
  'item-create',
  'item-edit',
  'demand-create',
  'demand-edit',
])

const showAppTabBar = computed(
  () => isAppTarget && !HIDDEN_APP_TAB_ROUTES.has(String(route.name || '')),
)
</script>

<template>
  <div class="app-frame" :class="{ 'app-frame-app': isAppTarget }">
    <AppHeader />
    <main
      class="app-main"
      :class="{ 'app-main-with-tabbar': showAppTabBar, 'app-main-target': isAppTarget }"
    >
      <router-view v-slot="{ Component }">
        <transition name="page" mode="out-in">
          <component :is="Component" />
        </transition>
      </router-view>
    </main>
    <AppFooter v-if="!isAppTarget" />
    <MobileTabBar v-if="showAppTabBar" />
  </div>
</template>
