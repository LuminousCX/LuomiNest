import { createApp } from 'vue'
import { createPinia } from 'pinia'
import { watch, type ComponentInternalInstance } from 'vue'
import App from './App.vue'
import router from './router'
import { i18n } from './i18n'
import SegmentTabs from './components/common/SegmentTabs.vue'
import { useLocaleStore } from './stores/locale'
import { cxFrontendPluginLoader, cxContributionRegistry } from './plugins'
import { createLuomiNestRendererLogger } from './utils/logger'
import './styles/main.css'

const logger = createLuomiNestRendererLogger('App')

const app = createApp(App)
const pinia = createPinia()

app.use(pinia)
app.use(router)
app.use(i18n)

// 全局注册胶囊分段器（vue-bits RubberSegment 移植）：页面级主 tab（size=lg）/ 面板小切换（size=sm）
app.component('SegmentTabs', SegmentTabs)

// 全局错误兜底（B7）：捕获组件渲染/生命周期/watcher 中的未处理异常，仅记录日志不抛出。
// window 层 'error' / 'unhandledrejection' 兜底已由 utils/logger.ts 的
// installGlobalErrorHandlers 统一注册，此处不要重复挂载。
app.config.errorHandler = (err, instance, info) => {
  // 组件 trace：优先组件显式 name，其次 SFC 编译期注入的 __name
  const comp = (instance as ComponentInternalInstance | null)?.type as
    | { name?: string; __name?: string }
    | undefined
  const where = comp ? ` @ <${comp.name ?? comp.__name ?? 'Anonymous'}>` : ''
  logger.error(
    'Unhandled Vue error:',
    err instanceof Error ? err.stack || err.message : err,
    `(${info})${where}`
  )
}

// 初始化语言偏好：同步 <html lang> 与 vue-i18n locale，并异步读取 IPC 权威配置
useLocaleStore(pinia)

// 本模块已注册到 router 的插件路由 name 集合（判重与注销用）
const _registeredPluginRouteNames = new Set<string>()

/**
 * 幂等同步插件视图路由（替代 plugins/index.ts 的 initPluginRoutes + syncPluginRoutes 双路径）。
 *
 * 不直接复用 syncPluginRoutes 的原因：其 addRoute 前的判重依赖该模块私有的
 * _registeredRouteNames 集合，同名视图"原位覆盖"（registerView 去重路径替换条目，
 * fullName 不变）时集合里已有该 name，会跳过 addRoute，router 将持续持有旧组件；
 * 而 plugins/index.ts 不在本次可修改文件范围内。故在调用侧按 route name 判重实现
 * 幂等（addRoute 前若 router 已有同名路由则先 removeRoute），保证：
 * 1. 同名覆盖后 router 持有的是新组件；
 * 2. 任意次重复调用都不会对同一 name 重复 addRoute（重复注册路径由此消除）。
 */
const syncPluginViewRoutes = (): void => {
  const desiredNames = new Set<string>()
  for (const route of cxContributionRegistry.getAllViewRoutes()) {
    const name = route.name as string
    desiredNames.add(name)
    if (router.hasRoute(name)) router.removeRoute(name)
    router.addRoute(route)
    _registeredPluginRouteNames.add(name)
  }
  // 注销已不存在的视图对应的路由
  for (const name of [..._registeredPluginRouteNames]) {
    if (!desiredNames.has(name)) {
      if (router.hasRoute(name)) router.removeRoute(name)
      _registeredPluginRouteNames.delete(name)
    }
  }
}

// 初始化前端插件系统：发现 builtin 插件 → 激活未禁用的 → 注册贡献的路由
;(async () => {
  try {
    await cxFrontendPluginLoader.init()
    syncPluginViewRoutes()
    // 监听贡献点版本号：视图注册/同名覆盖/注销均会使 registryVersion 自增
    //（同名覆盖不改变 pluginViews.length，watch length 会漏掉覆盖事件）
    watch(
      () => cxContributionRegistry.registryVersion.value,
      () => syncPluginViewRoutes()
    )
  } catch (e) {
    logger.error('Frontend plugin system init failed:', e)
  }
})()

app.mount('#app')
