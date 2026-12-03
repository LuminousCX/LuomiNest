import { app, BrowserWindow, shell, Menu, Tray, nativeImage, protocol, MenuItemConstructorOptions, dialog } from 'electron'
import { join } from 'path'
import { platform } from 'os'
import { tabManager } from './services/browser'
import { setupNetworkConfig } from './services/browser/view'
import { stopBackend, startBackendInBackground, subscribeBackendStage } from './services/backend'
import { luomiBrowserWSClient } from './services/browser/ws-client'
import { luomiAutomationExecutor, createLuminousHumanLayer } from './services/browser'
import { PATHS, initAppPaths } from './services/paths'
import { configStore } from './services/config-store'
import { registerIpcHandlers, setMainWindow } from './services/ipc-handlers'
import { createDesktopPet, getDesktopPetWindow, registerDesktopPetIpc } from './services/desktop-pet'
import { registerAvatarProtocol, verifyAvatarResources, registerAvatarIpc } from './services/avatar-protocol'
import { registerBackgroundProtocol } from './services/bg-protocol'
import { registerWindowCsp } from './services/csp-registry'
import { registerCollaboratorAvatarIpc, updateCollaboratorAvatars } from './services/collaborator-avatars'
import { initCloudAuth } from './services/cloud'
import { createLuomiNestLogger } from './services/luomi-logger'
import { IpcChannels } from '@shared/ipc-types'

const logger = createLuomiNestLogger('Main')

// 全局错误兜底（B7）：捕获未捕获异常与未处理的 Promise rejection，仅补日志可见性。
// 只记录、不退出进程（与现网行为保持兼容，避免兜底逻辑改变生命周期）。
process.on('uncaughtException', (err) => {
  logger.error('Uncaught exception:', err instanceof Error ? err.stack || err.message : err)
})
process.on('unhandledRejection', (reason) => {
  logger.error(
    'Unhandled promise rejection:',
    reason instanceof Error ? reason.stack || reason.message : reason
  )
})

if (platform() === 'win32') {
  // 启用 Windows 控制台 UTF-8 输出模式（ANSI 转义序列）
  process.stdout.write('\x1b[?65001h')
}

setupNetworkConfig()

// 必须在 app.whenReady() 之前注册，使 luominest-avatar:// 成为 standard/secure scheme，
// 否则 new URL('luominest-avatar://host/path') 的 hostname 为空，导致协议 handler 返回 400。
protocol.registerSchemesAsPrivileged([
  {
    scheme: 'luominest-avatar',
    privileges: {
      standard: true,
      secure: true,
      supportFetchAPI: true,
      corsEnabled: true,
      stream: true
    }
  },
  {
    scheme: 'luominest-bg',
    privileges: {
      standard: true,
      secure: true,
      supportFetchAPI: true,
      corsEnabled: true,
      stream: true
    }
  }
])

let mainWindow: BrowserWindow | null = null
let tray: Tray | null = null

// 标记应用是否正在真正退出（区别于"关闭窗口最小化到托盘"）
// 只有从托盘菜单/系统命令退出时才置为 true，关闭主窗口仅最小化到托盘
let isQuitting = false

const isDev = !app.isPackaged
const isMac = platform() === 'darwin'

// 单实例锁：禁止多开（包括 Windows 11 多桌面环境，requestSingleInstanceLock 是系统级锁）
const gotSingleInstanceLock = app.requestSingleInstanceLock()
if (!gotSingleInstanceLock) {
  logger.info('Another LuomiNest instance is already running, exiting...')
  app.quit()
} else {
  app.on('second-instance', () => {
    // 第二个实例尝试启动时，聚焦到已有主窗口
    logger.info('Second instance detected, focusing existing window...')
    if (mainWindow) {
      if (mainWindow.isMinimized()) mainWindow.restore()
      if (!mainWindow.isVisible()) mainWindow.show()
      mainWindow.focus()
    }
  })
}

if (isDev) {
  process.env.ELECTRON_DISABLE_SECURITY_WARNINGS = 'true'
}

// 必须在 app.whenReady() 之前设置，确保 Windows 任务栏、通知中心、
// 任务管理器等系统 UI 使用正确的 AppUserModelId 而非 Electron 默认值。
app.setAppUserModelId('com.luominest.desktop')

// CSP 收口（安全审计 B2-9）：
// - connect-src 去掉全量 http: 明文出网，仅保留回环后端（http://127.0.0.1:*/localhost:*）+ https 远端（云端主站/用户自配远程后端）+ wss/ws；
// - img-src 去掉 http:（明文图片源），保留 https 远端头像。
const CSP_DEV = "default-src 'self' luominest-avatar: luominest-bg:; script-src 'self' 'unsafe-inline' 'unsafe-eval' luominest-avatar:; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src 'self' data: https://fonts.gstatic.com; img-src 'self' data: https: blob: luominest-avatar: luominest-bg:; media-src 'self' blob: luominest-avatar:; connect-src 'self' blob: luominest-avatar: https://fonts.googleapis.com https://fonts.gstatic.com https: wss: ws://localhost:* ws://127.0.0.1:* http://127.0.0.1:* http://localhost:*; worker-src 'self' blob:"
const CSP_PROD = "default-src 'self' luominest-avatar: luominest-bg:; script-src 'self' luominest-avatar:; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src 'self' data: https://fonts.gstatic.com; img-src 'self' data: https: blob: luominest-avatar: luominest-bg:; media-src 'self' blob: luominest-avatar:; connect-src 'self' blob: luominest-avatar: https://fonts.googleapis.com https://fonts.gstatic.com https: wss: ws://127.0.0.1:* ws://localhost:* http://127.0.0.1:* http://localhost:*; worker-src 'self' blob:"

