# Changelog

All notable changes to LuomiNest will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### 2026-11-22 · 审计修复批（B1 确认点取消失灵 + 插件禁用真实隔离 + B7 全局错误兜底 + 横幅让位 + 插件路由幂等）

> 背景：11-22 凌晨复查批，做完未及提交即因云任务方向转弯中断挂起（12 天后回归清场提交）。
> 另清理两具 untracked 尸体（LoginView/SettingsLoginSection 撤除批已删但盘上复活）与临时 i18n 脚本（键已核实全部入库）。

- **Fixed · 工作流确认点取消失灵（B1）**：WAITING_CONFIRMATION 阶段 `cancel_session` 只置 abort 标志打不断无超时的 `confirmation_event` 等待——确认阶段取消永不生效、前端永久 isRunning；现同步置拒绝路径结果（confirmation_result=False + "用户取消了执行计划"）并 set 事件唤醒挂起协程优雅收尾；新增回归测试钉住（旧实现该断言超时挂死）
- **Fixed · cxplugin 禁用真实隔离**：原 disable 仅改状态字段，事件照发、工具照被 LLM 调用——①registry.dispatch_event 对 DISABLED/ERROR 插件处理器跳过（事件面）；②disable 时从全局 tool_registry 摘除该插件工具并暂存 `_disabled_tool_stash`、enable 原样恢复，保持插件自身工具名单认知不变（工具面）；③占位插件（仅 manifest 无入口）缺入口文件由 error 降级 info 预期日志；新建 test_cxplugin_disable.py 6 用例
- **Added · 全局错误兜底（B7）**：主进程 uncaughtException/unhandledRejection 记日志不退出（不改生命周期）；渲染层 app.config.errorHandler 补组件 name/`__name` 追踪（window 层 error/unhandledrejection 已由 utils/logger.ts 统一注册，不重复挂载）——仅补日志可见性
- **Fixed · WebContentsView 验证码横幅让位通道**：BoundsConfig 增 `bannerHeight`（风控/验证码 DOM 黄条），calculateBounds 的 y/height 随之让位；渲染层 watch showCaptchaBanner 同步；截图预览弹层/ErrorPage 等渲染层浮层恢复挂载统一调度（须主进程先摘视图才可见）
- **Fixed · 插件视图路由同步幂等重写**：原 initPluginRoutes/syncPluginRoutes 私有判重集合在"同名视图原位覆盖"时跳过 addRoute 致 router 持续持有旧组件——contributions 增 `registryVersion` 计数器（覆盖不改变 length 必须精确触发）+ 组件 markRaw 防深度代理；main.ts `syncPluginViewRoutes` 按 route name 先 removeRoute 再 addRoute 保证覆盖生效与重复调用幂等；旧双路径函数删除
- **Changed · z-index 裸值收编 token**：渲染层约 40 组件/视图/样式裸数值（60/1000/10/1 等）全部换 `--z-*` 刻度；`resize-handle` 压 1000 降 `--z-sticky` 并注明不得盖过模态遮罩；CloudSeatEntry 下拉 60→`--z-dropdown` 等

### 2026-11-15 · 登录档案纠正批（本地账号降维个人档案 + 计时口径 20min/1h）

> 背景：审计撤除批实施途中站长纠正定位——"本地账号"不是登录概念，是**让 AI 认识你的纯本地个人画像**
> （无注册/密码/凭据）；云端通行证才是生态对接的唯一登录入口。本批把"删掉的本地账号"以
> **个人档案**形态重建，同时落站长 11-15 晨新计时口径。

- **Added · 个人档案（profile）全链路**：config 新增 `profile` 段（nickname/aiCallName/aboutMe/updatedAt，
  纯本地、**不进显示偏好云同步白名单**）；IPC `app.getProfile/setProfile`（trusted sender + 字段清洗截断）；
  欢迎向导步骤 2 恢复三选一：**通行证 / 个人档案 / 跳过**（预填已有档案）；设置页新分区
  "个人档案"（`/settings/profile`，替代原"登录 / 注册"位次）
- **Removed · 本地 JWT 登录语义（审计撤除批）**：删除 `LoginView.vue`、`SettingsLoginSection.vue`、
  `/login` 路由与守卫死分支（兜底改"阻断导航"——静态 token 由主进程首启生成恒在）、
  向导本地注册/登录表单与 `/auth/me` 身份检测（曾静默清除用户 JWT）、设置页"登录 / 注册"入口；
  后端 `/auth/*` 端点保留（AUTH_MODE=jwt 供未来无头部署，桌面 UI 不再触达）
- **Changed · 席位计时口径（站长 11-15 晨）**：单次会话默认 **20 分钟**、硬顶 **1 小时**到点自动释放
  （替代"预扣 1h/单次≤3h"）；seat-client 申请默认值与 mock 时间线同步，i18n 费率文案三语更新
- **Fixed · pnpm 全局命令失效**：`.npmrc` prefix 指向 `C:\Users\lumin\npm-global` 但该目录不在用户 PATH
  （PATH 仍为旧 `AppData\Roaming\npm`）；注册表 User PATH 追加 npm-global（幂等脚本+回读验证），
  新开终端即可用 pnpm
