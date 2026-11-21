/**
 * 云电脑席位客户端（批2契约用户面 /api/fan/seat/*，主站 api 域）。
 *
 * 设计要点（文档/规划/20261115-云电脑×粉丝轻算力平台融合实施计划书.md §4/§7-T1）：
 * - 通道 = HTTP（批2契约正本），桌面端 main 进程持 lcx_ token 直调云端 broker，
 *   不经本地 Python 后端转发；排队/计时/扣费的权威全部在云端，本模块只搬运状态。
 * - 计时口径（2026-11-15 站长更新）：单次会话默认 20 分钟（可承担大部分任务），
 *   硬顶 1 小时到点自动释放；按实际分钟扣芙贝币、登出/释放结算退还（15min 桶制云端权威）。
 * - mock 模式（默认）：真实 broker（批2 Java）尚未上线，真实通道出网必然 404——
 *   默认走本地虚构"排队→上机→在席"时间线，UI 全流程可开发联调且零出网；
 *   LUOMINEST_SEAT_REAL=1 切真实通道，供 broker 上线后联调。
 * - 未登录一律 ok=false / phase='idle' + error='logged_out'，由 UI 引导通行证登录
 *   （硬性要求：云资源必须登录；本地功能不受影响）。
 */
import { configStore } from '../config-store'
import { createLuomiNestLogger } from '../luomi-logger'
import { loadCloudTokens } from './token-store'
import type {
  CloudSeatOpenResult,
  CloudSeatPhase,
  CloudSeatReleaseResult,
  CloudSeatSession,
  CloudSeatStatus,
  CloudSeatTier,
} from '@shared/ipc-types'

const logger = createLuomiNestLogger('CloudSeat')

/** 批2契约用户面端点（主站 api 域；服务端批2 Java 实施批交付） */
const SEAT_PATHS = {
  open: '/api/fan/seat/open',
  status: '/api/fan/seat/status',
  release: '/api/fan/seat/release',
} as const

const SEAT_API_TIMEOUT_MS = 10_000
/** 单次会话默认时长（2026-11-15 站长口径：20 分钟可承担大部分任务） */
const SEAT_SESSION_DEFAULT_MINUTES = 20
/** 单次会话硬顶：1 小时到点自动释放（云端权威，前端仅作为申请默认值来源） */
const SEAT_SESSION_MAX_MINUTES = 60
/** mock 时间线：排队 3s 位次前进一格、6s 自动上机 */
const MOCK_QUEUE_STEP_MS = 3_000

/** LUOMINEST_SEAT_REAL=1 时走真实 broker；默认 mock（broker 未上线前零出网） */
const isRealModeEnabled = (): boolean => process.env.LUOMINEST_SEAT_REAL === '1'

interface SeatRuntime {
  phase: CloudSeatPhase
  queuePosition?: number
  session: CloudSeatSession | null
}

/** main 进程内席位状态缓存（真实模式下以服务端应答为准，断网时兜底展示旧态） */
let runtime: SeatRuntime = { phase: 'idle', session: null }
/** mock 排队起点（mock 会话计时用） */
let mockQueuedAt = 0

const getAccessToken = (): string | null => loadCloudTokens()?.accessToken ?? null

/* ── 宽容解析（云端响应兼容 {code,data} 信封 / 裸对象 / snake_case）── */

const unwrapData = (payload: Record<string, unknown> | null): Record<string, unknown> => {
  if (!payload) return {}
  const data = payload.data
  return data && typeof data === 'object' && !Array.isArray(data) ? (data as Record<string, unknown>) : payload
}

const pickString = (source: Record<string, unknown>, keys: string[]): string => {
  for (const key of keys) {
    const value = source[key]
    if (typeof value === 'string' && value.trim()) return value.trim()
    if (typeof value === 'number' && Number.isFinite(value)) return String(value)
  }
  return ''
}

const pickNumber = (source: Record<string, unknown>, keys: string[]): number | null => {
  for (const key of keys) {
    const value = source[key]
    if (typeof value === 'number' && Number.isFinite(value)) return value
  }
  return null
}

