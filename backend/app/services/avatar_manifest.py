"""LuomiNest Avatar Manifest Manager.

聚合 builtin + imported 模型清单，提供查询/导入/删除/绑定更新等操作。

设计原则：
- manifest 是模型清单的唯一权威来源，前后端共享同一份数据
- builtin manifest 静态文件位于 backend/app/data/avatar-manifest.json
- imported 模型元数据持久化到 userData（由前端 Electron 管理）
  Electron 导入只走 IPC（写 LUOMINEST_AVATAR_IMPORT_DIR/<模型名>/ +
  imported-models.json，字段结构见 frontend 的 ImportedModelRecord），
  后端兼容读取该文件生成 imported 条目（见 _load_electron_imported）；
  原 imported-manifest.json 逻辑保留兼容（POST /avatar/import 等场景）
- builtin 的 binding override 持久化到 imported-manifest.json 的
  binding_overrides 扩展字段（重启后回读合并，见 _load_imported/_persist_imported）
- 不修改 avatar_manager.py 中的 EmotionStreamParser / SUPPORTED_EMOTION_IDS
  / strip_emotion_tags，仅通过 get_avatar_binding() 委托读 manifest
"""
from __future__ import annotations

import json
import asyncio
from pathlib import Path
from typing import Any
from loguru import logger

from app.core.config import settings
from app.schemas.avatar import (
    AvatarManifest,
    AvatarManifestModel,
    AvatarBinding,
    AvatarBindingUpdate,
    AvatarType,
)


# ---------------------------------------------------------------------------
# 默认路径
# ---------------------------------------------------------------------------

# builtin manifest 是只读静态资源，跟随代码包发布（开发态位于 backend/app/data/）
# 打包态由 luominest-backend.spec 一并打入 app/data/（工坊 UI 以 manifest 为单一真相源，
# 缺此文件会导致打包版内置模型全部不可见）
_BUILTIN_MANIFEST_PATH = Path(__file__).resolve().parent.parent / "data" / "avatar-manifest.json"
# imported manifest 是用户可写数据，必须存放在 DATA_DIR 下：
# - 开发态：backend/data/avatar/imported-manifest.json
# - 打包态：userData/Data/backend/avatar/imported-manifest.json
# 注意：禁止使用 Path(__file__) 推导，打包后会落到只读的 _internal/ 目录导致写入失败
_IMPORTED_MANIFEST_PATH = Path(settings.DATA_DIR) / "avatar" / "imported-manifest.json"
# 用户导入皮套目录（Electron 注入 env LUOMINEST_AVATAR_IMPORT_DIR，
# 即 userData/live2d/；未注入时 get_settings 回退 DATA_DIR/avatar）
_IMPORT_DIR = Path(settings.AVATAR_IMPORT_DIR)
# Electron 主进程维护的导入皮套记录（desktop-pet.ts::saveImportedModels 写入）
_ELECTRON_IMPORTED_MODELS_PATH = _IMPORT_DIR / "imported-models.json"

# imported-manifest.json 中的扩展字段键：builtin binding override 持久化
_BINDING_OVERRIDES_KEY = "binding_overrides"


def _electron_record_to_manifest(rec: dict[str, Any]) -> AvatarManifestModel:
    """Electron ImportedModelRecord → manifest imported 条目字段映射。

    record 结构见 frontend/src/main/services/desktop-pet.ts::ImportedModelRecord：
    { id, name, url, scale, type, tags }，url 形如 luominest-avatar://{host}/{file}。
    path 约定与渲染层 manifestPathToAvatarUrl 及 avatar-protocol 的
    imported → builtin 搜索顺序保持一致（协议 URL 可直接命中磁盘文件）：
    - host 与 type 相同（新格式标准路径，如 png/{model}/{file}）→ path = {host}/{file}
    - 否则（live2d 导入的 legacy 格式，模型名在 host 位）→ path = {type}/{host}/{file}
      例：url=luominest-avatar://MyModel/MyModel.model3.json, type=live2d
          → path=live2d/MyModel/MyModel.model3.json
          → 渲染层转 luominest-avatar://MyModel/MyModel.model3.json
          → 协议在 imported base（userData/live2d）命中 <模型名>/<文件>
    scale 不入 manifest：前端对 imported 模型按 name 关联 IPC 导入列表取
    URL/scale（AvatarView::resolveModelLoadInfo 历史行为），保持不变。
    type 由 pydantic Literal 校验，非法类型抛 ValidationError 由调用方跳过。
    """
    url = str(rec.get("url") or "").strip()
    body = url
    for prefix in ("luominest-avatar://", "luominest-avatar:"):
        if body.startswith(prefix):
            body = body[len(prefix):]
            break
    body = body.strip("/")
    model_type = str(rec.get("type") or "").strip()
    name = str(rec.get("name") or "").strip()
    if body and "/" in body:
        host, _file = body.split("/", 1)
        path = body if host == model_type else f"{model_type}/{body}"
    else:
        path = body or f"{model_type}/{name}/"
    return AvatarManifestModel(
        id=str(rec.get("id") or f"imported-{model_type}-{name}"),
        name=name,
        type=model_type,
        version="1.0",
        source="imported",
        path=path,
        thumbnail=None,
        tags=[str(t) for t in (rec.get("tags") or []) if str(t)],
    )