- 计划书升版 **v1.2**（`文档/规划/`）：档案纠正/计时口径/**旗舰场景立项**（文档→AI 代码→席位运行→
  图表回流，P1.5）/席位 pip 走 master Nexus 缓存（D7）/容器托管包周包月到期清空（D8）/四形态解冻 P2

### 2026-11-15 · 云电脑席位骨架批（入口三态 + seat-client + 登出注入 P0 修复）

> 背景：《20261115-云电脑×粉丝轻算力平台融合实施计划书》（`文档/规划/`，v1.1）——输入框左下角
> 「云电脑」入口（对标豆包云端执行环境定位），登录主站通行证后排队使用 K3S 云端席位；
> 本批=架构骨架（mock 全流程），真实 broker（主站批2 Java）上线前不出网。

- **Fixed · 登出后云端令牌注入 422（P0，审计报告 #1）**：`PUT /cloud/token` 原 `accessToken`
  `min_length=1`，登出后 main 侧 `loadCloudTokens()` 为 null 发空串必 422，后端残留旧令牌与
  `routingMode`（"已登出仍打云端"半开态，`CloudTokenStore.clear()` 全仓零调用）。改为空串=
  显式清空语义（clear+返回 configured=false），登录态与后端注入态收敛一致；新增
  `test_put_token_empty_access_token_clears_store` 钉住（test_cloud_routing 44 passed）
- **Fixed · 续期网络抖动误登出（审计 #7）**：`renewTokens` 原对任何异常一律 `signOutLocally`
  （网络瞬断=静默登出）；改为仅 OAuth 服务端明确拒绝（`CloudAuthError`，如 invalid_grant）
  才登出，网络类失败保留登录态 60s 后重试
- **Added · 云电脑席位骨架（计划书 T1~T6）**：main 进程 `cloud/seat-client.ts`（批2契约用户面
  `/api/fan/seat/*` 类型+宽容解析+mock 模式：默认本地模拟"排队→上机→在席"时间线零出网，
  `LUOMINEST_SEAT_REAL=1` 切真实通道）；IPC `cloudSeat:{open,status,release}` 三通道
  （ipc-types/preload/ipc-handlers 全链路，`status` 附 `mock` 标记）；renderer
  `stores/cloud-seat.ts` 三态机（idle/queued/active，4s 轮询，登录门槛收口
  `logged_out`）；入口组件 `components/cloud/CloudSeatEntry.vue`（主窗聊天与工作台两宿主
  `#tools` slot 挂载，仿 workflow-toggle 样式约定：未登录引导通行证登录/空闲选档上机/
  排队位次/在席剩余分钟+打开席位走内置浏览器+下机）；设置页云分区只读席位卡
  （authorized 态显示）；i18n 三语 `chat.cloudSeat.*` 与 `settingsEx.cloud.seat*`（无 emoji）
- **Config · 席位 broker 端点**：`CloudConfig` 新增 `seatApiBase`（生产默认
  `https://api.luminouschenxi.com`，主站 api 域承载批2契约用户面，与从站 baseUrl 分域），
  env `LUOMINEST_SEAT_API_BASE` 联调覆盖

### 2026-11-10 · 打包路径诊断修复批（5 真 bug）+ 后端依赖治理与打包瘦身（-65.7MB）

> 背景：三方审计确认发布产物停在 09-14 的 0.8.0（落后 59 提交，含死 thumbnail 旧 manifest、
> 缺 webp/gif 过滤、CDN Cubism Core 被 CSP 拦截三重历史根因），重跑 build-all.ps1 出 0.8.5 新包即可
> 消掉大半"打包版挂而 dev 正常"；本批处置重打包后仍存在的 5 个真 bug 与体积六连。

- **Fixed · imported 皮套双存储漂移（P1）**：Electron 写 `userData/live2d/`、后端读
  `Data/backend/avatar/`，互不知情致后端 `/avatar/manifest` 的 imported 恒空、工坊看不到导入皮套。
  改为主进程拉起后端时注入 `LUOMINEST_AVATAR_IMPORT_DIR`（指向 PATHS.live2d），后端
  Settings 增设 `AVATAR_IMPORT_DIR`（env 优先回退原值），avatar_manifest 以 mtime 惰性刷新合并
  Electron 的 imported-models.json（字段映射：url→path 按 host==type 分新格式/legacy 两支，
  list_models/get_model 锁内刷新使运行时导入即时可见，无需重启后端）；协议 imported 基准同步
  改 `getImportedBasePath('live2d')`→`PATHS.live2d` 对齐实际落盘目录；`/avatar/import` 占位路径
  注释与基准口径一并对齐
- **Fixed · builtin 皮套 binding 不持久化（P1）**：voice/expression_map 覆盖此前只活在后端进程内存，
  重启即回默认（打包版"表情错乱"观感来源）；按原注释设计补齐——override 存入
  imported-manifest.json 扩展字段、加载时回读合并，配套单测验证"set override → 重建实例 → 仍在"
- **Fixed · pixel/png 模型开桌宠恒回退 llny（P2）**：resolveModelLoadInfo 对非 live2d 返回 null
  致 openDesktopPet 走 fallback；放行 pixel/png 的 modelInfo 全链路贯通
  （AvatarView→avatar-control store→IPC→desktop-pet→渲染层按 type 分发
  live2d/pixel/png 三渲染器，双 canvas v-show 互斥），初始模型编进 loadFile hash 消除
  800ms 延迟闪默认，未知类型仍回退 llny
- **Fixed · 导入皮套名含大写必挂（P2）**：standard scheme hostname 被 Chromium 小写化，
  legacy 分支拿 hostname 当目录名致 `MyModel`→`mymodel/` 404；参照 bg-protocol 同款修法：
  协议 handler 从原始 URL 提取 host 保留大小写 + `findDirCaseInsensitive` 大小写不敏感兜底
- **Fixed · 主窗/桌宠 CSP onHeadersReceived 互相覆盖（P2）**：两者均在 default session 注册致
  后注册者全 session 覆盖（打包版主窗实际吃到桌宠宽 CSP）；新建 csp-registry.ts 单点注册，
  webContents.id→角色注册表按 sender 分发，主窗/桌宠/聊天小窗三窗口接入；浏览器标签页
  独立 partition 不受影响，未注册窗口不注入 CSP（比旧行为更严格）
- **Security · fetchUrl IPC 入口校验（P2）**：url 参数零校验即可被 `webSecurity:false` 的
  WebContentsView 加载（file:/data: 纵深缺口）；入口加 http/https 白名单，违规明确报错并记日志
- **Fixed · favicon 绝对路径（P3）**：index.html `href="/favicon.svg"` 打包后解析到盘符根，改 `./`
- **Changed · live2d extraResources filter 兜底（P3）**：扩展名白名单追加 `**/*.json`，防未来新模型
  带普通 .json 在打包版被静默过滤（dev 正常打包 404 的经典分叉源）
- **Removed · 后端依赖治理与打包瘦身（体积六连，-32.3%）**：①`pymupdf>=1.28.2,<2.0` 钉死——
  无上限声明已被拉到 2.1（连带 onnxruntime 41.7MB+networkx），下一次构建将膨胀 ~120MB，本批拆雷；
  ②删 pillow（全库 0 引用）、aiohttp（仅 edge-tts 传递依赖）；③python-a2a 移入
  `[project.optional-dependencies].a2a`（唯一引用 a2a_tool.py 有 ImportError 降级，连带甩掉
  botocore 22MB/flask/langchain 全家桶）；④hiddenimports 删 openai/anthropic/redis/asyncpg/
  pgvector/postgresql 方言（app 0 引用的"未来分布式"占位）；⑤excludes 补
  python_a2a/onnxruntime/networkx/pip/coverage 等（wheel 因 PyInstaller vendored-alias 钩子不可排，
  已留注释）；⑥datas plugins/skills 改 `_collect_tree()` 过滤 data/__pycache__/.git/*.pyc
  （顺带修隐私：cxp-pdf-reader 用户上传件 ~20MB 不再进发布包）；⑦upx_exclude 补
  vcruntime/msvcp/libcrypto/libssl 等防杀软误报。实测 dist 213,640,250 → 144,732,741 字节
  （净减 65.7MB）；产物抽查 `_internal` 零残留、avatar-manifest 在位、hidden import 缺失 0 条
- 验证：vue-tsc web+node 双配置 0 错误；`py_compile` 三文件通过；pytest 21 passed（avatar 定点）+
  3 passed（attachment/pdf 定点，pymupdf 降级无回归）；新建 `tests/unit/test_avatar_manifest.py`
  11 用例；`fitz` 降级至 1.28.2 确认；改动的 JSON `json.load` 可解析
- 附注：`frontend/resources/backend/` 旧 exe 由 build-all.ps1 统一刷新（本批未触碰），
  发布前务必全链路重跑出 0.8.5 包；pymupdf4llm/pymupdf-layout 已随拆雷从 venv 卸载

### 2026-11-05 · 审计修复批（ebd060b）+ 桌宠聊天窗令牌化与去 emoji（11-03 审计 §二 P1/§六/§九-1/10/11 前半）

- **Added · `/auth/change-password` 改密端点（P1-8，ebd060b）**：需登录态，旧密码校验（async）+
  新密码复用注册策略，成功后 token_version +1 全量吊销旧会话；找回密码按产品裁定不做
  （本地单用户场景走云端通行证侧，裁定入档）
- **Fixed · 客户端接通会话续期（ebd060b）**：useApi 收 401 且持有 refresh token 时
  POST `/auth/refresh` 换新会话并重试原请求一次，失败清死 token；文档债补齐——
  refresh 进程内锁的单进程部署约束、FIFO=10 的误伤语义（第 11 端淘汰最旧 jti 后
  该端刷新被判重放→全量吊销）均有注释说明
- **Fixed · 10-30 审计修复批入账**（代码已在 6c74dc0/7730b82）：P0-2 打包根因
  （avatar-manifest 随 PyInstaller 打包 + 三层静默失败转显式诊断通道 + 工坊错误卡片挂载 +
  extraResources 补 webp/gif + thumbnail 死引用清理）；P1-9 refresh 轮换 + 重放全量吊销 +
  存量库 ALTER 补列；登录/注册 bcrypt 切 async 变体不再阻塞事件循环
- **Changed · 桌宠聊天窗令牌化（P1，本批）**：DesktopPetChatView.vue 整套硬编码色值
  （#a78cdd/#8066d1/#d75f78 等十余处+渐变）全部改消费既有 `--lumi-*` 语义令牌
  （brand-gradient/danger/text 系），气泡底色与浮窗投影无对应语义故新增
  `--pet-bubble-bg`/`--pet-bar-shadow` 令牌（亮/暗值配对，随 data-theme 切换）；
  完成后该文件 0 处裸 hex
- **Removed · 用户可见 emoji 清理（P2，本批）**：i18n 三语 features.json 21 处
  （⚠️/🌐/🔒/👥 当图标）删除 emoji 保留文字（scope 三徽章已有配色类区分，
  scopeOption 三项位于 `<select>` 无法挂图标）；backend `explore_tools.py` 工具分类名
  8 处 emoji 改纯文本
- 验证：vue-tsc 0 错误；`py_compile explore_tools.py` 通过；三语 features.json `json.load` 可解析

## [0.8.5] - 2026-10-13

> 返修批：修复主智能体设置页共享样式引用路径错误（同一错误曾令 v0.8.4 三平台打包全部失败，并在 dev 模式下毒害 vite 模块图——报错遮罩挡住全部交互、定时任务时间轴样式塌陷）；站内信从左上角窄弹层改为居中弹窗。
> Fix batch: shared-style import path fix (the same error failed all three v0.8.4 packaging jobs and poisoned the dev-mode vite module graph — error overlay blocked all interaction and the task-timeline styles collapsed); the inbox moved from the cramped top-left popover to a centered dialog.

### Fixed（修复）

- 主智能体设置页 `<style scoped src>` 路径 `./preset-avatar-shared.css` → `../common/preset-avatar-shared.css`：dev 下该 ENOENT 毒害 vite 模块图（报错遮罩挡住全部交互、通行证登录不可用；定时任务时间轴 scoped 样式块丢失致高度塌陷只剩标题条），CI 下三平台打包全部失败 — Fixed the shared-style import path: the dev-mode ENOENT poisoned the vite module graph (error overlay blocked all interaction including passport login; task timeline lost its scoped styles and collapsed to a title strip), and the same path failed all three v0.8.4 packaging jobs

### Changed（变更）

- 站内信改版：左上角 300px 窄弹层（标题截断、无正文、贴边）改为 640px 居中弹窗 InboxModal——未读计数、一键全部已读、标题+正文两行+时间、可滚动列表；左上角铃铛保留未读红点作为唯一入口；三语 i18n 对齐 — Inbox redesign: the 300px top-left popover (truncated titles, no content) is replaced by a 640px centered dialog with unread count, one-click mark-all-read, title + 2-line content + time, and a scrollable list; the bell keeps its unread dot as the entry; i18n aligned across zh/en/ja

## [0.8.4] - 2026-10-12

> 本轮含两个批次：①「2026-10-05 链路审查修复包」（审查报告见 文档/2026年10月5日链路审查/，五链路 11 个跨链路 P0 与 10 个 P1 精选全部处置）：
> 平台对接安全止血（QQ 官方验签、微信个人版三连、WS 网关鉴权、Telegram/rest_api 入站死路打通）、
> 对话链路可靠性（workflow 落库、SSE 契约对齐、suggestions 竞态、regenerate 三重缺陷、消息持久 id）、
> 存储链路产品化（备份排除凭据 + 恢复上线、记忆 fail-loud、平台凭据加密入库）、
> 无头部署基线（DEPLOYMENT_MODE 双形态开关、SECRET_KEY 口令恢复包、Docker 单容器资产），以及一批接线债清偿与单测补强；
> ②「平台会话命令制 + 辰汐生态对接」（交接文档 2026-10-12）：平台域命令体系、生态头像通行证拉取、主站站内信全链路与通知偏好云同步。
>
> This round ships two batches: ① the "2026-10-05 chain-audit fix package" (all 11 cross-chain P0s and 10 selected P1s addressed):
> platform-ingress security hardening (QQ official webhook signature, wechat_personal triple fix, WS-gateway auth, Telegram/rest_api inbound paths),
> conversation reliability (workflow persistence, SSE contract alignment, suggestions race, regenerate triple defect, message persistent ids),
> storage productization (credential-free backups + restore shipped, memory fail-loud, platform credentials encrypted at rest),
> and the headless-deployment baseline (DEPLOYMENT_MODE switch, SECRET_KEY recovery package, single-container Docker assets);
> ② "platform command governance + Chenxi ecosystem integration" (handoff 2026-10-12): platform command set, ecosystem avatar via passport, main-site inbox end-to-end and cloud-synced notification preferences.

### Added（新增）

- 平台命令体系（命令制拍板落地）：`/help`（命令清单）、`/new`（唯一开新会话入口）、`/memory`（用户轨记忆摘要，群聊只出全局画像防私聊记忆泄露）；命令在 LLM 之前短路、未知命令回复引导不进模型，`/usr/local` 等非命令形态不误伤 — Platform command set: /help, /new (the only way to open a new platform conversation), /memory (user-track facts, group chats see global-scope only for privacy); commands short-circuit before the LLM, unknown commands get guidance instead of model calls, and path-like text is never mistaken for a command
- 平台会话存量垃圾清理：历史手动新建产生的「unknown 私聊 default-*」映射与空会话一次性幂等清理（有消息的异常存量仅解除映射不删数据） — One-time idempotent cleanup of legacy "unknown private default-*" sessions left by the removed manual-create endpoint (message-bearing oddities are unmapped, not deleted)
- 生态头像通行证拉取：主进程共享 `cloud-account` store（登录状态推送订阅 + 60s 站内信轮询），左上角侧栏与设置页用户资料处同步展示生态站头像，未登录回退占位图标 — Ecosystem avatar via passport: shared cloud-account store drives the sidebar brand avatar and settings-page profile avatar, with an icon fallback when logged out
- 主站站内信全链路：主站 `/connect/notifications`（通行证 SAS 链 opaque 内省鉴权）+ 桌面端 IPC `cloud:notifications/notificationsRead` + 左上角铃铛未读红点与消息面板（60s 轮询、单条/全部已读、未登录提示） — Main-site inbox end-to-end: /connect/notifications (passport SAS opaque introspection) + desktop IPC + top-left bell unread dot and message panel (60s polling, per-item/mark-all read)
- 通知偏好云同步：设置→通知四项（桌面通知/免打扰时段/声音/消息预览）从 localStorage demo 升级为 configStore 持久化 + 从站偏好云同步（`notifications` 键），多端一致、远端修改即时回显 — Notification preferences (desktop notify / DND range / sound / preview) migrated from the localStorage demo to configStore + sub-site cloud sync (notifications key), consistent across devices with live remote apply

### Changed（变更）

- 平台会话不再支持手动新建：删除 `POST /platforms/instances/{id}/conversations/new` 端点（前端按钮已于 0.8.3 批次移除），开新会话唯一入口为平台消息 `/new` 命令 — Manual platform-conversation creation removed (API endpoint deleted; /new command is the only entry)

- 备份/恢复产品化：`GET/POST /api/v1/backup/{list,create,restore,delete}` 四端点 + 设置→隐私与安全页「数据备份与恢复」卡片（强确认对话框、恢复后凭据重配清单）；备份包排除全部凭据文件（auth_token/secret_key*/jwt_secret_key*）并写入 `_backup_manifest.json` 指引；恢复优先经 sqlite3 backup API 按页写回现库（运行中热恢复），损坏库回退整文件替换 — Backup/restore productization: four API endpoints + settings-page card with confirm dialog and credential re-setup checklist; backups exclude all credential files and embed a manifest; restore prefers paged write-back via the sqlite3 backup API (hot restore while running)
- SECRET_KEY 口令恢复包：`python -m app.security.crypto.secret_key_manager create-recovery|recover`（PBKDF2-HMAC-SHA256 600k 迭代加密密钥副本，口令不落盘）；换机/容器重建后凭恢复包找回全部加密数据，无包时报错给出三条出路指引 — SECRET_KEY recovery package CLI (passphrase-encrypted key copy, passphrase never stored); recover all encrypted data after machine migration, with actionable guidance when absent
- `DEPLOYMENT_MODE=desktop|headless` 双形态开关 + `LUOMINEST_HOST/PORT` 配置化：desktop 默认行为逐字不变；headless 下凭据三选一强校验（env 注入 token / 卷内 token 文件 / jwt+密钥），不满足拒绝启动；`LUOMINEST_AUTH_TOKEN` 注入后不落盘 — DEPLOYMENT_MODE switch + configurable HOST/PORT: desktop defaults unchanged; headless enforces one-of-three credential sources at boot or refuses to start; env-injected auth token never touches disk
- Docker 无头部署资产：`docker/{Dockerfile,docker-compose.yml,README.md}` + 根 `.dockerignore`——多阶段构建、非 root、HEALTHCHECK、compose 缺 token 拒启、数据/插件/技能三 named volume；本机已实测 build + compose 全链路（healthy/401/200/fail-closed） — Docker headless assets: multi-stage build, non-root, HEALTHCHECK, compose refuses without token, three named volumes; locally verified end-to-end (build + compose run healthy/auth 401/200)
- 平台消息去重接线：`MessageDeduplicator` 接入 `platform_router.handle_platform_message` 入口（键=`instance:message_id:载荷指纹`，LRU 2000 条 + TTL 300s，原子 check_and_mark），微信系 5s 重推/QQ 事件重发/telegram 重启重拉不再重复回复；`TextBatchAggregator` 以锁前等待模式接线、默认关闭（`message_batch_enabled` 逐实例开启） — Platform dedup wired into the router entry (bounded LRU+TTL, atomic check-and-mark) killing duplicate replies from re-push/replay; optional per-instance message batching (off by default)
- 适配器七态可观测：`/instances` 全部实例端点合并 `adapterStatus/healthy/uptimeSeconds/adapterError/errorCount`（只读内存快照，不做网络探测）；`LogSanitizer` 接入 `PlatformLogger` 唯一日志出口（message+details 递归脱敏，补充 bot token URL 形态规则） — Adapter seven-state observability merged into every /instances response (in-memory snapshot only); LogSanitizer wired at the single platform-logger sink (recursive details masking + bot-token URL rule)
- 平台实例凭据加密入库：`enc:v1:` 前缀字段级加密（复用 SECRET_KEY 派生 AES，与 provider_credentials 同密钥体系），启动时幂等迁移存量明文；`/instances` 响应凭据一律 `"******"` 掩码、PATCH 哨兵剔除防前端回传清空 — Platform instance credentials encrypted at rest (`enc:v1:` field-level, idempotent boot migration); /instances responses mask credentials and PATCH strips mask sentinels
- 用户消息持久 id：`conversation_messages` 全部行落库即有 uuid（SCHEMA v5 幂等回填存量行）；请求支持 `client_message_id` 幂等去重，done chunk/响应带出 `message_id`/`user_message_id`，前端以服务端 id 替换本地占位——删除/引用/重生成定位全面修通 — Persistent message ids for every row (SCHEMA v5 idempotent backfill); `client_message_id` dedup; done chunk carries server ids that replace frontend placeholders
- QQ 官方 op=13 回调地址校验应答（`plain_token`+`event_ts` 按 AppSecret 派生 Ed25519 签名回包，端点对 dict 应答裸 JSON 透传），控制台回调校验可过 — QQ official op=13 callback-URL verification reply (Ed25519 signature from AppSecret; endpoint passes dict replies through verbatim)
- Telegram 入站闭环：长轮询（offset 推进/退避/allowed_updates）+ 可选 webhook 模式，消息→Agent→sendMessage 回写全链路；rest_api 入站闭环：`POST/GET /platforms/instances/{id}/rest/messages`（X-API-Key 常量时间校验，回答回调推送或轮询拉取） — Telegram inbound loop (long-polling + optional webhook, full Agent round-trip); rest_api inbound loop with two endpoints (constant-time API key, callback push or poll reply)
- 平台实例重启自恢复：lifespan 启动钩子按 `enable=True` 并发自动拉起全部实例，失败实例置 ERROR + `start_failed` 事件（UI 可见） — Auto-restart of enabled platform instances on app boot; failures land in ERROR + instance events

### Changed（变更）

- WS 网关（minecraft/game_websocket）默认绑定 0.0.0.0 → 127.0.0.1，新增握手 token 鉴权：配了 token 一律校验，未配 token 仅回环匿名可入（非回环连接 close 1008），共享 `ws_gateway_auth` 工具 — WS gateways default to loopback with handshake-token auth (token set ⇒ always verified; no token ⇒ loopback-anonymous only, close 1008 otherwise)
- wechat_personal 群聊默认 @ 门槛（复用 per-group 群配置，私聊不受限）、webhook 共享 token 强制鉴权（Fail-Closed）、自消息过滤三重修复（真实 self_wxid 学习 + 群消息发言人字段错位修正 + 发送记录兜底），双 bot 死循环根除；Gewechat 网络异常不再静默回退 mock 二维码 — wechat_personal: group @-gate via per-group config, mandatory webhook token, triple self-echo filter (real self_wxid learning + group sender-field fix + sent-record fallback); mock QR fallback removed on network errors
- 取消语义统一：subagent_executor 结构化取消 re-raise（协作式取消保持返回文案契约），全仓核查 py3.12 下无其他吞 CancelledError 点；attachment PDF/DOCX 解析移出事件循环（asyncio.to_thread） — Unified cancellation: subagent_executor re-raises structured cancellation (cooperative cancel keeps contract); PDF/DOCX parsing moved off the event loop
- usage 累加修正：多轮工具调用的流式/非流式 usage 由覆盖改按次累加，done chunk 新增真实 `usage` 字段（与 `context_tokens` 估算双口径分名） — Usage now accumulates across tool rounds; done chunk carries real `usage` alongside the `context_tokens` estimate

### Fixed（修复）

- workflow 最终回复永不落库（P0）：engine.py 两处 `ChatService` 未导入 NameError 被 except 吞掉——改为既有延迟导入入口，落库失败升级 `logger.exception` — Workflow final replies were never persisted (unimported ChatService NameError swallowed); now uses the existing lazy-import entry with full-stack logging
- SSE 契约漂移三连（P1）：前端映射表补 `notice/usage/context_tokens`（降级提示全入口 toast）；EOF 未收到 done 视为断流走 onError（半截回答标「已中断」+ 重新生成入口） — SSE contract drift: notice/usage/context_tokens now mapped (degradation toast on all entries); EOF-without-done treated as broken stream (interrupted badge + retry)
- suggestions 后台任务全量回写丢消息（P1）：「读-改-写全量回写」改按消息 id 单行增量回写，spawn 移至 assistant 消息落库之后（顺带消除写错上一轮消息的窗口） — Suggestions background task no longer does full-conversation rewrite (per-message incremental update, spawned after the assistant message lands)
- regenerate 三重缺陷（P1）：非尾重生成按 message_id 原地截断重建、per-conv 流互斥（409 `CONVERSATION_STREAMING` + 前端「正在生成中」）、versions 归一 snake_case（读时兼容迁移）；顺带修复 regenerate 路由因 `RegenerateRequest` 缺 `skill_ids` 在 HEAD 上必 500 的存量 bug — Regenerate triple defect fixed (in-place truncate-by-message_id, per-conv stream mutex with 409, versions normalized snake_case); also fixes a pre-existing 500 (missing `skill_ids` field)
- 备份 zip 含明文凭据（P0）：见 Added 备份排除项 — Backup zip bundled plaintext credentials (see credential exclusion under Added)
- 记忆 load 失败缓存空数据 → 任意写入清空整轨（P0）：load 失败置 `_load_failed` 不缓存空数据，`mutate/save` 入口守卫拒绝覆盖式写入，恢复后自动解锁 — Memory store no longer caches empty data on load failure nor allows track-wiping writes in that state (fail-loud guard, auto-unlock on success)
- qq_official webhook 零验签（P0）：Ed25519 验签（X-Signature-Ed25519/Timestamp，AppSecret 派生密钥，官方算法），未配 secret/缺头/验签失败一律 401 — QQ official webhook now verifies Ed25519 signatures (fail-closed 401 on missing/mismatched material)
- minecraft RCON 命令注入面：target_player 白名单（`[A-Za-z0-9_]{1,16}`）+ say 文本控制字符中和，非法即拒发不降级广播 — Minecraft RCON command-injection surface closed (player-name whitelist + control-char neutralization)
- HA start() 永不返回（P1）：改为后台连接任务（首连失败进 ReconnectMixin 退避重连），停止时不再幽灵重连 — Home Assistant start() returns immediately (background connect + backoff reconnect, no ghost reconnect after stop)
- 注册元数据与实现漂移（P1）：websocket/rest_api/telegram/discord/xiaomi_iot 五个适配器 config_template 按实现实际读取键对齐（死键 `endpoint`/`webhook_url`/`command_register`/`guild_id`/`mi_user` 清除），新增「模板默认值可实例化」护栏测试 — Adapter config templates aligned with implementations for five adapters (dead keys removed) + instantiation guard test against future drift
- 守卫与回归测试补强：全轮共新增约 260 个单测（验签/WS 鉴权/去重/备份恢复/消息 id/迁移回填/取消传播/凭据加密等），全量套件 487 → 749 全绿 — ~260 new unit tests across the fixes; full suite 487 → 749 green

## [0.8.3] - 2026-09-27

> 本轮为「P0 硬伤修复包」（修改书见本地 文档/规划/20260926）：定时任务陪伴闭环、上下文压缩会话隔离与持久化、
> 传输安全加固（/mcp 鉴权 + QQ 反向 WS token 校验）、IoT 与内嵌 MQTT broker 联通（含 paho 客户端两处存量致命 bug 修复）、
> 天气多源缓存、非流式路径工具循环，一批工具注册/Provider 层小修，以及针对全部新增模块的一轮单测补强。
>
> This round is the "P0 hard-defect package": scheduled-task companionship loop, context-compression per-conversation isolation
> & persistence, transport security hardening (/mcp auth + QQ reverse-WS token check), IoT ⇆ embedded MQTT broker integration
> (incl. two pre-existing fatal paho client bugs), multi-source weather with caching, non-stream tool loop, a batch of
> tool-registry / provider-layer fixes, plus a round of unit-test reinforcement for all new modules.

### Added（新增）

- 定时任务闭环：任务触发结果按来源回投——网页会话收到带 `[定时任务]` 前缀的 AI 播报（开关 `SCHEDULER_RESULT_INTO_CHAT`，默认开）、平台任务回发群聊/私聊（显式目标优先），api 来源留任务记录；新建 `task_result_dispatcher` 并接入调度器事件回调 — Scheduled tasks loop: task results are routed back to their origin — web conversations receive an AI announcement prefixed `[定时任务]` (switch `SCHEDULER_RESULT_INTO_CHAT`, on by default), platform tasks reply to group/private targets (explicit target first), api-originated tasks keep results in the task record
- scheduled_tasks 表 SCHEMA v4 迁移：新增 `trigger_type`/`run_at`/`interval_seconds` 与 `origin_kind`/`origin_ref`/`origin_target` 六列，启动时探测补列并按遗留 `schedule_type` 回填（date 任务的时间不再以幻象 cron `"* * * * *"` 存储） — scheduled_tasks SCHEMA v4 migration adds six columns with idempotent backfill from legacy `schedule_type`
- /mcp Bearer 鉴权：首启自动生成 token（AES 加密落库 `config_items:mcp_server.token`，`GET /api/v1/mcp/token` 查看、`POST /api/v1/mcp/token/reset` 重置），`MCP_SERVER_AUTH` 开关默认开；MCP 客户端管理器新增 streamable_http 传输（支持自定义 headers） — /mcp Bearer auth with auto-generated encrypted token (view/reset endpoints), `MCP_SERVER_AUTH` switch; MCP client manager gains streamable_http transport with custom headers
- QQ 反向 WS access_token 校验：同时接受 `Authorization: Bearer` 头与 `?access_token=` 参数，校验失败 close(1008)；rest_api/websocket 适配器非 loopback 未配凭证启动告警；主服务非 loopback 监听时多行醒目暴露告警 — QQ reverse-WS access_token verification (header or query param, close 1008 on failure); rest_api/websocket uncredentialled LAN-exposure startup warnings; prominent multi-line warning when the main service listens on non-loopback
- 天气服务：`WeatherService` 双源链 wttr.in → Open-Meteo（免 key，WMO 代码全量中文映射）→ 兜底文案，同城市 LRU 缓存 30 分钟 — Weather: dual-source chain wttr.in → Open-Meteo (keyless, full WMO-code zh mapping) → fallback text, 30-min per-city LRU cache
- 设备遥测缓存 `TelemetryCache`：订阅 `luominest/+/status`（含固件直连简写与 `luominestai` 旧前缀），内嵌 broker 经 loopback 直连；`iot_get_sensor_data` 缓存优先、`iot_send_command` 内嵌模式直发 `luominest/device/{id}/command` — TelemetryCache service unifying the two MQTT chains; IoT tools now read the embedded-broker path first

### Changed（变更）

- 非流式对话（stream=false）接入工具循环：复用三级按需注入与 AgentRunner 中间件管线，与流式路径能力对齐（usage 改由管线内 UsageTrackMiddleware 统一记录） — Non-stream chat now runs the full tool loop via tiered injection + AgentRunner middleware pipeline, matching stream capabilities
- 上下文压缩按会话隔离并持久化：压缩器缓存 key 纳入会话 id，摘要与水位线落库（`config_items: conv.<id>.context_summary`），重启后免全量重摘，多会话摘要不再串扰 — Context compression is now per-conversation and persisted (summary + watermark), eliminating cross-session summary bleed and post-restart re-summarization
- 工具注册表 `register(tool, force=False)`：同名默认拒绝覆盖（防插件顶掉内置工具）；`platform_bridge_tool`/`mqtt_iot_tool` 的非法 `tier="standard"` 修正为 `domain` — Tool registry rejects silent same-name overwrite unless `force=True`; invalid `tier="standard"` corrected to `domain`
- Provider 层：`chat()` 复用懒加载连接池 client；记忆嵌入模型解析 fail-fast（仅 openai 系默认 `text-embedding-3-small`，新增 `MEMORY_EMBED_MODEL` 覆盖；换模型需重嵌入） — Provider layer: lazy pooled client in `chat()`; fail-fast embed-model resolution with `MEMORY_EMBED_MODEL` override
- 移除未使用的 `openai`/`anthropic` SDK 依赖（全库零 import） — Removed unused `openai`/`anthropic` SDK dependencies
- 新增模块单测补强：围绕 /mcp 鉴权中间件、暴露面告警、任务回投派发、遥测缓存、天气服务补 52 个单测，覆盖错误路径、降级链路与边界分支（全量套件 435 → 487 全绿） — Unit-test reinforcement: 52 new tests across the MCP auth middleware, exposure warnings, task-result dispatcher, telemetry cache, and weather service, covering error paths, fallback chains, and edge branches (full suite 435 → 487 green)

### Fixed（修复）

- 定时任务持久化（数据丢失级）：date 任务重启即丢（ISO 串被当 cron 解析抛错静默跳过）、interval 任务重启一律退化 3600s——现按 `trigger_type` 分支存取，重启后三类任务均正确恢复 — Scheduled-task persistence data loss: date tasks silently dropped after restart, interval tasks degraded to 3600s; both now round-trip correctly via `trigger_type`
- MQTT 客户端两处存量致命 bug：`reconnect_delay_set` 形参错误被静默吞掉导致客户端永远连不上、VERSION2 回调 `int(ReasonCode)` 异常杀死 paho 网络线程——修复后 mqtt_terminal 平台链路与遥测缓存端到端打通 — Two pre-existing fatal MQTT client bugs (swallow TypeError on reconnect params; `int(ReasonCode)` crash killing the paho network thread)
- 执行器异常不再伪装成任务完成：`_run_payload` 异常上抛，FAILED 状态可达，事件/投递/状态三侧一致 — Executor exceptions now propagate so task state truly reaches FAILED
- 文档烂账：`basic_tools` 移除未实现的"农历/节气"宣称、`browser_automation` 工具数 2→6 与规格表对齐 — Docstring rot fixed (unimplemented lunar-calendar claim removed; browser tool count 2→6)

## [0.8.2] - 2026-09-20

> 本版本聚焦「安全合规与加固」、「记忆系统性能与架构跃升」及「跨平台主 Agent 全量身份接管」：
> 包含 6 批次安全与架构审计全量收口（命令沙箱管道绕过防御、JWT Token 细粒度版本吊销与类型校验、
> 查询与日志深度脱敏、PBKDF2 动态盐密钥派生、跨库迁移与 WAL 恢复健全性）、
> 记忆系统重大性能突破（向量索引 25x 批量化与长连接池、(n,d) 矩阵并发检索、事实原子读改写与死代码清除）、
> 主 Agent 跨平台全量身份接管、多平台脚手架与防封实战指南、Minecraft 26.2 协议动态适配与遥测回退修复、
> 以及全套中英日三语社区规范与指示性文件体系。
>
> This release focuses on security hardening, memory subsystem performance leap, and cross-platform agent identity takeover:
> Comprehensive completion of security and architecture audit batches (command sandbox pipeline defense, JWT token version revocation,
> query and log redaction, PBKDF2 salted keys, robust cross-database migration and WAL recovery),
> major memory breakthroughs (vector retrieval 25x batching with keep-alive connection pool, (n,d) matmul candidate scoring, atomic store mutation),
> cross-platform primary agent identity takeover, Minecraft 26.2 dynamic compatibility & telemetry fix,
> and full trilingual (EN/ZH/JA) community health and indicator documentation.

### Added（新增）

- 平台与身份：统一主 Agent 跨平台全量身份接管、多平台脚手架与防封实战指南；Minecraft 26.2（协议 776）动态兼容补丁与自动 Bot 启动支持 — Platform & Identity: unified cross-platform identity takeover for the main agent, platform scaffolding & account safety guide; Minecraft 26.2 (protocol 776) dynamic compatibility patch & auto bot launcher
- 记忆体系：子 Agent 独立记忆轨开通、记忆注入闸门、事实与向量生命周期联动、记忆中枢可选页 — Memory: dedicated memory tracks for sub-agents, memory injection gates, fact-vector lifecycle linkage, configurable memory center view
- 国际化与社区：中英日三语指示性与规范文件体系（README / CONTRIBUTING / CODE_OF_CONDUCT / SECURITY）— Trilingual (EN/ZH/JA) community health & indicator documentation suite

### Changed（变更）

- 性能优化：记忆向量索引 25x 批量加速（HTTP RTT 6331ms→253ms）与长连接池、检索候选堆叠 (n,d) 单次 matmul 计算（10-100x）、分词预计算与词表剪枝 — Performance: 25x vector index batching (RTT 6331ms→253ms) with keep-alive pool, stacked (n,d) matmul candidate scoring (10-100x), tokenization precomputation
- 数据持久化：BaseRepository.save 单语句原子 upsert、存储层 store.mutate 原子读写消灭竞态、跨库迁移表清单 ORM 动态化与行级校验 — Data persistence: single-statement atomic upsert, atomic store.mutate against write races, dynamic ORM schema migration with row verification
- API 契约：RequestValidationError 422 统一转规范信封，回收站失败路径显式抛出 NotFoundError，调度器端点统一 ok 信封 — API Contracts: standardized 422 validation error envelopes, explicit NotFoundError on trash failure paths, unified scheduler ok envelopes

### Security（安全加固）

- 沙箱防御：validate_command 强化命令拆段安全审查，封堵管道符 `|` 与反引号/`$()` 命令替换绕过 — Sandbox: hardened command tokenization and validation, blocking pipe `|` and command substitution (`$()`, backticks) bypasses
- 鉴权治理：JWT token_type 校验（区分 access/refresh）、登出/吊销校验 token_version 并实时清空缓存；SECRET_KEY 派生升级为 PBKDF2 动态随机盐 — Authentication: strict token_type check (access vs refresh), real logout token_version verification with cache invalidation; PBKDF2 random-salted SECRET_KEY derivation
- 深度脱敏：请求日志 Query 参数与 URL 敏感键深度脱敏，禁止 HTTP ?token= query 鉴权回退，诊断日志导出自动抹除机密 — Redaction: deep query & URL secret parameter redaction, removal of HTTP ?token= query fallback, auto-redacted diagnostic logs
- 供应链安全：插件与市场下载强制主机白名单与 500MB 大小上限，字符集与路径规范防止遍历逃逸 — Supply Chain: strict trusted download host whitelist, 500MB payload guard, character set and path traversal validation

### Fixed（修复）

- 修复平台工具调用跟进大模型 400 报错与遥测数据回退 — Fixed platform tool call upstream 400 errors and telemetry data fallback
- 修复 OpenAI/DeepSeek 工具名称包含点号不兼容问题与 tool_call_id 规范化 — Sanitized dot-separated tool names for OpenAI/DeepSeek API compliance and normalized tool call IDs
- 修复备份恢复 WAL/SHM 残留重放损坏与并发文件锁冲突 — Fixed backup recovery WAL/SHM remnant replay corruption and concurrent file lock races

## [0.8.1] - 2026-09-16

> 本版本聚焦「可诊断性」与「首次体验」：统一日志中心与诊断上传、首启引导合规化
> （协议/隐私门禁 + 三语法律文本）、内置浏览器精简为只读、群友画像双轨记忆、
> 云端群聊与显示偏好云同步客户端、Home Assistant 设备列表接入。
>
> This release focuses on diagnosability and first-run experience: unified log center
> with diagnostic upload, compliance-ready onboarding (consent gate + trilingual legal
> texts), read-only built-in browser, per-member persona memory tracks, cloud group
> chat & display-preference sync clients, and Home Assistant device listing.

### Added（新增）

- 统一日志中心：前端/主进程/后端/平台四路日志归一，新日志页支持近 1000 条查看、来源与级别筛选、搜索、实时尾随（上翻暂停）、导出与轮转文件管理 — Unified log center: renderer/main/backend/platform logs merged into a new log page with recent-1000 view, source & level filters, search, live tail (pauses on scroll up), export and rotation-segment management
- 诊断日志上传：登录洛米通行证后可在日志页手动上传近期日志用于问题排查；上传前自动抹除令牌片段并丢弃附件类数据，云端保留 30 天，绝不自动上传 — Diagnostic log upload: manually upload recent logs from the log page after signing in to Lumi Pass; secrets redacted and attachments dropped before upload, kept 30 days server-side, never automatic
- 首次启动引导重编排：用户协议与隐私政策双勾选门禁（版本化同意记录）→ 语言选择 → 登录（洛米通行证 / 本地账号 / 稍后再说）→ 新手指引卡片 → 就绪 — Redesigned first-run wizard: dual-checkbox Terms & Privacy consent gate (versioned record) → language → sign-in (Lumi Pass / local account / later) → feature-tour cards → ready
- 新增用户协议页，隐私政策扩写：中国《个人信息保护法》专章、美国州法（CCPA/CPRA、VCDPA、CPA、CTDPA、UCPA）统一权利行使入口、未成年人保护、第三方处理与数据安全措施（三语） — New Terms of Service page; Privacy Policy expanded with a PIPL chapter, US state-law rights (CCPA/CPRA, VCDPA, CPA, CTDPA, UCPA) with a unified exercise channel, minors' protection, third-party processing and security measures (trilingual)
- 显示偏好云同步（可关闭）：语言、主题与协议同意记录跨设备同步，仅同步白名单字段；聊天、记忆、凭证等本地数据永不自动上云 — Optional display-preference sync: language, theme and consent record across devices, whitelisted fields only; chats, memories and credentials are never uploaded automatically
- 云端群聊客户端（服务开通后可用）：联系人面板云端群分组、创建/邀请/消息线程、增量拉取与失焦暂停轮询；服务未开通时优雅空态 — Cloud group chat client (activates when the service is live): cloud-group section in contacts, create/invite/message thread with incremental fetch and focus-aware polling; graceful empty state while unavailable
- 双轨记忆群友画像（实验性）：群聊按「平台+实例+成员」建画像轨，同一成员跨群共用；上下文自动注入在场群友画像摘要（受平台记忆写入开关控制） — Dual-track memory, member personas (experimental): per-member tracks keyed by platform+instance+sender shared across groups; in-context persona summaries injected for group chats (gated by the platform memory-write switch)
- 智能家居：Home Assistant 设备列表接入（12 类设备域、只读传感器标注），聚合端点对离线实例统一容错并标注跳过 — Smart home: Home Assistant device listing (12 device domains, read-only sensors labeled); aggregation endpoints skip offline instances gracefully with per-instance status
- 本地登录真化：替换演示性放行，注册/登录走真实后端鉴权；设置页云账号支持一键切换账号 — Local sign-in now performs real authentication (demo bypass removed); one-click account switching added for the cloud account

### Changed（变更）

- 内置浏览器精简为只读浏览：网址导航 + 加载成功自动截图（会话内历史、放大/复制/另存），移除表单填写、点击注入与 DOM 面板 — Built-in browser simplified to read-only browsing: URL navigation with automatic screenshots on load (session history, preview/copy/save); form filling, click injection and the DOM dev panel removed
- AI 侧浏览器工具收敛为 `browser_visit`（导航→等待→自动截图）与 `browser_screenshot` — AI-facing browser tools narrowed to `browser_visit` (navigate → wait → auto-screenshot) and `browser_screenshot`
- Splash 启动后恢复上次活跃页面（带路由表校验与防弹跳兜底）；云同步的偏好即时生效，无需重启 — Splash resumes the last active page (validated against the route table with anti-bounce fallback); synced preferences now apply immediately without restart
- Python 测试安全网 150→203（域策略/轨迹目录/群友画像块/设备列表映射等）；平台实例日志增加 5MB 轮转 — Python test suite 150→203 (domain policy, track dirs, persona blocks, device mapping); platform instance logs now rotate at 5MB

### Fixed（修复）

- 打包版内置皮套模型不可见：`avatar-manifest.json` 纳入版本控制并随包分发 — Built-in avatar models invisible in packaged builds: `avatar-manifest.json` is now tracked and shipped

## [0.8.0] - 2026-09-12

> 本版本合并 v0.7.7 之后的所有开发工作：9.11 调研 P0/P1/P2 全量修复、
> 聊天体验优化与打包链路统一。

### Added

- 工具检索（S1b）：`ToolRegistry` / `InternalToolRegistry` 新增 `search()` 轻量召回；workflow 工具注入改为「核心+召回全 schema、长尾仅名称、`tool.read` 按需取定义」；普通模式白名单并入召回结果与 meta 工具
- workflow 路径超长工具输出（>2000 字符）统一落盘 `tool_call_records` 并替换占位符，与 function calling 中间件同阈值
- `tool_call_records` 表新增 `scope` / `tool_type` 列（工具分层审计）
- 浏览器开发者面板新增「源码」tab（读取当前页 HTML）；统一搜索框组件 `SearchInput`
- 工坊模型管理：内置模型支持「隐藏/恢复」（localStorage 本地偏好，仅影响工坊列表，桌宠与 `luominest-avatar://` 协议加载不受影响）；导入模型支持删除（二次点击确认，连本地文件一并删除，此前删除逻辑无 UI 入口）；类型切换与工坊初始化自动跳过已隐藏模型
- CONTRIBUTING 新增「模型资产分发政策」：内置皮套/语音模型目录仅官方维护、不接受资产类 PR；用户导入模型存应用数据目录（userData），结构上不进 git 仓库
- 后端工具函数收口：`core/utils.parse_llm_json`（LLM 围栏 JSON 解析 4 份实现合一，含截断修复超集）、`AsyncKeyLocks`（按 key 双检锁 4 份合一）、`extract_llm_text` 超集化（支持 choices 嵌套解析）
- 后端公共件下沉：`runtime/provider/model_paths`（4 份模型目录解析合一）、`model_downloader`（sherpa STT/TTS 下载器合一）、STT 公共基类 `BaseSTTProvider`（音频解码/重采样/16k 采样率收口）、TTS `tts/_http.post_json_for_audio`（4 家云 TTS HTTP 模板合一）、平台侧 `AppTokenMixin`（QQ 官方/公众号/企微三份 token 管理合一）与共享 `parse_target`
- LLM 双协议适配器抽 `adapters/common.py`：可重试状态码/错误分类/推理清洗/工具调用合并/客户端生命周期 mixin，消除 chat_completions 与 anthropic_messages 间已分叉的 6 组重复
- `BaseRepository` 新增通用 `upsert_async` / `delete_by_provider_async`：5 份手写 upsert、2 份逐字重复的删除方法收口；conversation 门面 22 个 `*_async` 直连 repository 去掉双层 to_thread 包装
- Settings 新增 `MODEL_DOWNLOAD_TIMEOUT`(=600)、`PLATFORM_HTTP_TIMEOUT`(=15)，替换平台适配器散落的硬编码超时
- 大文件拆分（对外导出与行为不变）：`core/context/__init__`（789 行 5 类 → 5 模块）与 `core/workflow/register_tools.py`（2024 行 → tool_domains/ 7 个域模块 + 入口）
- 前端聊天公共层：`composables/useChatScroll`（滚动/ResizeObserver/贴底判断/isLastAssistantMessage 三份合一）、`composables/useChatSession`（输入态/模式切换守卫/发送参数公共编排）、`utils/ttsTextFilter.createCodeBlockFilter`（filterCodeForTts 两份合一）、`styles/chat.css`（逐字相同的聊天气泡样式入 `.lumi-chat-*` 命名空间，两端不同视觉体系原地保留）
- 备份恢复加固配套：`restore_backup` 增加 zip 完整性预检与解出库 `PRAGMA integrity_check`，不通过拒绝落盘；新增 `tests/unit/test_backup_manager.py`（备份存活/一致性、list_backups、损坏 zip 拒绝）
- 关键路径测试安全网 76→107：conftest 全局夹具（LUOMINEST_DATA_DIR 会话级临时库，pytest 不碰真实数据）；auth JWT 全链路、chat_service 记忆管线后台化行为、conversation keyset 分页、vector_store to_thread 化行为、context 纯文本注入零 embedding 共 21 用例
- 群聊拆表配套 `tests/unit/test_group_message_store.py` 10 用例（回填幂等、同构读回、追加语义）
- 前端新增 `composables/useChatWindow.ts`（消息列表尾部窗口化）与 `utils/markdown.renderMarkdownThrottled`（按消息 id 缓存 + 120ms 流式节流，最终输出逐字节一致）
- `package.json` 新增 `clean:out`（rmSync maxRetries 兜底文件锁）置于 build 链头部

