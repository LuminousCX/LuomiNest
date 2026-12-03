<script setup lang="ts">
/**
 * 云电脑入口（输入框左下角工具位；计划书 §5 三态机）。
 *
 * 三态：未登录（引导通行证登录）/ 空闲（档位选择+上机）/ 排队（位次+取消）/ 在席（剩余分钟+打开席位+下机）。
 * 数据源：useCloudSeatStore（main 进程 seat-client 轮询推进）；登录态：useCloudAccountStore。
 * 打开席位：window.api.tab.create() 进内置浏览器（独立 partition，免主窗 CSP 约束）；
 * mock 演示会话（broker 未上线）seatUrl 为空串，不打开真实页面。
 */
import { useI18n } from 'vue-i18n'
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { Cloud, ExternalLink, LogOut } from 'lucide-vue-next'
import LumiButton from '../common/LumiButton.vue'
import { useCloudAccountStore } from '../../stores/cloud-account'
import { useCloudSeatStore } from '../../stores/cloud-seat'
import type { CloudSeatTier } from '@shared/ipc-types'

const { t } = useI18n()
const router = useRouter()
const cloudAccount = useCloudAccountStore()
const seat = useCloudSeatStore()

const panelOpen = ref(false)
const selectedTier = ref<CloudSeatTier>('S')
const wrapRef = ref<HTMLDivElement | null>(null)

const authorized = computed(() => cloudAccount.status.state === 'authorized')
const phase = computed(() => seat.phase)
const inSeat = computed(() => phase.value === 'active')
const queued = computed(() => phase.value === 'queued')
const session = computed(() => seat.session)
const errorMessage = computed(() => {
  const code = seat.error
  if (!code || phase.value !== 'idle') return ''
  if (code === 'logged_out') return t('chat.cloudSeat.errLoggedOut')
  if (code === 'network') return t('chat.cloudSeat.errNetwork')
  const known: Record<string, string> = {
    '90105': t('chat.cloudSeat.errQueueFull'),
    '90106': t('chat.cloudSeat.errImageWhitelist'),
    '90019': t('chat.cloudSeat.errBalance'),
  }
  return known[code] ?? t('chat.cloudSeat.errGeneric', { code })
})

const tierOptions = computed(() => [
  { value: 'S' as CloudSeatTier, label: t('chat.cloudSeat.tierS'), desc: t('chat.cloudSeat.tierSDesc') },
  { value: 'M' as CloudSeatTier, label: t('chat.cloudSeat.tierM'), desc: t('chat.cloudSeat.tierMDesc') },
  { value: 'L' as CloudSeatTier, label: t('chat.cloudSeat.tierL'), desc: t('chat.cloudSeat.tierLDesc') },
])

const togglePanel = (): void => {
  panelOpen.value = !panelOpen.value
}

const login = async (): Promise<void> => {
  try {
    await window.api.cloud.login()
  } catch {
    // 登录发起失败：保持面板，用户可重试
  }
}

const openSeat = async (): Promise<void> => {
  const ok = await seat.open(selectedTier.value)
  if (ok) return // 排队/在席态由轮询推进，面板内容自动切换
}

const releaseSeat = async (): Promise<void> => {
  await seat.release()
}

const openSeatPage = async (): Promise<void> => {
  const url = session.value?.seatUrl
  if (!url) return
  try {
    await window.api.tab.create(url)
    await router.push('/browser')
    panelOpen.value = false
  } catch {
    // 打开失败保留面板
  }
}

const onDocumentClick = (event: MouseEvent): void => {
  if (!panelOpen.value) return
  const target = event.target as Node | null
  if (target && wrapRef.value && !wrapRef.value.contains(target)) {
    panelOpen.value = false
  }
}

onMounted(() => {
  seat.start()
  document.addEventListener('click', onDocumentClick)
})

onBeforeUnmount(() => {
  document.removeEventListener('click', onDocumentClick)
})
</script>

