<script setup lang="ts">
/**
 * LuomiNest 桌面宠物视图（独立窗口）
 *
 * 仅负责组合：canvas + composable + 子组件 + 生命周期。
 * 所有 Live2D 逻辑在 useDesktopPetLive2D，IPC 在 useDesktopPetIpc，字幕在 useDesktopPetSubtitle。
 * 输入区通过 window.api.desktopPetChat 将消息转发到主应用窗口（useDesktopPetChatBridge 接收）。
 *
 * 多类型分发：按 modelInfo.type 选择渲染器——live2d 走 useDesktopPetLive2D（独占 canvas），
 * pixel 走 usePixelPet、png 走 usePngTuber（共用 alt canvas）。两类 canvas 用 v-show 互斥显示，
 * 避免 PIXI Application 在同一 canvas 上重复创建。
 */
import { ref, onMounted, onBeforeUnmount, nextTick } from 'vue'
import { LUOMINEST_BUILTIN_MODELS } from '@/config/luominest-models'
import type { PetModelInfo } from '@shared/ipc-types'
import { useDesktopPetLive2D } from '@/composables/useDesktopPetLive2D'
import { useDesktopPetIpc } from '@/composables/useDesktopPetIpc'
import { useDesktopPetSubtitle } from '@/composables/useDesktopPetSubtitle'
import { usePixelPet } from '@/composables/avatar/usePixelPet'
import { usePngTuber } from '@/composables/avatar/usePngTuber'
import type { IAvatarRenderer } from '@/composables/avatar/IAvatarRenderer'
import DesktopPetControls from '@/components/desktop-pet/DesktopPetControls.vue'
import DesktopPetSubtitle from '@/components/desktop-pet/DesktopPetSubtitle.vue'

const canvasRef = ref<HTMLCanvasElement | null>(null)
// 非 Live2D 渲染器（pixel/png）共用 canvas（与 Live2D canvas v-show 互斥）
const altCanvasRef = ref<HTMLCanvasElement | null>(null)
const isControlsVisible = ref(false)
const isAlwaysOnTop = ref(true)
// 当前生效的模型类型（驱动 canvas 显隐与驱动调用分发）
const activeType = ref<string>('live2d')
// 桌宠窗口本地的流式状态（由主应用通过 IPC 反馈，用于输入区的发送/取消切换）

const {
  isModelReady,
  isLoading,
  loadError,
  currentModelName,
  currentModelId,
  availableMotions,
  availableExpressions,
  loadModel,
  setupCanvasDrag,
  triggerMotion,
  triggerExpression,
  drivePadEmotion,
  setScale,
  setCoreParam,
  resetPose,
  handleResize,
  setVisibility,
  close,
  destroy
} = useDesktopPetLive2D(canvasRef)

const pixelRenderer = usePixelPet(altCanvasRef)
const pngRenderer = usePngTuber(altCanvasRef)
// 当前激活的非 Live2D 渲染器（null = Live2D 模式）
let activeAltRenderer: IAvatarRenderer | null = null

const { subtitleText, subtitleVisible, showSubtitle, hideSubtitle, clearSubtitleFade } = useDesktopPetSubtitle()

/** 默认回退模型（未知类型回退 llny，与主进程 fallback 行为一致） */
const defaultPetModel = (): PetModelInfo => {
  const builtin = LUOMINEST_BUILTIN_MODELS[0]
  return { id: builtin.id, name: builtin.name, url: builtin.url, scale: builtin.scale, type: builtin.type, tags: builtin.tags }
}

// 接收过的 loadModel 请求 ID：初始模型已由主进程编进 hash query 直接加载，
// did-finish-load / ready-to-show 的兜底 push 与之重复，按 id 去重避免二次加载
let lastRequestedModelId = ''

/**
 * 按模型 type 分发加载：live2d → useDesktopPetLive2D；pixel/png → 对应渲染器；
 * 未知类型回退默认 llny（保持既有行为）
 */