### Changed

- 对话模式收敛为 普通/专业 双模式；存量 ultra 会话启动时自动归一为 standard，workflow 入参 ultra 自动归一
- 会话搜索提速：SQL 层 `instr()` 定位命中位置 + `LIMIT 50`，替换全字段 LIKE 扫描与 Python 逐行切片；前端防抖后才进入 loading 态并支持 AbortController 取消过期请求
- 搜索结果高亮逻辑收敛到 `utils/highlight.ts`；工作台搜索结果点击后滚动并高亮命中消息
- 后端全库时间戳统一 `core.utils.utc_now/utc_now_dt`；记忆目录/owner 前缀收口到 `engines/memory/store.py`（`agents_root`/`agent_memory_dir`/`OWNER_PREFIX` 等，替换 7 处手拼路径与 9 处 "owner:" 字面量）；默认音色常量 `DEFAULT_EDGE_VOICE` 收口到 `core/constants/voice.py`
- TTS 注册表更名 `LuminousChenXiTTSRegistry` → `LuomiNestTTSRegistry`（旧名保留别名兼容）；文档 03-接口规格修正 system/models/platforms 三处前缀失配与"约 49 处 HTTPException"过时描述，02-系统架构同步 services/Depends 工厂计数
- 依赖全量刷新（2026-09-06，venv 删除重建逐包验证）：`pyproject.toml` 下限同步为验证过的最新稳定版（fastapi 0.141.1 / pydantic 2.13.5 / sqlalchemy 2.0.52 / numpy 2.5.2 / mcp 2.1.1 等），extras/dev 同步；前端 pnpm 10.33.0→10.34.5、vue-tsc 3.2.6→3.3.11，node_modules 与 pnpm-lock.yaml 删除重装（npm/pip/maven 全程走内网 Nexus 镜像）
- `runtime/platform/infrastructure/retry.py` 重试调度改由 tenacity 承担（该依赖此前已声明但全库零使用）：对外 `RetryConfig` / `async_retry` / `RetryCallback` 接口、延迟公式与日志格式不变，异步 `on_retry` 经自定义 sleep 钩子保持"回调→睡眠"顺序，替换前 7 项行为用例全过
- `domains/social/agent_orchestrator._extract_json_plan` 收口到 `core/utils.parse_llm_json`（LLM JSON 提取第 5 处合一，顺带获得截断修复能力）
- 测试目录归位：tests/ 内 15 个 Phase 期独立自验脚本（模块级 `sys.exit` / `asyncio.run`，pytest 收集即 INTERNALERROR，且写死旧项目绝对路径）移至 `backend/scripts/selfcheck/` 并修复路径；`tests/` 仅保留 pytest 套件
- 记忆子系统异步化：`vector_store` / `extractor` / `memory_engine` / `context_service` 的同步 SQLite 读写与余弦扫描全部 `asyncio.to_thread` 化（对齐 repo 层既有约定），`batch_add` N+1 合并为单查询
- 非流式回复的记忆写入+蒸馏改为后台任务（对照 platform_router 模式），响应不再等待 LLM/embedding 往返；推荐问题生成移至 done 事件之后后台执行并写入 assistant version（前端 SSE 收到 done 即停读、事后推送不可达；done 不再被推荐问题 LLM 阻塞，推荐问题随对话重载展示）
- 构建产物治理：out/ 构建前清理，安装包不再打入陈旧 hash chunk（实测 1519 文件 94MB → 124 文件 9.7MB）
- 消息列表窗口化渲染：初始仅挂载最近 40 条，向上滚动按锚点补偿前扩 30 条（视口零跳动），长会话 DOM 不再线性增长；搜索定位自动展开全量，历史行动画抑制保持视觉一致；WorkspaceAgentChat/WorkspaceGroupChat 共用
- Electron IPC channel 全量常量化：100 个唯一 channel 收口 `shared/ipc-types.ts`（按域 + invoke/send/push 方向分组），main/preload 两端引用同一常量来源并经 `typed-ipc.ts` 类型收窄，channel 增改未登记即编译报错（运行时 channel 值零变化）
- 版本号 0.7.7 → 0.8.0（frontend/package.json 与 backend/pyproject.toml）
- 打包链路统一 electron-builder：Windows 改 NSIS 安装包 + 便携版（此前 electron-builder 只打 `dir` 中间产物、由 Inno Setup 接管安装器，与 CI/BUILD.md 宣称的链路互相矛盾），`build-all.ps1` 移除 Inno 依赖与 CI 完全同链路；架构收敛为构建 runner 原生（Win/Linux x64、macOS arm64），消除 arm64 包内装 x64 后端的残废产物；mac 图标新增 `icon.mac.png`（1024px，electron-builder 不接受 svg 低于 512px 的图标源）；可执行文件元数据（FileDescription）去除 "Electron桌面客户端" 字样，安装包/任务管理器/文件属性统一显示 LuomiNest
- release.yml 修正：pnpm 版本改从 packageManager 字段读取（避免 action-setup 版本冲突）；新增 TTS 模型下载步骤（extraResources 硬引用 `vits-melo-tts-zh_en`，CI 上缺失会导致三平台打包全挂）；electron-builder 统一 `--publish never`（Release 由独立 job 创建，避免双重发布）；macOS 跳过签名探测产出未签名包

