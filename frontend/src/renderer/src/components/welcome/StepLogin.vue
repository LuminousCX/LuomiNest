<script setup lang="ts">
/**
 * 欢迎向导 - 步骤2：账号登录（三选一）
 *
 * a) 辰汐通行证：复用设置云区的 Device Flow / 回环直登交互（cloud:login → 授权页 →
 *    cloud:status-changed 推送 authorized 后自动进入下一步），可「稍后在设置中登录」；
 * b) 个人档案：纯本地、无登录语义——让 AI 认识你（昵称/AI 称呼/关于我），
 *    之后可随时在 设置 → 个人档案 修改（2026-11-15 站长拍板：原"本地账号"降维）；
 * c) 跳过：之后可随时在 设置 中补登/补填。
 *
 * 2026-11-15 登录审计撤除批：本地 JWT 登录/注册语义移除（该系统不保护任何资源，
 * 与主站通行证双身份混淆；云资源统一走通行证唯一身份，本地功能永不强制登录）。
 */
import { ref, onMounted, onUnmounted } from 'vue'
import { useClipboard } from '@/composables/useClipboard'
import { useI18n } from 'vue-i18n'
import {
  Cloud,
  SkipForward,
  KeyRound,
  User,
  Check,
  ChevronRight,
  Copy,
  ExternalLink,
  X,
  Loader2
} from 'lucide-vue-next'
import LumiButton from '../common/LumiButton.vue'
import LumiInput from '../common/LumiInput.vue'
import type { CloudAuthStatus } from '@shared/ipc-types'

const emit = defineEmits<{
  next: []
  prev: []
}>()

const { t } = useI18n()

// ── 三选一模式卡 ──
type LoginMode = 'passport' | 'profile' | 'skip'
const mode = ref<LoginMode>('passport')

const modes = [
  { key: 'passport' as const, icon: Cloud },
  { key: 'profile' as const, icon: User },
  { key: 'skip' as const, icon: SkipForward }
]

// ── 个人档案（纯本地，无凭据）──
const profileNickname = ref('')
const profileAiCallName = ref('')
const profileAboutMe = ref('')
const profileSaving = ref(false)

onMounted(async () => {
  // 预填已有档案（二次进入向导/重装前已填过的场景）
  try {
    const profile = await window.api.app.getProfile()
    profileNickname.value = profile.nickname || ''
    profileAiCallName.value = profile.aiCallName || ''
    profileAboutMe.value = profile.aboutMe || ''
  } catch {
    // main 不可达：留空
  }
})

const saveProfileAndNext = async (): Promise<void> => {
  if (profileSaving.value) return
  profileSaving.value = true
  try {
    await window.api.app.setProfile({
      nickname: profileNickname.value.trim().slice(0, 60),
      aiCallName: profileAiCallName.value.trim().slice(0, 60),
      aboutMe: profileAboutMe.value.slice(0, 2000),
    })
    emit('next')
  } finally {
    profileSaving.value = false
  }
}

// ── 辰汐通行证 Device Flow / 回环直登（与 SettingsCloudSection 同款交互）──
const cloudStatus = ref<CloudAuthStatus>({ state: 'loggedOut' })
const cloudLoading = ref(false)
/** authorized 自动进入下一步只触发一次 */
let autoAdvanced = false
let unsubscribe: (() => void) | null = null

const applyCloudStatus = (next: CloudAuthStatus): void => {
  cloudStatus.value = next
  if (next.state === 'authorized' && !autoAdvanced) {
    autoAdvanced = true
    emit('next')
  }
}

const startPassportLogin = async (): Promise<void> => {
  if (cloudLoading.value) return
  cloudLoading.value = true
  try {
    applyCloudStatus(await window.api.cloud.login())
  } catch {
    applyCloudStatus({ state: 'error', error: 'unknown' })
  } finally {
    cloudLoading.value = false
  }
}

const cancelPassportLogin = async (): Promise<void> => {
  try {
    applyCloudStatus(await window.api.cloud.logout())
  } catch {
    // 失败时等待状态推送兜底
  }
}