const loadModelByType = async (model: PetModelInfo): Promise<void> => {
  lastRequestedModelId = model.id
  const type = model.type || 'live2d'
  const target = type === 'live2d' || type === 'pixel' || type === 'png' ? model : defaultPetModel()
  const targetType = target.type || 'live2d'

  currentModelName.value = target.name
  currentModelId.value = target.id

  if (targetType === 'live2d') {
    // 切回 Live2D：销毁非 Live2D 渲染器释放 alt canvas；
    // Live2D destroy 会移除 canvas 拖拽监听，重载后需重新注册
    const switchedFromAlt = activeAltRenderer !== null
    if (activeAltRenderer) {
      activeAltRenderer.destroy()
      activeAltRenderer = null
    }
    if (canvasRef.value) {
      await loadModel(target.url, target.scale)
      if (switchedFromAlt) {
        setupCanvasDrag()
        setupCanvasDrag(altCanvasRef)
      }
    }
    activeType.value = 'live2d'
    return
  }

  // 非 Live2D：先销毁 Live2D（其 PIXI App 独占 canvas 且 destroy 会移除
  // window 级拖拽监听），再分发到对应渲染器并恢复拖拽监听
  destroy()
  if (altCanvasRef.value) {
    if (targetType === 'pixel') {
      activeAltRenderer = pixelRenderer
      await pixelRenderer.loadModel(target.url)
    } else {
      activeAltRenderer = pngRenderer
      await pngRenderer.loadModel(target.url)
    }
    setupCanvasDrag(altCanvasRef)
  }
  activeType.value = targetType
}

const { setupIpc, cleanupIpc } = useDesktopPetIpc({
  onLoadModel: async (modelInfo) => {
    // 与 hash query 已加载的初始模型重复时跳过（去重逻辑见 lastRequestedModelId）
    if (modelInfo.id === lastRequestedModelId) return
    await loadModelByType(modelInfo)
  },
  onTriggerMotion: (group, index) => {
    if (activeAltRenderer) { void activeAltRenderer.triggerMotion(group, index); return }
    void triggerMotion(group, index)
  },
  onTriggerExpression: (name) => {
    if (activeAltRenderer) { void activeAltRenderer.triggerExpression(name); return }
    void triggerExpression(name)
  },
  onSetScale: (scale) => setScale(scale),
  onLipSync: (value) => {
    const clamped = Math.max(0, Math.min(1, value))
    if (activeAltRenderer) { activeAltRenderer.syncLipParam(clamped); return }
    setCoreParam('ParamMouthOpenY', clamped)
  },
  onPadEmotion: (pad) => {
    if (activeAltRenderer) { activeAltRenderer.drivePadEmotion(pad.pleasure, pad.arousal, pad.dominance); return }
    drivePadEmotion(pad.pleasure, pad.arousal, pad.dominance)
  },
  onSetCoreParam: (paramId, value) => {
    if (activeAltRenderer) { activeAltRenderer.setCoreParam(paramId, value); return }
    setCoreParam(paramId, value)
  },
  onGetModelCapabilities: (requestId) => {
    const altCaps = activeAltRenderer?.getCapabilities()
    window.electron?.ipcRenderer.send('desktop-pet:model-capabilities-response', requestId, {
      motions: altCaps ? altCaps.motions : availableMotions.value,
      expressions: altCaps ? altCaps.expressions : availableExpressions.value,
      modelName: currentModelName.value,
      isReady: activeAltRenderer ? activeAltRenderer.isReady() : isModelReady.value
    })
  },
  onSubtitle: (text) => showSubtitle(text),
  onSubtitleHide: () => hideSubtitle(),
  onStreamingState: () => {},
  onVisibilityChanged: (visible) => setVisibility(visible)
})

// 桌宠窗口输入区：发送消息到主应用窗口（由 useDesktopPetChatBridge 接收）

// 控制面板计时器（view 私有）
let controlsHideTimer: ReturnType<typeof setTimeout> | null = null

const showControls = (): void => {
  isControlsVisible.value = true
  if (controlsHideTimer) clearTimeout(controlsHideTimer)
}

const scheduleHideControls = (): void => {
  if (controlsHideTimer) clearTimeout(controlsHideTimer)
  controlsHideTimer = setTimeout(() => {
    isControlsVisible.value = false
  }, 3000)
}

const handleResetPose = async (): Promise<void> => {
  showControls()
  if (activeAltRenderer) {
    await activeAltRenderer.resetPose()
  } else {
    await resetPose()
  }
  scheduleHideControls()
}