### Fixed

- 鉴权兼容性：passlib 1.7.4（已停更）与 bcrypt 5.x 不兼容，`hash()` 直接抛 `ValueError`，全部密码哈希失效；`pyproject.toml` 钉扎 `bcrypt>=4.1.0,<5.0.0`（4.3.0 验证通过）
- 打包版内置皮套全部不可见：`avatar-manifest.json` 未随 PyInstaller 打包，而工坊以 `/avatar/manifest` 为单一真相源，导致安装后清单为空；现已随包分发，同步修正 `avatar_manifest.py` 过时注释（缺失日志 debug → warning）
- 扩展市场搜索框编译错误：`MarketplaceSearch` 开标签已改 `SearchInput` 但闭标签残留 `</LumiInput>`；`SearchInput` 内置搜索图标，冗余 `#icon` 插槽一并移除
- `SettingsTtsSection` 模板引用未定义的 `ttsDeviceLabel` / `ttsDeviceHint`（vue-tsc 报错），补齐对应计算属性
- 侧边栏导航树形子项圆点与图标重叠：圆点缩小并锚定到树枝线末端、图标缩进后移（`--space-5` → `--space-6`）；激活子项的圆点与连接枝干点亮品牌色，形成位置指向
- `voice_config_store` 迁移动作时间戳由本地无时区 `datetime.now()` 修正为 UTC（与同文件其他 UTC ISO 串混存导致排序/比较错乱）
- 桌面端启动报 `Error: Electron uninstall`：pnpm 已不读取 package.json 的 `pnpm` 字段（且原文件键名重复），`onlyBuiltDependencies` 白名单与 `overrides` 全部失效，electron 二进制下载脚本被 pnpm 10 默认拦截；构建白名单统一迁至 pnpm-workspace.yaml `allowBuilds`（补 `vue-demi`），移除 package.json 两处死配置
- 存储位置核验：dev（`backend/data/`）与打包版（userData/Data/backend）后端数据分离正确、gitignore 覆盖实测通过（db/密钥/上传/记忆均不可入库）、API key 为 Fernet 密文落盘且 SECRET_KEY 机器指纹绑定加密；修正 `.gitignore` 中打包版 userData 路径注释（实际为 `%APPDATA%/luominest-desktop`，与开发版共用，经确认维持共用）
- 自动备份"死亡螺旋"修复：`backup_manager.py` 缺失 `timezone` 导入致 `_auto_cleanup` 必抛 NameError、外层 except 把刚创建的备份删掉（data/backups 长期零产出的根因）；`create_backup` 活库改经 sqlite3 backup API 取在线一致快照，`-wal`/`-shm` 中间态不再入包
- dev 启动期控制台刷 `net::ERR_CONNECTION_REFUSED`：主进程「先建窗口、后启后端」，渲染层挂载即发的业务请求（agents/conversations 等）必撞后端未就绪且失败不重发；新增 `composables/useBackendGate` 就绪门闩（订阅主进程 backend stage 推送，preload 缺失时轮询 /health 兜底，30s 超时放行走正常错误路径），`useApi` 请求与 SSE 流式入口统一接入，`checkHealth` 探测请求绕过门闩防死锁
- 三平台可运行性审查（GUI/后端/产物三层静态审查 + win 产物实检）修复：Linux 后端构建 runner 降至 ubuntu-22.04（PyInstaller 不做 glibc 向后兼容，24.04 构建的二进制在 22.04/Debian 12 直接无法启动）；Linux 桌宠不再启用点击穿透（无 forward 通道，穿透后渲染层收不到鼠标事件会永久锁死交互）；deb 依赖补全 libgtk-3-0/libgbm1/xdg-utils 等（自定义 depends 整体替换默认列表导致极简系统装完无法建窗）；macOS 麦克风 entitlement 键名修正为 `com.apple.security.device.audio-input`（原键名无效，签名后语音权限会失效）；macOS 红绿灯与自绘标题栏品牌区重叠避让（preload 暴露 `app.platform`）；welcome/splash/login 极简布局新增窗口拖拽条（frameless 无 TitleBar 时整窗不可移动）

