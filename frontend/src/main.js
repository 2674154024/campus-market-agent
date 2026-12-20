import { createApp } from 'vue'
import { createPinia } from 'pinia'
import ElementPlus from 'element-plus'
import zhCn from 'element-plus/es/locale/lang/zh-cn'
import * as ElementPlusIconsVue from '@element-plus/icons-vue'
import 'element-plus/dist/index.css'

import { Capacitor } from '@capacitor/core'
import { App as CapacitorApp } from '@capacitor/app'
import { StatusBar, Style } from '@capacitor/status-bar'
import App from './App.vue'
import router from './router'
import { TOKEN_KEY, USER_KEY } from './api/http'
import { isAppTarget, isNativeApp } from './config/appRuntime'
import { useAuthStore } from './stores/auth'
import './styles/main.css'
import './styles/agents.css'

if (isAppTarget) {
  document.documentElement.classList.add('app-target')
}

const app = createApp(App)

for (const [key, component] of Object.entries(ElementPlusIconsVue)) {
  app.component(key, component)
}

const pinia = createPinia()
app.use(pinia)
app.use(router)
app.use(ElementPlus, { locale: zhCn })

const auth = useAuthStore(pinia)
window.addEventListener('storage', (event) => {
  if (event.key !== null && event.key !== TOKEN_KEY && event.key !== USER_KEY) {
    return
  }
  const hadToken = Boolean(auth.token)
  const previousUserId = auth.user?.id
  auth.syncFromStorage()

  if (!auth.token) {
    if (router.currentRoute.value.meta.requiresAuth) {
      router.replace({
        name: 'login',
        query: { redirect: router.currentRoute.value.fullPath },
      })
    }
    return
  }

  if (!hadToken || previousUserId !== auth.user?.id) {
    window.location.reload()
  }
})

async function setupNativeApp() {
  if (!isNativeApp) {
    return
  }
  try {
    // Style.Light 表示浅色背景使用深色图标；Style.Dark 是深色背景使用浅色图标。
    await StatusBar.setStyle({ style: Style.Light })
    if (Capacitor.getPlatform() === 'android') {
      await StatusBar.setBackgroundColor({ color: '#f7f2e9' })
      await StatusBar.setOverlaysWebView({ overlay: false })
    }
    CapacitorApp.addListener('backButton', ({ canGoBack }) => {
      if (canGoBack) {
        window.history.back()
      } else if (router.currentRoute.value.name !== 'home') {
        router.push({ name: 'home' })
      } else {
        CapacitorApp.exitApp()
      }
    })
  } catch (error) {
    console.warn('App 原生能力初始化失败', error)
  }
}

void setupNativeApp()
app.mount('#app')