const parseSession = (source: Record<string, unknown>): CloudSeatSession | null => {
  const taskId = pickString(source, ['taskId', 'task_id'])
  if (!taskId) return null
  const rawTier = pickString(source, ['tier']).toUpperCase()
  const tier: CloudSeatTier = rawTier === 'M' || rawTier === 'L' ? rawTier : 'S'
  const remaining = pickNumber(source, ['remainingMinutes', 'remaining_minutes', 'minutesLeft', 'minutes_left']) ?? 0
  return {
    taskId,
    tier,
    seatUrl: pickString(source, ['seatUrl', 'seat_url', 'endpoint', 'entryUrl']),
    remainingMinutes: remaining,
    startedAt: pickString(source, ['startedAt', 'started_at']) || undefined,
  }
}

const parsePhase = (source: Record<string, unknown>, fallback: CloudSeatPhase): CloudSeatPhase => {
  const raw = pickString(source, ['phase', 'state', 'status']).toLowerCase()
  if (raw === 'queued' || raw === 'waiting') return 'queued'
  if (raw === 'active' || raw === 'running') return 'active'
  if (raw === 'idle' || raw === 'none') return 'idle'
  return fallback
}

/* ── mock 时间线（排队 3s/格、6s 自动上机；不出网）── */

const mockStatus = (): CloudSeatStatus => {
  if (runtime.phase === 'idle') return { phase: 'idle' }
  const elapsed = Date.now() - mockQueuedAt
  if (runtime.phase === 'queued') {
    if (elapsed < MOCK_QUEUE_STEP_MS) {
      return { phase: 'queued', queuePosition: runtime.queuePosition ?? 2 }
    }
    if (elapsed < MOCK_QUEUE_STEP_MS * 2) {
      return { phase: 'queued', queuePosition: 1 }
    }
    // 6s 后自动上机：虚构在席会话（seatUrl 为空串=UI 不打开真实浏览器页）
    const startedAt = new Date(mockQueuedAt + MOCK_QUEUE_STEP_MS * 2).toISOString()
    const session: CloudSeatSession = {
      taskId: runtime.session?.taskId ?? `mock-seat-${mockQueuedAt}`,
      tier: runtime.session?.tier ?? 'S',
      seatUrl: '',
      remainingMinutes: SEAT_SESSION_DEFAULT_MINUTES,
      startedAt,
    }
    runtime = { phase: 'active', session }
    return { phase: 'active', session }
  }
  // active：剩余分钟随墙钟递减（mock 也走分钟制语义）
  const session = runtime.session
  if (!session) return { phase: 'idle' }
  const elapsedMinutes = Math.floor((Date.now() - mockQueuedAt - MOCK_QUEUE_STEP_MS * 2) / 60_000)
  const remaining = Math.max(0, SEAT_SESSION_DEFAULT_MINUTES - elapsedMinutes)
  return { phase: 'active', session: { ...session, remainingMinutes: remaining } }
}

/* ── 真实通道（批2契约用户面）── */

const seatFetch = async (
  path: string,
  init?: { method?: string; body?: string }
): Promise<{ ok: boolean; status: number; payload: Record<string, unknown> | null }> => {
  const token = getAccessToken()
  if (!token) return { ok: false, status: 0, payload: null }
  const { seatApiBase } = configStore.getCloudConfig()
  try {
    const response = await fetch(`${seatApiBase}${path}`, {
      method: init?.method ?? 'GET',
      headers: { 'content-type': 'application/json', authorization: `Bearer ${token}` },
      body: init?.body,
      signal: AbortSignal.timeout(SEAT_API_TIMEOUT_MS),
    })
    const payload = (await response.json().catch(() => null)) as Record<string, unknown> | null
    return { ok: response.ok, status: response.status, payload }
  } catch (err) {
    logger.warn(`Seat API ${path} failed:`, err instanceof Error ? err.message : err)
    return { ok: false, status: 0, payload: null }
  }
}