### Removed

- 移除超长（ULTRA）工作流模式及其高迭代预算配置
- 移除 29 个浏览器自动化工具中的 27 个交互类工具（导航/点击/输入/标签页管理等）及 `browser.search`、`create_browser_tab`；仅保留页面截图与读取当前页 HTML 两个观察类工具，交互能力保留在前端开发者面板
- 后端死代码清理：`services/browser_automation_client.py`（废弃兼容门面）、`infrastructure/mqtt/publisher.py`（零引用）、3 个 0 字节 security 占位文件（tls_manager/oauth_provider/audit exporter）、5 个仅剩 `__pycache__` 的空壳目录、`core/exceptions.register_exception_handlers`（从未注册）、`deps.py` 8 个无消费者的 Depends 工厂
- Alembic 迁移双轨废弃（`scripts/migrate/`、pyproject 依赖、selfcheck 迁移用例）：运行时零引用且版本漂移落后两个版本，schema 演进统一走 `engine.py` 幂等 ALTER；运行库残留 `alembic_version` 表无害保留
- `endpoints/mcp.py` 安全环境变量死副本删除（与 `core/tools/mcp/manager.py` 逐字重复且本文件零调用的重构残留）
- `groups.messages` JSON 整列拆为 `group_messages` 行式表（seq keyset 游标 + 复合索引 + FK CASCADE），消群聊路径写放大；存量数据幂等回填（兼容 snake/camelCase 键风格），仅回填成功才 DROP 旧列，真实库实测 14 项验证通过
- Inno Setup 资产移除（`build/luominest.iss`、`build/ChineseSimplified.isl`）：安装器统一由 electron-builder NSIS 产出，双链路并存期已结束