# ---------------------------------------------------------------------------
# 单例 Manifest Manager
# ---------------------------------------------------------------------------

class AvatarManifestManager:
    """Avatar 模型清单管理器（线程安全单例）。

    使用 asyncio.Lock 保护内存中的 manifest 副本，避免并发写入冲突。
    builtin manifest 只读，imported manifest 可读写。
    """

    def __init__(
        self,
        builtin_path: Path = _BUILTIN_MANIFEST_PATH,
        imported_path: Path = _IMPORTED_MANIFEST_PATH,
        electron_imported_path: Path = _ELECTRON_IMPORTED_MODELS_PATH,
    ) -> None:
        self._builtin_path = builtin_path
        self._imported_path = imported_path
        self._electron_imported_path = electron_imported_path
        # Electron imported-models.json 的 mtime（运行时导入/删除的惰性刷新基准）
        self._electron_mtime: float | None = None
        self._lock = asyncio.Lock()
        self._builtin_manifest: AvatarManifest = AvatarManifest(models=[])
        self._imported_manifest: AvatarManifest = AvatarManifest(models=[])
        self._binding_overrides: dict[str, AvatarBinding] = {}
        self._initialized = False

    # ------------------------------------------------------------------
    # 初始化
    # ------------------------------------------------------------------

    async def init(self) -> None:
        """加载 builtin + imported manifest。在 lifespan 中调用。"""
        async with self._lock:
            self._builtin_manifest = self._load_builtin()
            # override 随磁盘状态重建（_load_imported 回读扩展字段合并）
            self._binding_overrides = {}
            self._imported_manifest = self._load_imported()
            self._merge_electron_imported()
            self._electron_mtime = self._stat_electron_mtime()
            self._initialized = True
            logger.info(
                f"[AvatarManifest] Initialized: "
                f"{len(self._builtin_manifest.models)} builtin + "
                f"{len(self._imported_manifest.models)} imported models"
            )

    # ------------------------------------------------------------------
    # Electron imported-models.json 合并（含运行时惰性刷新）
    # ------------------------------------------------------------------

    def _stat_electron_mtime(self) -> float | None:
        try:
            return self._electron_imported_path.stat().st_mtime
        except OSError:
            return None

    def _merge_electron_imported(self, base: AvatarManifest | None = None) -> None:
        """以 imported-manifest.json 内容为底合并 Electron imported 条目。

        Electron 端导入的皮套以 imported-models.json 为准（Electron 导入只走
        IPC，从不调 POST /avatar/import，原 imported-manifest.json 因此恒为空）；
        按 name 去重，Electron 条目优先于旧 manifest 条目。
        """
        if base is None:
            base = self._imported_manifest
        electron_manifest = self._load_electron_imported()
        if electron_manifest.models:
            electron_names = {m.name for m in electron_manifest.models}
            legacy_models = [m for m in base.models if m.name not in electron_names]
            self._imported_manifest = AvatarManifest(
                models=electron_manifest.models + legacy_models
            )
        else:
            self._imported_manifest = base

    def _maybe_reload_electron_imported(self) -> None:
        """按 mtime 惰性重读 Electron imported-models.json。

        Electron 运行时导入/删除皮套不经 HTTP 上报，工坊导入后 fetchManifest()
        走 list_models/get_model 时在此感知文件变化并重建 imported manifest
        （imported-manifest.json 以磁盘为准重读，binding override 扩展字段一并恢复）。
        必须持有 self._lock 调用。
        """
        mtime = self._stat_electron_mtime()
        if mtime == self._electron_mtime:
            return
        self._electron_mtime = mtime
        # override 随磁盘状态重建（_load_imported 回读扩展字段合并）
        self._binding_overrides = {}
        base = self._load_imported()
        self._merge_electron_imported(base)

    def _load_builtin(self) -> AvatarManifest:
        if not self._builtin_path.exists():
            logger.warning(f"[AvatarManifest] Builtin manifest not found: {self._builtin_path}")
            return AvatarManifest(models=[])
        try:
            raw = json.loads(self._builtin_path.read_text(encoding="utf-8"))
            return AvatarManifest.model_validate(raw)
        except Exception as e:
            logger.error(f"[AvatarManifest] Failed to load builtin manifest: {e}")
            return AvatarManifest(models=[])

    def _load_imported(self) -> AvatarManifest:
        if not self._imported_path.exists():
            return AvatarManifest(models=[])
        try:
            raw = json.loads(self._imported_path.read_text(encoding="utf-8"))
            # 回读 builtin binding override 扩展字段（update_binding 持久化的部分，
            # 否则重启即回默认 binding——"表情错乱"的历史根因）
            overrides_raw = raw.get(_BINDING_OVERRIDES_KEY)
            if isinstance(overrides_raw, dict):
                for model_id, binding_raw in overrides_raw.items():
                    try:
                        self._binding_overrides[str(model_id)] = AvatarBinding.model_validate(binding_raw)
                    except Exception as e:
                        logger.warning(f"[AvatarManifest] Skip invalid binding override {model_id}: {e}")
            return AvatarManifest.model_validate(raw)
        except Exception as e:
            logger.warning(f"[AvatarManifest] Failed to load imported manifest: {e}")
            return AvatarManifest(models=[])

    def _load_electron_imported(self) -> AvatarManifest:
        """兼容读取 Electron 端 userData/live2d/imported-models.json。

        Electron 导入皮套只走 IPC（主进程写 <imported base>/<模型名>/ 并登记
        imported-models.json），该文件是用户导入皮套的单一事实来源。
        单条记录解析失败只跳过该条，不影响其余条目。
        """
        if not self._electron_imported_path.exists():
            return AvatarManifest(models=[])
        try:
            raw = json.loads(self._electron_imported_path.read_text(encoding="utf-8"))
        except Exception as e:
            logger.warning(f"[AvatarManifest] Failed to load Electron imported models: {e}")
            return AvatarManifest(models=[])
        if not isinstance(raw, list):
            logger.warning("[AvatarManifest] Electron imported models is not a list, skipped")
            return AvatarManifest(models=[])
        models: list[AvatarManifestModel] = []
        for rec in raw:
            if not isinstance(rec, dict):
                continue
            try:
                models.append(_electron_record_to_manifest(rec))
            except Exception as e:
                logger.warning(f"[AvatarManifest] Skip invalid Electron imported record: {e}")
        return AvatarManifest(models=models)

    def _persist_imported(self) -> None:
        """持久化 imported manifest 到磁盘（含 binding_overrides 扩展字段）。"""
        try:
            self._imported_path.parent.mkdir(parents=True, exist_ok=True)
            payload = self._imported_manifest.model_dump()
            # builtin binding override 一并持久化（update_binding 的既定设计，
            # _load_imported 回读合并到 _binding_overrides）
            if self._binding_overrides:
                payload[_BINDING_OVERRIDES_KEY] = {
                    model_id: binding.model_dump()
                    for model_id, binding in self._binding_overrides.items()
                }
            self._imported_path.write_text(
                json.dumps(payload, indent=2, ensure_ascii=False),
                encoding="utf-8",
            )
        except Exception as e:
            logger.error(f"[AvatarManifest] Failed to persist imported manifest: {e}")

    # ------------------------------------------------------------------
    # 查询
    # ------------------------------------------------------------------

    async def list_models(
        self,
        type_filter: AvatarType | None = None,
        source_filter: str | None = None,
    ) -> list[AvatarManifestModel]:
        """列出所有模型（builtin + imported），支持按 type/source 过滤。"""
        if not self._initialized:
            await self.init()
        async with self._lock:
            self._maybe_reload_electron_imported()
            models: list[AvatarManifestModel] = []
            for m in list(self._builtin_manifest.models) + list(self._imported_manifest.models):
                if type_filter and m.type != type_filter:
                    continue
                if source_filter and m.source != source_filter:
                    continue
                # 应用 binding override（用户自定义的 binding）
                if m.id in self._binding_overrides:
                    m = m.model_copy(update={"binding": self._binding_overrides[m.id]})
                models.append(m)
            return models

    async def get_model(self, model_id: str) -> AvatarManifestModel | None:
        if not self._initialized:
            await self.init()
        async with self._lock:
            self._maybe_reload_electron_imported()
            for m in list(self._builtin_manifest.models) + list(self._imported_manifest.models):
                if m.id == model_id:
                    if m.id in self._binding_overrides:
                        return m.model_copy(update={"binding": self._binding_overrides[m.id]})
                    return m
            return None

    async def get_binding(self, model_id: str) -> AvatarBinding | None:
        """获取模型绑定。委托给 manifest，保留向后兼容签名。"""
        model = await self.get_model(model_id)
        if not model:
            return None
        return model.binding

    async def get_full_manifest(self) -> AvatarManifest:
        """返回完整 manifest（聚合 builtin + imported）。"""
        models = await self.list_models()
        return AvatarManifest(schema_version="1.0", models=models)

    # ------------------------------------------------------------------
    # 增删改（仅 imported 可改）
    # ------------------------------------------------------------------

    async def add_imported_model(self, model: AvatarManifestModel) -> bool:
        """添加导入模型条目。"""
        if model.source != "imported":
            logger.warning(f"[AvatarManifest] Cannot add non-imported model: {model.id}")
            return False
        async with self._lock:
            existing_ids = {m.id for m in self._imported_manifest.models}
            existing_ids.update({m.id for m in self._builtin_manifest.models})
            if model.id in existing_ids:
                logger.warning(f"[AvatarManifest] Model ID already exists: {model.id}")
                return False
            self._imported_manifest.models.append(model)
            self._persist_imported()
            logger.info(f"[AvatarManifest] Imported model added: {model.id} ({model.type})")
            return True

    async def delete_model(self, model_id: str) -> bool:
        """删除导入的模型（builtin 不可删）。"""
        async with self._lock:
            for i, m in enumerate(self._imported_manifest.models):
                if m.id == model_id:
                    self._imported_manifest.models.pop(i)
                    self._binding_overrides.pop(model_id, None)
                    self._persist_imported()
                    logger.info(f"[AvatarManifest] Imported model deleted: {model_id}")
                    return True
            logger.warning(f"[AvatarManifest] Cannot delete (not found or builtin): {model_id}")
            return False

    async def update_binding(
        self,
        model_id: str,
        update: AvatarBindingUpdate,
    ) -> AvatarBinding | None:
        """更新模型绑定（builtin 通过 override 保留，imported 直接写入）。"""
        async with self._lock:
            target: AvatarManifestModel | None = None
            is_builtin = False
            for m in self._builtin_manifest.models:
                if m.id == model_id:
                    target = m
                    is_builtin = True
                    break
            if not target:
                for m in self._imported_manifest.models:
                    if m.id == model_id:
                        target = m
                        break

            if not target or not target.binding:
                return None

            current = target.binding
            if is_builtin:
                # builtin 通过 override 保留，不修改原文件
                override = self._binding_overrides.get(model_id, current.model_copy())
                if update.voice is not None:
                    override = override.model_copy(update={"voice": update.voice})
                if update.voice_lang is not None:
                    override = override.model_copy(update={"voice_lang": update.voice_lang})
                if update.expression_map is not None:
                    override = override.model_copy(update={"expression_map": update.expression_map})
                if update.default_expression is not None:
                    override = override.model_copy(update={"default_expression": update.default_expression})
                self._binding_overrides[model_id] = override
                self._persist_imported()  # 把 override 也持久化（保存在 imported-manifest.json 中扩展字段）
                logger.info(f"[AvatarManifest] Builtin binding overridden: {model_id}")
                return override
            else:
                # imported 直接修改
                if update.voice is not None:
                    current.voice = update.voice
                if update.voice_lang is not None:
                    current.voice_lang = update.voice_lang
                if update.expression_map is not None:
                    current.expression_map = update.expression_map
                if update.default_expression is not None:
                    current.default_expression = update.default_expression
                self._persist_imported()
                logger.info(f"[AvatarManifest] Imported binding updated: {model_id}")
                return current


# ---------------------------------------------------------------------------
# 全局单例
# ---------------------------------------------------------------------------

avatar_manifest_manager = AvatarManifestManager()


def get_avatar_manifest_manager() -> AvatarManifestManager:
    """获取 AvatarManifestManager 全局单例。"""
    return avatar_manifest_manager


# ---------------------------------------------------------------------------
# 向后兼容：从 manifest 解析 binding（替代原 LUOMINEST_AVATAR_BINDINGS）
# ---------------------------------------------------------------------------

async def get_avatar_binding_async(model_id: str | None) -> AvatarBinding | None:
    """异步版 get_avatar_binding，从 manifest 读取。

    替代 avatar_manager.py 中同步的 get_avatar_binding()，
    后者保留作为 chat_service 等模块的快速同步回退（避免 import-time await）。
    """
    if not model_id:
        return None
    return await avatar_manifest_manager.get_binding(model_id)