const realOpen = async (tier: CloudSeatTier): Promise<CloudSeatOpenResult> => {
  const response = await seatFetch(SEAT_PATHS.open, {
    method: 'POST',
    body: JSON.stringify({ tier, entryMode: 'terminal', sessionMinutes: SEAT_SESSION_DEFAULT_MINUTES }),
  })
  if (!response.ok || !response.payload) {
    return { ok: false, error: response.status ? `http_${response.status}` : 'network' }
  }
  const data = unwrapData(response.payload)
  const session = parseSession(data)
  if (session) {
    runtime = { phase: 'active', session }
    return { ok: true, accepted: true }
  }
  const position = pickNumber(data, ['queuePosition', 'queue_position', 'position'])
  runtime = { phase: 'queued', queuePosition: position ?? undefined, session: null }
  return { ok: true, accepted: true }
}

const realStatus = async (): Promise<CloudSeatStatus> => {
  const response = await seatFetch(SEAT_PATHS.status)
  if (!response.ok || !response.payload) {
    // 断网/未上线：兜底返回本地缓存态 + error，UI 不断闪空
    const fallback: CloudSeatStatus = { phase: runtime.phase, session: runtime.session ?? undefined }
    if (runtime.queuePosition !== undefined) fallback.queuePosition = runtime.queuePosition
    fallback.error = response.status ? `http_${response.status}` : 'network'
    return fallback
  }
  const data = unwrapData(response.payload)
  const phase = parsePhase(data, runtime.phase)
  if (phase === 'idle') {
    runtime = { phase: 'idle', session: null }
    return { phase: 'idle' }
  }
  if (phase === 'queued') {
    const position = pickNumber(data, ['queuePosition', 'queue_position', 'position'])
    runtime = { phase: 'queued', queuePosition: position ?? runtime.queuePosition, session: null }
    const result: CloudSeatStatus = { phase: 'queued' }
    if (runtime.queuePosition !== undefined) result.queuePosition = runtime.queuePosition
    return result
  }
  const session =
    (data.session && typeof data.session === 'object' && !Array.isArray(data.session)
      ? parseSession(data.session as Record<string, unknown>)
      : null) ?? parseSession(data)
  if (!session) {
    runtime = { phase: 'idle', session: null }
    return { phase: 'idle' }
  }
  runtime = { phase: 'active', session }
  return { phase: 'active', session }
}

const realRelease = async (): Promise<CloudSeatReleaseResult> => {
  const taskId = runtime.session?.taskId
  const response = await seatFetch(SEAT_PATHS.release, {
    method: 'POST',
    body: JSON.stringify(taskId ? { taskId } : {}),
  })
  if (!response.ok) {
    return { ok: false, error: response.status ? `http_${response.status}` : 'network' }
  }
  runtime = { phase: 'idle', session: null }
  return { ok: true }
}

/* ── 对外接口（登录门槛统一收口）── */

const openSeat = async (tier: CloudSeatTier): Promise<CloudSeatOpenResult> => {
  if (!getAccessToken()) return { ok: false, error: 'logged_out' }
  if (!isRealModeEnabled()) {
    mockQueuedAt = Date.now()
    runtime = { phase: 'queued', queuePosition: 2, session: { taskId: `mock-seat-${mockQueuedAt}`, tier, seatUrl: '', remainingMinutes: SEAT_SESSION_DEFAULT_MINUTES } }
    logger.info(`Seat mock session queued (tier=${tier}, default=${SEAT_SESSION_DEFAULT_MINUTES}min, hardCap=${SEAT_SESSION_MAX_MINUTES}min)`)
    return { ok: true, accepted: true }
  }
  return realOpen(tier)
}

const getSeatStatus = async (): Promise<CloudSeatStatus> => {
  if (!getAccessToken()) {
    runtime = { phase: 'idle', session: null }
    return { phase: 'idle', error: 'logged_out' }
  }
  if (!isRealModeEnabled()) return mockStatus()
  return realStatus()
}

const releaseSeat = async (): Promise<CloudSeatReleaseResult> => {
  if (!getAccessToken()) return { ok: false, error: 'logged_out' }
  if (!isRealModeEnabled()) {
    runtime = { phase: 'idle', session: null }
    logger.info('Seat mock session released')
    return { ok: true }
  }
  return realRelease()
}

/** 未接真实 broker 的联调提示（设置页/入口面板展示"当前为演示会话"） */
const isSeatMockMode = (): boolean => !isRealModeEnabled()

export const cloudSeat = {
  openSeat,
  getSeatStatus,
  releaseSeat,
  isSeatMockMode,
}
