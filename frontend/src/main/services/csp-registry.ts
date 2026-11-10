/**
 * CSP 统一注册点（安全修复：主窗/桌宠 onHeadersReceived 互相覆盖）。
 *
 * 问题：Electron 的 webRequest.onHeadersReceived 每个 session 每个事件
 * 仅支持一个监听器，主窗（index.ts）与桌宠（desktop-pet.ts）各自注册时
 * 后注册者覆盖前者——打包版主窗实际拿到的是桌宠那份更宽的 CSP。
 *
 * 方案：webContents.id → CSP 注册表 + default session 上单点注册
 * onHeadersReceived，按 sender 的 webContentsId 分发各窗口自己的 CSP 内容
 * （主窗/桌宠两份 CSP_PROD 的内容差异原样保留，本批不评判）；
 * 未注册的 webContents（如浏览器标签页走独立 partition）不动 CSP 头。
 */
import { session } from 'electron'
import { createLuomiNestLogger } from './luomi-logger'

const logger = createLuomiNestLogger('Csp')

/** webContents.id → 该窗口自己的 CSP 内容 */
const cspByWebContentsId = new Map<number, string>()

let listenerInstalled = false

const installListenerOnce = (): void => {
  if (listenerInstalled) return
  listenerInstalled = true
  // 单一注册点：default session 全局仅此一个 onHeadersReceived 监听器，
  // 按 sender 的 webContentsId 分发对应 CSP（未注册的请求不注入 CSP）
  session.defaultSession.webRequest.onHeadersReceived((details, callback) => {
    const { webContentsId } = details
    const csp = typeof webContentsId === 'number' ? cspByWebContentsId.get(webContentsId) : undefined
    if (!csp) {
      callback({ cancel: false })
      return
    }
    callback({
      responseHeaders: {
        ...details.responseHeaders,
        'Content-Security-Policy': [csp]
      }
    })
  })
  logger.info('CSP onHeadersReceived registered (single point on default session)')
}

/**
 * 为某窗口的 webContents 注册它自己的 CSP。
 * 重复注册覆盖旧值；webContents 销毁时自动清理注册表。
 */
export const registerWindowCsp = (webContents: Electron.WebContents, csp: string): void => {
  cspByWebContentsId.set(webContents.id, csp)
  installListenerOnce()
  webContents.once('destroyed', () => {
    cspByWebContentsId.delete(webContents.id)
  })
}