const saveWindowState = (): void => {
  if (!mainWindow || mainWindow.isDestroyed()) return
  try {
    const bounds = mainWindow.getBounds()
    const isMaximized = mainWindow.isMaximized()
    configStore.setWindowState({
      x: bounds.x,
      y: bounds.y,
      width: bounds.width,
      height: bounds.height,
      isMaximized,
    })
  } catch {
  }
}

/**
 * 处理关闭窗口按钮：最小化到托盘而非退出。
 * 首次关闭时弹框告知用户，之后不再提示。
 */
const handleCloseToTray = async (): Promise<void> => {
  if (!mainWindow || mainWindow.isDestroyed()) return
  mainWindow.hide()

  if (!configStore.getCloseToTrayPrompted()) {
    configStore.setCloseToTrayPrompted(true)
    try {
      await dialog.showMessageBox({
        type: 'info',
        title: 'LuomiNest',
        message: 'LuomiNest 已最小化到托盘',
        detail: '程序将继续在后台运行。如需完全退出，请右键托盘图标选择「退出」。',
        buttons: ['知道了'],
        defaultId: 0,
        noLink: true,
      })
    } catch {
      // 对话框失败不应影响主流程
    }
  }
}

const createWindow = (): void => {
  const savedState = configStore.getWindowState()

  const iconResourcePath = isDev
    ? join(__dirname, '../../resources/icon.png')
    : join(process.resourcesPath, 'icon.png')
  const appIcon = nativeImage.createFromPath(iconResourcePath)

  mainWindow = new BrowserWindow({
    width: savedState.width || 1280,
    height: savedState.height || 820,
    x: savedState.x,
    y: savedState.y,
    minWidth: 960,
    minHeight: 640,
    frame: false,
    titleBarStyle: 'hidden',
    titleBarOverlay: false,
    trafficLightPosition: { x: 12, y: 10 },
    backgroundColor: '#ffffffff',
    show: false,
    autoHideMenuBar: true,
    icon: appIcon,
    webPreferences: {
      preload: join(__dirname, '../preload/index.js'),
      // 安全审计 B2-9：启用渲染进程沙盒（preload 仅使用 electron 受信 API 与
      // process.platform/contextIsolated，均受沙盒预加载支持）
      sandbox: true,
      contextIsolation: true,
      nodeIntegration: false
    }
  })

  if (savedState.isMaximized) {
    mainWindow.maximize()
  }

  tabManager.setWindow(mainWindow)

  tabManager.setCallbacks(
    (tabId, updates) => {
      if (mainWindow && !mainWindow.isDestroyed()) {
        mainWindow.webContents.send(IpcChannels.tab.push.updated, { tabId, updates })
      }
    },
    (event, data) => {
      // event 为 'new-tab-request' | 'navigation-state' 后缀（见 tab.ts），与
      // IpcChannels.tab.push 中 newTabRequest / navigationState 保持一致
      if (mainWindow && !mainWindow.isDestroyed()) {
        mainWindow.webContents.send(`tab:${event}`, data)
      }
    }
  )

  mainWindow.on('ready-to-show', () => {
    mainWindow?.show()
  })

  mainWindow.on('resize', () => {
    tabManager.handleResize()
  })

  mainWindow.on('close', (event) => {
    saveWindowState()
    // 非真正退出时，拦截关闭事件，改为最小化到托盘
    if (!isQuitting) {
      event.preventDefault()
      handleCloseToTray()
    }
  })

  mainWindow.webContents.setWindowOpenHandler((details: { url: string }) => {
    shell.openExternal(details.url)
    return { action: 'deny' }
  })

  const CSP_POLICY = isDev ? CSP_DEV : CSP_PROD

  // CSP 经统一注册点分发（修复与桌宠 onHeadersReceived 互相覆盖的问题）
  registerWindowCsp(mainWindow.webContents, CSP_POLICY)

  if (isDev && process.env['ELECTRON_RENDERER_URL']) {
    mainWindow.loadURL(process.env['ELECTRON_RENDERER_URL'])
    mainWindow.webContents.openDevTools({ mode: 'detach' })
  } else {
    mainWindow.loadFile(join(__dirname, '../renderer/index.html'))
  }

  mainWindow.on('closed', () => {
    mainWindow = null
    setMainWindow(null)
  })
}