<template>
  <div ref="wrapRef" class="cloud-seat-entry">
    <LumiButton
      :class="['cloud-seat-btn', { active: inSeat || queued }]"
      variant="secondary"
      size="sm"
      :title="t('chat.cloudSeat.buttonTitle')"
      @click="togglePanel"
    >
      <template #icon>
        <Cloud :size="15" />
      </template>
      <span class="cloud-seat-btn-text">
        {{ inSeat && seat.remainingMinutes !== null ? `${t('chat.cloudSeat.shortLabel')} ${seat.remainingMinutes}min` : t('chat.cloudSeat.button') }}
      </span>
    </LumiButton>

    <Transition name="cloud-seat-fade">
      <div v-if="panelOpen" class="cloud-seat-panel">
        <!-- 态A 未登录：引导通行证登录（云资源必须登录；本地功能不受影响） -->
        <template v-if="!authorized">
          <p class="seat-line seat-title">{{ t('chat.cloudSeat.panelTitle') }}</p>
          <p class="seat-line seat-desc">{{ t('chat.cloudSeat.loginPrompt') }}</p>
          <LumiButton variant="primary" size="sm" class="seat-action" @click="login">
            {{ t('chat.cloudSeat.loginAction') }}
          </LumiButton>
        </template>

        <!-- 态B-queued 排队中 -->
        <template v-else-if="queued">
          <p class="seat-line seat-title">{{ t('chat.cloudSeat.queuedTitle') }}</p>
          <p class="seat-line seat-desc">{{ t('chat.cloudSeat.queuedHint', { n: seat.queuePosition ?? '—' }) }}</p>
          <p v-if="seat.isMock" class="seat-line seat-mock">{{ t('chat.cloudSeat.mockBanner') }}</p>
          <LumiButton variant="secondary" size="sm" class="seat-action" @click="releaseSeat">
            {{ t('chat.cloudSeat.cancelQueue') }}
          </LumiButton>
        </template>

        <!-- 态C 在席 -->
        <template v-else-if="inSeat">
          <p class="seat-line seat-title">{{ t('chat.cloudSeat.activeTitle') }}</p>
          <p class="seat-line seat-desc">
            {{ t('chat.cloudSeat.activeHint', { tier: session?.tier ?? 'S', n: seat.remainingMinutes ?? 0 }) }}
          </p>
          <p v-if="seat.isMock" class="seat-line seat-mock">{{ t('chat.cloudSeat.mockBanner') }}</p>
          <div class="seat-actions">
            <LumiButton
              v-if="session?.seatUrl"
              variant="primary"
              size="sm"
              @click="openSeatPage"
            >
              <template #icon><ExternalLink :size="14" /></template>
              {{ t('chat.cloudSeat.openSeat') }}
            </LumiButton>
            <LumiButton variant="secondary" size="sm" @click="releaseSeat">
              <template #icon><LogOut :size="14" /></template>
              {{ t('chat.cloudSeat.release') }}
            </LumiButton>
          </div>
        </template>

        <!-- 态B-idle 空闲：档位选择 + 上机 -->
        <template v-else>
          <p class="seat-line seat-title">{{ t('chat.cloudSeat.panelTitle') }}</p>
          <div class="seat-tiers">
            <button
              v-for="opt in tierOptions"
              :key="opt.value"
              :class="['seat-tier-chip', { active: selectedTier === opt.value }]"
              :title="opt.desc"
              type="button"
              @click="selectedTier = opt.value"
            >
              {{ opt.label }}
            </button>
          </div>
          <p class="seat-line seat-desc">{{ t('chat.cloudSeat.rateHint') }}</p>
          <p v-if="seat.isMock" class="seat-line seat-mock">{{ t('chat.cloudSeat.mockBanner') }}</p>
          <p v-if="errorMessage" class="seat-line seat-error">{{ errorMessage }}</p>
          <LumiButton
            variant="primary"
            size="sm"
            class="seat-action"
            :disabled="seat.opening"
            @click="openSeat"
          >
            {{ seat.opening ? t('chat.cloudSeat.opening') : t('chat.cloudSeat.openSeatAction') }}
          </LumiButton>
        </template>
      </div>
    </Transition>
  </div>
</template>

<style scoped>
.cloud-seat-entry {
  position: relative;
  display: inline-flex;
}

.cloud-seat-btn {
  gap: var(--space-1);
  font-size: var(--text-xs);
  color: var(--text-muted);
  background: var(--surface-hover);
  border-color: transparent;
  border-radius: var(--radius-full);
}

.cloud-seat-btn:hover {
  color: var(--text-primary);
  background: var(--surface-active);
}

.cloud-seat-btn.active {
  color: var(--lumi-success);
  background: var(--lumi-success-light);
  border-color: color-mix(in srgb, var(--lumi-success) 30%, transparent);
}

.cloud-seat-btn-text {
  white-space: nowrap;
}

.cloud-seat-panel {
  position: absolute;
  top: calc(100% + var(--space-2));
  left: 0;
  z-index: var(--z-dropdown);
  width: 264px;
  padding: var(--space-3);
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  background: var(--surface);
  border: 1px solid var(--border-light);
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-lg);
}

.seat-line {
  margin: 0;
}

.seat-title {
  font-size: var(--text-sm);
  font-weight: 600;
  color: var(--text-primary);
}

.seat-desc {
  font-size: var(--text-xs);
  color: var(--text-muted);
  line-height: 1.5;
}

.seat-mock {
  font-size: var(--text-xs);
  color: var(--lumi-warning);
}

.seat-error {
  font-size: var(--text-xs);
  color: var(--lumi-danger);
}

.seat-tiers {
  display: flex;
  gap: var(--space-1);
}

.seat-tier-chip {
  flex: 1;
  padding: var(--space-1) var(--space-2);
  font-size: var(--text-xs);
  color: var(--text-muted);
  background: var(--surface-hover);
  border: 1px solid transparent;
  border-radius: var(--radius-full);
  cursor: pointer;
}

.seat-tier-chip:hover {
  color: var(--text-primary);
  background: var(--surface-active);
}

.seat-tier-chip.active {
  color: var(--lumi-primary);
  background: var(--lumi-primary-light, var(--surface-active));
  border-color: color-mix(in srgb, var(--lumi-primary) 30%, transparent);
}

.seat-actions {
  display: flex;
  gap: var(--space-2);
}

.seat-action {
  align-self: flex-start;
}

.cloud-seat-fade-enter-active,
.cloud-seat-fade-leave-active {
  transition: opacity 0.15s ease, transform 0.15s ease;
}

.cloud-seat-fade-enter-from,
.cloud-seat-fade-leave-to {
  opacity: 0;
  transform: translateY(-4px);
}
</style>
