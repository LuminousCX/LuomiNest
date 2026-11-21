<script setup lang="ts">
/**
 * 设置 → 个人档案（2026-11-15 站长拍板：原"登录 / 注册"本地账号降维为纯本地档案）。
 *
 * 定位=让 AI 认识你：昵称/AI 对你的称呼/关于我——无任何登录、注册、密码或凭据语义；
 * 云端生态身份统一走"通行证登录"分区（cloud）。数据存本机 config（不进云同步白名单）。
 * AI 人设注入（档案 → system prompt / 记忆主人轨）为后续批，此处先落数据面。
 */
import { onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { User, Save, Check } from 'lucide-vue-next'
import LumiButton from '../common/LumiButton.vue'
import LumiInput from '../common/LumiInput.vue'
import type { UserProfileConfig } from '@shared/ipc-types'

const { t } = useI18n()

const nickname = ref('')
const aiCallName = ref('')
const aboutMe = ref('')
const saved = ref(false)
const saving = ref(false)

onMounted(async () => {
  try {
    const profile: UserProfileConfig = await window.api.app.getProfile()
    nickname.value = profile.nickname || ''
    aiCallName.value = profile.aiCallName || ''
    aboutMe.value = profile.aboutMe || ''
  } catch {
    // main 不可达：留空表单
  }
})

const saveProfile = async (): Promise<void> => {
  if (saving.value) return
  saving.value = true
  try {
    await window.api.app.setProfile({
      nickname: nickname.value.trim().slice(0, 60),
      aiCallName: aiCallName.value.trim().slice(0, 60),
      aboutMe: aboutMe.value.slice(0, 2000),
    })
    saved.value = true
    window.setTimeout(() => {
      saved.value = false
    }, 1500)
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <div class="settings-panel animate-slide-up">
    <section class="settings-card">
      <div class="settings-card__header">
        <User :size="16" />
        <span class="settings-card__title">{{ t('settings.profile') }}</span>
      </div>
      <div class="settings-card__body lumi-stack-4">
        <p class="profile-desc">{{ t('profile.desc') }}</p>

        <div class="profile-field">
          <label>{{ t('profile.nickname') }}</label>
          <LumiInput v-model="nickname" type="text" :placeholder="t('profile.nicknameHint')" autocomplete="off" />
        </div>

        <div class="profile-field">
          <label>{{ t('profile.aiCallName') }}</label>
          <LumiInput v-model="aiCallName" type="text" :placeholder="t('profile.aiCallNameHint')" autocomplete="off" />
        </div>

        <div class="profile-field">
          <label>{{ t('profile.aboutMe') }}</label>
          <textarea
            v-model="aboutMe"
            class="profile-textarea"
            :placeholder="t('profile.aboutMeHint')"
            rows="5"
          ></textarea>
        </div>

        <div class="profile-actions">
          <LumiButton variant="primary" size="md" :loading="saving" @click="saveProfile">
            <template #icon>
              <Check v-if="saved" :size="15" />
              <Save v-else :size="15" />
            </template>
            {{ saved ? t('profile.saved') : t('profile.save') }}
          </LumiButton>
          <span class="profile-local-hint">{{ t('profile.localOnly') }}</span>
        </div>
      </div>
    </section>
  </div>
</template>

<style scoped>
.profile-desc {
  margin: 0;
  font-size: var(--text-xs);
  color: var(--text-muted);
  line-height: 1.6;
}

.profile-field {
  display: flex;
  flex-direction: column;
  gap: var(--space-1);
}

.profile-field label {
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
  min-height: 96px;
}

.profile-textarea:focus-visible {
  outline: none;
  border-color: var(--lumi-brand);
}

.profile-textarea::placeholder {
  color: var(--text-muted);
}

.profile-actions {
  display: flex;
  align-items: center;
  gap: var(--space-3);
}

.profile-local-hint {
  font-size: var(--text-xs);
  color: var(--text-muted);
}
</style>