const openVerification = async (): Promise<void> => {
  try {
    await window.api.cloud.openVerification()
  } catch {
    // 打开失败保持等待态，可重试
  }
}

// ── 等待授权态：复制用户码（useClipboard 统一收口）──
const { copied, copyText, dispose: disposeClipboard } = useClipboard(1500)
onUnmounted(disposeClipboard)

const copyUserCode = async (): Promise<void> => {
  const code = cloudStatus.value.userCode
  if (!code) return
  // 剪贴板不可用时用户码仍可手动选中复制
  await copyText(code)
}

onMounted(() => {
  unsubscribe = window.api.cloud?.onStatus?.(applyCloudStatus) ?? null
  // 若进入向导前已是 authorized（本次会话早前登录过），不自动跳步，仅记录状态
  window.api.cloud
    ?.status?.()
    .then((s) => {
      // 只同步展示状态，不触发自动跳步（autoAdvanced 保持 false 由推送置位）
      if (cloudStatus.value.state === 'loggedOut') cloudStatus.value = s
    })
    .catch(() => {})
})

onUnmounted(() => {
  unsubscribe?.()
  unsubscribe = null
})
</script>

<template>
  <div class="welcome-step step-login">
    <div class="step-hero animate-fade-in">
      <div class="step-hero-icon login-hero-icon">
        <KeyRound :size="24" />
      </div>
      <div>
        <h2 class="step-hero-title">{{ t('welcome.loginTitle') }}</h2>
        <p class="step-hero-desc">{{ t('welcome.loginDesc') }}</p>
      </div>
    </div>

    <!-- 两选一模式卡 -->
    <div class="login-modes animate-slide-up">
      <button
        v-for="m in modes"
        :key="m.key"
        :class="['login-mode-card', { active: mode === m.key }]"
        @click="mode = m.key"
      >
        <component :is="m.icon" :size="18" />
        <span class="login-mode-card__label">{{ t(`welcome.loginMode.${m.key}`) }}</span>
        <Check v-if="mode === m.key" :size="14" class="login-mode-card__check" />
      </button>
    </div>

    <!-- a) 辰汐通行证 -->
    <div v-if="mode === 'passport'" class="login-body animate-fade-in">
      <!-- 等待授权确认 -->
      <template v-if="cloudStatus.state === 'pendingAuth'">
        <p class="login-hint">{{ t('welcome.passportPendingHint') }}</p>
        <div class="passport-user-code">{{ cloudStatus.userCode || '—' }}</div>
        <div class="passport-tools">
          <button type="button" class="passport-copy-btn" @click="copyUserCode">
            <Check v-if="copied" :size="13" />
            <Copy v-else :size="13" />
            <span>{{ t(copied ? 'welcome.passportCopied' : 'welcome.passportCopy') }}</span>
          </button>
        </div>
        <div class="step-actions">
          <LumiButton variant="primary" size="lg" block @click="openVerification">
            <template #icon>
              <ExternalLink :size="16" />
            </template>
            <span>{{ t('welcome.passportOpenPage') }}</span>
          </LumiButton>
          <LumiButton variant="ghost" size="lg" @click="cancelPassportLogin">
            <template #icon>
              <X :size="16" />
            </template>
            <span>{{ t('welcome.passportCancel') }}</span>
          </LumiButton>
        </div>
        <div class="passport-waiting">
          <Loader2 :size="14" class="passport-waiting__spinner" />
          <span>{{ t('welcome.passportWaiting') }}</span>
        </div>
      </template>

      <!-- 登录失败 -->
      <template v-else-if="cloudStatus.state === 'error'">
        <div class="form-error-banner">
          <span>{{ t('welcome.passportError') }}</span>
        </div>
        <div class="step-actions">
          <LumiButton variant="primary" size="lg" block :loading="cloudLoading" @click="startPassportLogin">
            <template #icon>
              <Cloud v-if="!cloudLoading" :size="16" />
            </template>
            <span>{{ t('welcome.passportRetry') }}</span>
          </LumiButton>
        </div>
        <div class="login-skip-row">
          <button class="skip-link" @click="emit('next')">{{ t('welcome.loginLater') }}</button>
        </div>
      </template>

      <!-- 未开始 / 未登录（已登录过则按钮置禁用并提示） -->
      <template v-else>
        <p class="login-hint">
          {{ cloudStatus.state === 'authorized' ? t('welcome.passportAlready') : t('welcome.passportHint') }}
        </p>
        <div v-if="cloudStatus.state === 'authorized'" class="step-actions">
          <LumiButton variant="primary" size="lg" block @click="emit('next')">
            <span>{{ t('welcome.btnNext') }}</span>
            <ChevronRight :size="16" />
          </LumiButton>
        </div>
        <div v-else class="step-actions">
          <LumiButton variant="primary" size="lg" block :loading="cloudLoading" @click="startPassportLogin">
            <template #icon>
              <Cloud v-if="!cloudLoading" :size="16" />
            </template>
            <span>{{ cloudLoading ? t('welcome.passportStarting') : t('welcome.passportStart') }}</span>
          </LumiButton>
        </div>
        <div v-if="cloudStatus.state !== 'authorized'" class="login-skip-row">
          <button class="skip-link" @click="emit('next')">{{ t('welcome.loginLater') }}</button>
          <span class="skip-hint">{{ t('welcome.loginLaterHint') }}</span>
        </div>
      </template>
    </div>

    <!-- b) 个人档案（纯本地，无登录语义；AI 该知道的事） -->
    <div v-else-if="mode === 'profile'" class="login-body animate-fade-in">
      <p class="login-hint">{{ t('profile.desc') }}</p>
      <div class="profile-fields">
        <div class="form-group">
          <label>{{ t('profile.nickname') }}</label>
          <LumiInput v-model="profileNickname" type="text" :placeholder="t('profile.nicknameHint')" autocomplete="off" />
        </div>
        <div class="form-group">
          <label>{{ t('profile.aiCallName') }}</label>
          <LumiInput v-model="profileAiCallName" type="text" :placeholder="t('profile.aiCallNameHint')" autocomplete="off" />
        </div>
        <div class="form-group">
          <label>{{ t('profile.aboutMe') }}</label>
          <textarea
            v-model="profileAboutMe"
            class="profile-textarea"
            :placeholder="t('profile.aboutMeHint')"
            rows="4"
          ></textarea>
        </div>
      </div>
      <div class="step-actions">
        <LumiButton variant="primary" size="lg" block :loading="profileSaving" @click="saveProfileAndNext">
          <span>{{ t('profile.saveAndNext') }}</span>
          <ChevronRight :size="16" />
        </LumiButton>
      </div>
      <div class="login-skip-row">
        <span class="skip-hint">{{ t('profile.localOnly') }}</span>
      </div>
    </div>

    <!-- c) 跳过 -->
    <div v-else class="login-body animate-fade-in">
      <p class="login-hint">{{ t('welcome.loginSkipDesc') }}</p>
      <div class="step-actions">
        <LumiButton variant="primary" size="lg" block @click="emit('next')">
          <span>{{ t('welcome.loginSkipBtn') }}</span>
          <ChevronRight :size="16" />
        </LumiButton>
      </div>
      <div class="login-skip-row">
        <span class="skip-hint">{{ t('welcome.loginLaterHint') }}</span>
      </div>
    </div>

    <div class="step-back animate-fade-in">
      <button class="skip-link" @click="emit('prev')">{{ t('welcome.btnBack') }}</button>
    </div>
  </div>