---

## [0.7.7] - 2026-08-11

> 本版本合并了 v0.7.4 之后的所有开发工作（含未打标签的 0.7.5 / 0.7.6 开发版本），是自
> v0.7.4 起的首个正式发布版本。

### Added

- **主题系统与扩展市场增强** (#62)
  - 主题皮肤编辑器：自定义皮肤创建、背景图片上传与预览
  - 预设主题管理与皮肤选择器
  - 注册表源（Registry Source）管理：自定义 CDN 源、GitHub 同步与市场目录增强
- **认证与安全基础设施**
  - JWT 认证端点重构与本地令牌签发/校验
  - WebSocket 连接认证（WS Auth）
  - 命令守卫（Command Guard）与命令安全策略
  - 速率限制（Rate Limiter）
  - 提示词安全过滤（Prompt Security）
  - 沙箱体系：本地沙箱、文件路径策略、环境变量策略
- **依赖注入容器**（DI Container）与平台信息模块
- **MCP 协议集成**：工具注册与调用、MCP 端点
- **Avatar 驱动系统**：PngTuber 像素化头像、像素宠物与 WebSocket 实时驱动
- **工作流引擎增强**：定时任务调度（APScheduler）、工具调用记录与持久化
- **浏览器自动化**：Luminous Human 模拟交互（鼠标 / 键盘 / 滚动）、标签页管理与隐身预加载
- **数据库层**：SQLAlchemy ORM 模型与仓储层、JSON → SQLite 迁移器、Provider 凭据管理
- **设置页面**：关于开发者、隐私与合规、项目参考（依赖许可证清单）页面
- **固件**：ESP32-P4 组件化重构（app / bsp / drivers 分层），以太网、SPI 帧接收与 JPEG 解码

### Changed

- 插件与技能系统重构：CxPlugin 框架统一平台适配器升级 (#61)
- 聊天基础设施重构：平台会话管理与对话持久化增强 (#60)
- 硬件抽象层、语音引擎迁移与前端架构优化 (#58)
- 固件重构：移除多余嵌入式工程，重组 ESP32-P4 架构 (#59)
- 数据库层重构：SQLAlchemy ORM 迁移，移除已废弃的 Facade 层 (#55)
- Provider 系统重构：多厂商 LLM 适配器、凭据管理、中间件管道
- 前端架构优化：大型视图拆分（Composable 化）、共享 IPC 类型、作用域日志基础设施
- 语音引擎统一：STT / TTS Provider 接口（Edge TTS、SherpaOnnx、Faster-Whisper、FunASR、Fish-Audio、Gemini、MiniMax、SiliconFlow）

### Deprecated

### Removed

- 移除已废弃的数据库 Facade 层
- 移除旧版固件工程结构（esp32-s3 / esp32-c6-coordinator / 预渲染服务器）
- 清理项目中的临时脚本与调试文件

### Fixed

- 修复 WebSocket 认证与依赖解析问题
- 修复工作流工具注册与浏览器组件问题
- 修复记忆引擎关闭时的并发问题
- 修复扩展市场安全漏洞与安装流程缺陷

### Security

- 认证中间件强化：WS 认证、命令守卫与速率限制
- 提示词安全过滤与沙箱增强
- 安全审计日志与依赖审计

---

## [0.7.4] - 2026-06-30

### Added

- 数据库层重构：SQLAlchemy ORM 模型、仓储层与迁移器
- 扩展市场 UI 增强与统计排行榜 (#54)

### Changed

- 存储层从 JSON 平滑迁移至 SQLite（保留 JSON 兼容层）
- Provider 系统增强

### Fixed

- 修复市场安全漏洞与功能缺陷

---

## [0.7.0] - 2026-06-20

### Added

- 登录页与启动页（Splash）
- TTS 文本过滤器与语音合成优化
- 扩展市场统计与安装系统、注册表源管理
- 建议问题组件

### Changed

- v0.7.0 大版本更新：侧边栏与聊天模块重构
- Live2D 与 Provider 系统优化
- 构建脚本与安装程序配置优化

### Fixed

- 修复市场安全漏洞和功能缺陷 (#48)

---

## [v0.4.0] - 2026-04-23

### Added

- 插件市场与 Skill 市场模块
- Agent 隔离的对话状态管理
- 多 Agent 编排系统与任务管理 (#16 / #18)
- 技能 / 工具调用、RAG 搜索、多 Agent 对话、群聊与本地持久化
- 桌面宠物模式与 Live2D 模型导入、持久化支持

### Changed

- 构建系统优化与 CI/CD 工作流增强 (#13)

### Fixed

- 修复 HTML 嵌套错误与 CSP 配置
- 修复后端启动崩溃问题

---

## [v0.3.0] - 2026-04-14

### Added

- Live2D 头像系统：模型导入、表情控制、桌面宠物模式
- 浏览器增强：标签页缓存、休眠模式、错误处理与 IPC 通信
- Inno Setup 安装程序与依赖升级

### Changed

- 前端目录结构重构
- CSS 变量统一与深色模式支持

---

## [v0.2.0-alpha] - 2026-04-13

### Added

- 初始桌面客户端架构（Electron + Vue 3）
- Avatar、Memory、Social 视图页面
- Python 后端服务与 Live2D 模型
- 自动化构建与发布工作流（GitHub Actions）

---

## [0.1.0] - 2026-01-15

### Added

- 项目初始化
- 基于 FastAPI 的基础后端结构
- 聊天与 Agent 交互核心 API
- 初始 Electron 前端应用
- 基础 Live2D 模型集成
- 简单记忆存储实现
- MQTT 客户端用于 IoT 通信

---

## Version History

| Version | Date | Description |
|---------|------|-------------|
| 0.1.0 | 2026-01-15 | Initial release with core functionality |
| v0.2.0-alpha | 2026-04-13 | Alpha release: desktop client + backend service |
| v0.3.0 | 2026-04-14 | Live2D avatar, desktop pet, enhanced browser |
| v0.4.0 | 2026-04-23 | Marketplace, agent isolation chat, multi-agent collaboration |
| 0.7.0 | 2026-06-20 | Major update: login/splash, sidebar & chat refactor, marketplace |
| 0.7.4 | 2026-06-30 | Database layer refactor (SQLAlchemy ORM), marketplace enhancement |
| 0.7.5 | dev | Browser automation, settings pages, hardware abstraction, firmware restructure |
| 0.7.6 | dev | Chat infrastructure, plugin/skill refactor, MCP integration, PngTuber |
| 0.7.7 | 2026-08-11 | Theme system & marketplace enhancement, auth & security hardening |
| 0.8.0 | 2026-09-12 | Desktop Electron shell, JSON→SQLite row-based storage, plugin/skill system, cross-platform packaging |
| 0.8.1 | 2026-09-16 | Cloud access (device flow/PKCE), log hub, memory subsystem hardening |
| 0.8.2 | 2026-09-20 | Security hardening, 25x memory overhaul, cross-platform agent takeover |

---

[Unreleased]: https://github.com/LuminousCX/LuomiNest/compare/v0.8.2...HEAD
[0.8.2]: https://github.com/LuminousCX/LuomiNest/releases/tag/v0.8.2
[0.8.1]: https://github.com/LuminousCX/LuomiNest/releases/tag/v0.8.1
[0.8.0]: https://github.com/LuminousCX/LuomiNest/releases/tag/v0.8.0
[0.7.7]: https://github.com/LuminousCX/LuomiNest/releases/tag/v0.7.7
[0.7.4]: https://github.com/LuminousCX/LuomiNest/releases/tag/v0.7.4
[0.7.0]: https://github.com/LuminousCX/LuomiNest/releases/tag/0.7.0
[v0.4.0]: https://github.com/LuminousCX/LuomiNest/releases/tag/v0.4.0
[v0.3.0]: https://github.com/LuminousCX/LuomiNest/releases/tag/v0.3.0
[v0.2.0-alpha]: https://github.com/LuminousCX/LuomiNest/releases/tag/v0.2.0-alpha
[0.1.0]: https://github.com/LuminousCX/LuomiNest/releases/tag/v0.1.0