const createTray = (): void => {
  const trayIconPath = isDev
    ? join(__dirname, '../../resources/icon.png')
    : join(process.resourcesPath, 'icon.png')
  const icon = nativeImage.createFromPath(trayIconPath).resize({ width: 16, height: 16 })
  tray = new Tray(icon)
  const contextMenu = Menu.buildFromTemplate([
    { label: '显示窗口', click: () => { mainWindow?.show(); mainWindow?.focus() } },
    { label: '隐藏窗口', click: () => mainWindow?.hide() },
    { type: 'separator' },
    { label: '显示桌面宠物', click: () => { createDesktopPet(mainWindow) } },
    { label: '隐藏桌面宠物', click: () => { const pet = getDesktopPetWindow(); if (pet && !pet.isDestroyed()) pet.hide() } },
    { type: 'separator' },
    {
      label: '退出',
      click: () => {
        // 标记真正退出，使 close 事件不再拦截
        isQuitting = true
        tray?.destroy()
        app.quit()
      }
    }
  ])
  tray.setToolTip('LuomiNest')
  tray.setContextMenu(contextMenu)
  tray.on('double-click', () => { mainWindow?.show(); mainWindow?.focus() })
}

const createMenu = (): void => {
  const template: MenuItemConstructorOptions[] = [
    { label: '文件', submenu: [{ role: 'quit' as const, label: '退出' }] },
    {
      label: '编辑',
      submenu: [
        { role: 'undo' as const, label: '撤销' },
        { role: 'redo' as const, label: '重做' },
        { type: 'separator' as const },
        { role: 'cut' as const, label: '剪切' },
        { role: 'copy' as const, label: '复制' },
        { role: 'paste' as const, label: '粘贴' }
      ]
    },
    {
      label: '视图',
      submenu: [
        { role: 'reload' as const, label: '刷新' },
        { role: 'forceReload' as const, label: '强制刷新' },
        { type: 'separator' as const },
        { role: 'resetZoom' as const, label: '重置缩放' },
        { role: 'zoomIn' as const, label: '放大' },
        { role: 'zoomOut' as const, label: '缩小' },
        { type: 'separator' as const },
        { role: 'togglefullscreen' as const, label: '全屏' }
      ] as MenuItemConstructorOptions[]
    },
    {
      label: '帮助',
      submenu: [{
        label: '关于 LuomiNest',
        click: () => {
          dialog.showMessageBox(mainWindow!, {
            type: 'info',
            title: '关于 LuomiNest',
            message: 'LuomiNest 辰汐分布式AI伴侣平台',
            detail: `版本: ${app.getVersion()}\n基于 Electron + Vue3 构建`
          })
        }
      }]
    }
  ]

  if (isDev) {
    const viewMenu = template[2].submenu as MenuItemConstructorOptions[]
    viewMenu.push({ type: 'separator' as const }, { role: 'toggleDevTools' as const, label: '开发者工具' })
  }

  Menu.setApplicationMenu(Menu.buildFromTemplate(template))
}

app.whenReady().then(() => {
  initAppPaths()

  verifyAvatarResources()
  registerAvatarProtocol()
  registerBackgroundProtocol()

  // 先创建窗口让用户立即看到界面，后端在后台启动不阻塞窗口
  createWindow()
  createMenu()
  createTray()

  registerIpcHandlers(mainWindow)
  registerDesktopPetIpc(mainWindow)
  registerAvatarIpc()
  registerCollaboratorAvatarIpc()

  // 启动后后台更新协作者头像缓存：失败时自动复用上一次缓存（不阻塞窗口创建）
  updateCollaboratorAvatars().catch(() => {})

  logger.info('Starting backend service in background...')
  startBackendInBackground()

  // 云端通行证登录态：订阅后端 ready push 重注入令牌 + 恢复上次登录态
  initCloudAuth()

  // 注入人类化输入层（不依赖后端就绪，executor 是 main 进程单例）
  luomiAutomationExecutor.setHumanLayer(createLuminousHumanLayer('default'))

  // 后端就绪后启动浏览器自动化 WS 客户端
  subscribeBackendStage((stage) => {
    if (stage === 'ready') {
      luomiBrowserWSClient.start()
    } else if (stage === 'failed') {
      logger.warn('Backend failed, browser WS will retry on reconnect')
    }
  })

  app.on('activate', () => {
    if (BrowserWindow.getAllWindows().length === 0) {
      createWindow()
      setMainWindow(mainWindow)
    }
  })
})

app.on('window-all-closed', () => {
  // 因主窗口 close 被拦截为最小化到托盘，正常不会触发此事件。
  // 仅在 macOS 上遵循惯例保持运行；其他平台若真的所有窗口被销毁且非退出流程，则退出。
  if (platform() !== 'darwin' && isQuitting) {
    tabManager.cleanup()
    stopBackend()
    tray?.destroy()
    app.quit()
  }
})

app.on('before-quit', () => {
  // 系统关机、任务管理器结束、app.quit() 等触发真正退出时，标记并执行清理
  isQuitting = true
  saveWindowState()
  luomiBrowserWSClient.stop()
  tabManager.cleanup()
  stopBackend()
})