</template>

<style scoped>
.welcome-step {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: var(--space-5);
}

/* step-hero / step-hero-icon / step-hero-title / step-hero-desc 见 steps-shared.css */

.login-hero-icon {
  background: var(--lumi-brand-gradient-soft);
  color: var(--lumi-brand);
}

/* 两选一模式卡 */
.login-modes {
  width: 100%;
  display: flex;
  gap: var(--space-2);
}

.login-mode-card {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: var(--space-1);
  padding: var(--space-2) var(--space-3);
  border-radius: var(--radius-lg);
  border: 1px solid var(--border);
  background: var(--surface);
  color: var(--text-secondary);
  font-size: var(--text-sm);
  font-weight: var(--font-medium);
  cursor: pointer;
  transition: all var(--transition-normal);
}

.login-mode-card:hover {
  border-color: var(--lumi-brand-border);
}

.login-mode-card.active {
  border-color: var(--lumi-brand);
  background: var(--lumi-brand-light);
  color: var(--lumi-brand);
}

.login-mode-card__check {
  flex-shrink: 0;
}

/* 内容体 */
.login-body {
  width: 100%;
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
}

.login-hint {
  font-size: var(--text-sm);
  color: var(--text-secondary);
  line-height: 1.6;
  margin: 0;
  text-align: center;
}