const handleToggleAlwaysOnTop = (): void => {
  showControls()
  isAlwaysOnTop.value = !isAlwaysOnTop.value
  window.electron?.ipcRenderer.send('desktop-pet:set-always-on-top', isAlwaysOnTop.value)
  scheduleHideControls()
}

const handleClose = (): void => {
  close()
}

// 窗口级事件监听器
let resizeHandler: (() => void) | null = null

onMounted(async () => {
  await nextTick()

  // 初始模型由主进程编进 hash query（desktop-pet.ts loadPetWindow），
  // 缺失时回退默认 llny
  const modelInfoStr = new URLSearchParams(window.location.hash.split('?')[1] || '').get('model')
  let modelToLoad: PetModelInfo | null = null

  if (modelInfoStr) {
    try {
      modelToLoad = JSON.parse(decodeURIComponent(modelInfoStr)) as PetModelInfo
    } catch {
      // intentionally ignored
    }
  }

  if (!modelToLoad) {
    modelToLoad = defaultPetModel()
  }

  setupIpc()

  resizeHandler = () => {
    handleResize()
  }
  window.addEventListener('resize', resizeHandler)

  // 拖拽：Live2D canvas 与 alt canvas 各注册一次（window 级监听内部只挂一份）
  setupCanvasDrag()
  setupCanvasDrag(altCanvasRef)

  await loadModelByType(modelToLoad)
})

onBeforeUnmount(() => {
  cleanupIpc()
  destroy()
  if (activeAltRenderer) {
    activeAltRenderer.destroy()
    activeAltRenderer = null
  }
  clearSubtitleFade()

  if (controlsHideTimer) clearTimeout(controlsHideTimer)

  if (resizeHandler) {
    window.removeEventListener('resize', resizeHandler)
    resizeHandler = null
  }
})
</script>

<template>
  <div class="desktop-pet-view">
    <canvas ref="canvasRef" v-show="activeType === 'live2d'" class="pet-canvas"></canvas>
    <canvas ref="altCanvasRef" v-show="activeType !== 'live2d'" class="pet-canvas"></canvas>

    <div v-if="isLoading" class="pet-loading">
      <div class="pet-loading-spinner"></div>
    </div>

    <div v-if="loadError" class="pet-error">
      <span>{{ loadError }}</span>
    </div>

    <DesktopPetSubtitle :visible="subtitleVisible" :text="subtitleText" />

    <DesktopPetControls
      :visible="isControlsVisible"
      :is-always-on-top="isAlwaysOnTop"
      @reset-pose="handleResetPose"
      @toggle-always-on-top="handleToggleAlwaysOnTop"
      @close="handleClose"
      @mouseenter="showControls"
      @mouseleave="scheduleHideControls"
    />

  </div>
</template>

<style scoped>
.desktop-pet-view {
  width: 100vw;
  height: 100vh;
  overflow: hidden;
  background: transparent !important;
  position: relative;
  margin: 0;
  padding: 0;
  /* Use the system drag region for transparent windows to avoid the white
     background flash caused by manual setPosition during dragging. */
  -webkit-app-region: drag;
}

:global(html.desktop-pet),
:global(html.desktop-pet body),
:global(html.desktop-pet #app) {
  background: transparent !important;
}

.pet-canvas {
  position: fixed;
  inset: 0;
  width: 100%;
  height: 100%;
  z-index: var(--z-base);
  background: transparent;
  /* The canvas handles its own mouse events (hit tests, wheel zoom). */
  -webkit-app-region: no-drag;
}

.pet-loading {
  position: fixed;
  inset: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: var(--z-sticky);
  pointer-events: none;
}

.pet-loading-spinner {
  width: var(--space-6);
  height: var(--space-6);
  border: 2px solid var(--lumi-brand-border);
  border-top-color: var(--lumi-brand);
  border-radius: var(--radius-full);
  animation: pet-spin var(--duration-enter) linear infinite;
}

@keyframes pet-spin {
  to { transform: rotate(360deg); }
}

.pet-error {
  position: fixed;
  bottom: var(--space-2);
  left: 50%;
  transform: translateX(-50%);
  padding: var(--space-1) var(--space-3);
  border-radius: var(--radius-sm);
  background: var(--task-red-soft);
  color: var(--lumi-danger);
  font-size: var(--text-xs);
  z-index: var(--z-sticky);
  white-space: nowrap;
  pointer-events: none;
}
</style>
