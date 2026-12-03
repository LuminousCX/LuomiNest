/**
 * LuomiNest 前端插件系统公共入口。
 *
 * 导出 loader、贡献点注册中心、类型。
 * 应用启动时调用 cxFrontendPluginLoader.init() 完成发现与激活。
 *
 * 路由集成已收敛到 main.ts 的 syncPluginViewRoutes（监听
 * cxContributionRegistry.registryVersion 自增触发，先 removeRoute 再
 * addRoute 保证同名覆盖与重复调用幂等）。此前的 initPluginRoutes/
 * syncPluginRoutes 因私有判重集合导致"同名覆盖持旧组件"缺陷且已无调用方，
 * 已删除（2026-11-22 B3 批）。
 */

export * from './types'
export { cxContributionRegistry } from './contributions'
export { cxFrontendPluginLoader } from './loader'