.form-error-banner {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  padding: var(--space-2) var(--space-3);
  border-radius: var(--radius-md);
  background: color-mix(in srgb, var(--lumi-danger) 12%, transparent);
  color: var(--lumi-danger);
  font-size: var(--text-sm);
}

/* 通行证等待授权 */
.passport-user-code {
  padding: var(--space-4);
  border: 1px dashed var(--border-light);
  border-radius: var(--radius-md);
  background: var(--surface-hover);
  font-family: var(--font-mono);
  font-size: var(--text-2xl);
  font-weight: var(--font-semibold);
  letter-spacing: 0.35em;
  text-align: center;
  color: var(--lumi-brand);
  user-select: all;
}

.passport-tools {
  display: flex;
  justify-content: center;
  margin-top: calc(var(--space-1) * -1);
}

.passport-copy-btn {
  display: inline-flex;
  align-items: center;
  gap: var(--space-1);
  padding: 2px 8px;
  border: none;
  border-radius: var(--radius-sm);
  background: transparent;
  font-size: var(--text-xs);
  color: var(--text-muted);
  cursor: pointer;
  transition: color var(--transition-fast), background var(--transition-fast);
}

.passport-copy-btn:hover {
  color: var(--lumi-brand);
  background: var(--surface-hover);
}

.passport-waiting {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: var(--space-2);
  font-size: var(--text-xs);
  color: var(--text-muted);
}

.passport-waiting__spinner {
  animation: passport-spin 1s linear infinite;
  color: var(--lumi-brand);
}

@keyframes passport-spin {
  to { transform: rotate(360deg); }
}

/* 个人档案（纯本地）表单 */
.profile-fields {
  display: flex;
  flex-direction: column;
  gap: var(--space-3);
}

.profile-fields .form-group label {
  font-size: var(--text-sm);
  font-weight: var(--font-medium);
  color: var(--text-secondary);
}

.profile-textarea {
  width: 100%;
  padding: var(--space-2) var(--space-3);
  border: 1px solid var(--border);
  border-radius: var(--radius-md);
  background: var(--surface);
  color: var(--text);
  font-size: var(--text-sm);
  font-family: inherit;
  line-height: 1.6;
  resize: vertical;
  min-height: 80px;
}

.profile-textarea:focus-visible {
  outline: none;
  border-color: var(--lumi-brand);
}

.profile-textarea::placeholder {
  color: var(--text-muted);
}

/* 跳过 / 返回行 */
.login-skip-row {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: var(--space-1);
}

.step-back {
  display: flex;
  justify-content: center;
}

.skip-link {
  font-size: var(--text-sm);
  color: var(--text-secondary);
  text-decoration: underline;
  text-underline-offset: 3px;
  transition: color var(--transition-fast);
}

.skip-link:hover {
  color: var(--lumi-brand);
}

.skip-hint {
  font-size: var(--text-xs);
  color: var(--text-muted);
}

/* .step-actions 基础布局见 steps-shared.css */
.step-actions .lumi-btn--block {
  flex: 1;
}

button:focus-visible,
.lumi-btn:focus-visible {
  outline: none;
  box-shadow: 0 0 0 3px var(--focus-ring);
}
</style>
<style scoped src="./steps-shared.css"></style>
