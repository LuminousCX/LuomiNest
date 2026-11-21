/**
 * 云电脑席位三态机（idle/queued/active；计划书 §5）。
 *
 * 数据面：main 进程 seat-client（批2契约用户面 /api/fan/seat/*）为唯一权威，
 * renderer 每 4s 轮询一次 status 推进状态机（排队位次/剩余分钟）；无 push 通道
 * （v1 轮询足够，MQTT/SSE 实时推送留 P3）。
 * 登录门槛：open 前置检查 cloud-account 登录态，未登录直接返回 logged_out，
 * 由 UI 引导 window.api.cloud.login()（硬性要求：云资源必须登录；本地功能不受影响）。
 */
import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import type { CloudSeatPhase, CloudSeatSession, CloudSeatStatus, CloudSeatTier } from '@shared/ipc-types'
import { useCloudAccountStore } from './cloud-account'

/** 席位状态轮询间隔（排队位次/剩余分钟对实时性要求不高，4s 折中） */
const SEAT_POLL_INTERVAL_MS = 4_000

export const useCloudSeatStore = defineStore('cloudSeat', () => {
  const cloudAccount = useCloudAccountStore()

  const phase = ref<CloudSeatPhase>('idle')
  const queuePosition = ref<number | null>(null)
  const session = ref<CloudSeatSession | null>(null)
  /** 最近一次错误码（'logged_out'/'network'/批2契约 90018~90108；UI 映射文案） */
  const error = ref<string | null>(null)
  /** mock 演示会话标记（broker 未上线；UI 显示"演示会话"横幅） */
  const isMock = ref(false)
  /** open 请求在途（防双击重复上机） */
  const opening = ref(false)

  const authorized = computed(() => cloudAccount.status.state === 'authorized')
  /** 在席剩余分钟（active 时驱动按钮徽标与到期预警） */
  const remainingMinutes = computed(() => session.value?.remainingMinutes ?? null)

  const applyStatus = (next: CloudSeatStatus): void => {
    phase.value = next.phase
    queuePosition.value = next.queuePosition ?? null
    session.value = next.session ?? null
    error.value = next.error ?? null
    if (typeof next.mock === 'boolean') isMock.value = next.mock
  }

  const refresh = async (): Promise<void> => {
    if (!authorized.value) {
      // 未登录：状态机归零（轮询继续跑也无害，但直接跳过出网）
      phase.value = 'idle'
      queuePosition.value = null
      session.value = null
      error.value = null
      return
    }
    try {
      applyStatus(await window.api.seat.status())
    } catch {
      // main 不可达：保留旧态，下个轮询周期再试
    }
  }

  /** 请求上机（云端预扣 1h；排队→分配经轮询推进）。未登录返回 logged_out，不触发登录流程（UI 决定）。 */
  const open = async (tier: CloudSeatTier): Promise<boolean> => {
    if (!authorized.value) {
      error.value = 'logged_out'
      return false
    }
    if (opening.value || phase.value !== 'idle') return false
    opening.value = true
    error.value = null
    try {
      const result = await window.api.seat.open(tier)
      if (result.ok) {
        await refresh()
        return true
      }
      error.value = result.error ?? 'unknown'
      return false
    } catch {
      error.value = 'network'
      return false
    } finally {
      opening.value = false
    }
  }

  /** 主动下机（触发云端结算退还未用分钟） */
  const release = async (): Promise<void> => {
    try {
      await window.api.seat.release()
    } catch {
      // 失败静默：下个轮询周期以服务端为准
    }
    await refresh()
  }

  // ── 生命周期（与 cloud-account 同款幂等订阅模式）──
  let pollTimer: ReturnType<typeof setInterval> | null = null
  let unsubscribeAccount: (() => void) | null = null
  let started = false

  const start = (): void => {
    if (started) return
    started = true
    void refresh()
    pollTimer = setInterval(() => {
      // 仅在有会话或排队时持续轮询；空闲态每分钟校准一次即可
      void refresh()
    }, SEAT_POLL_INTERVAL_MS)
    // 登录态变化立即对齐（登出清空，登录补拉一次）
    unsubscribeAccount = cloudAccount.$subscribe(() => {
      if (!authorized.value) {
        phase.value = 'idle'
        queuePosition.value = null
        session.value = null
        error.value = null
      }
    })
  }

  const stop = (): void => {
    if (pollTimer) {
      clearInterval(pollTimer)
      pollTimer = null
    }
    unsubscribeAccount?.()
    unsubscribeAccount = null
    started = false
  }

  return {
    phase,
    queuePosition,
    session,
    error,
    isMock,
    opening,
    authorized,
    remainingMinutes,
    refresh,
    open,
    release,
    start,
    stop,
  }
})
